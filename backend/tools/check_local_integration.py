"""Guard and exercise the local demo-ldr integration run on a development PC."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
import wave

import requests


ROOT = Path(__file__).resolve().parents[2]
PROJECT = "demo-ldr"
FIRESTORE = "127.0.0.1:8080"
HUB = "http://127.0.0.1:4400/emulators"
API = "http://127.0.0.1:5001/demo-ldr/us-central1/api"
STUB = "Pip says: thinking of you!"
TOKENS = ("tokA", "tokB")
DUMMY_ADC = {"type": "authorized_user", "client_id": "local-only",
             "client_secret": "unused", "refresh_token": "unused"}


def local_request(method, url, **kwargs):
    with requests.Session() as session:
        session.trust_env = False
        return session.request(method, url, timeout=15, allow_redirects=False, **kwargs)


def verify_emulators():
    required = {"FIRESTORE_EMULATOR_HOST": FIRESTORE, "GOOGLE_CLOUD_PROJECT": PROJECT,
                "GCLOUD_PROJECT": PROJECT, "GEMINI_MODEL": "stub", "GEMINI_STUB": "1"}
    for name, value in required.items():
        if os.environ.get(name) != value:
            raise SystemExit(f"Set {name} to {value} before running local tests.")
    adc = ROOT / "backend/tools/adc.json"
    if (os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") != str(adc)
            or not adc.is_file() or json.loads(adc.read_text()) != DUMMY_ADC):
        raise SystemExit("Point GOOGLE_APPLICATION_CREDENTIALS at the workspace dummy ADC file.")
    firebase_config = os.environ.get("FIREBASE_CONFIG")
    if firebase_config:
        try:
            is_demo = json.loads(firebase_config)["projectId"] == PROJECT
        except (TypeError, ValueError, KeyError):
            is_demo = False
        if not is_demo:
            raise SystemExit("FIREBASE_CONFIG must be unset or identify the demo-ldr emulator project.")
        # Keep registration and in-process Flask calls on the explicit test environment.
        del os.environ["FIREBASE_CONFIG"]
    hub = local_request("GET", HUB)
    hub.raise_for_status()
    for name, port in (("firestore", 8080), ("functions", 5001)):
        endpoint = hub.json().get(name, {})
        if (endpoint.get("host"), endpoint.get("port")) != ("127.0.0.1", port):
            raise SystemExit(f"The emulator hub did not confirm {name} on loopback:{port}.")
    # The owner identity is a reserved emulator value. This read never leaves loopback.
    url = f"http://{FIRESTORE}/v1/projects/{PROJECT}/databases/(default)/documents/users"
    local_request("GET", url, headers={"Authorization": "Bearer owner"}).raise_for_status()
    ready = local_request("GET", API + "/poll")
    if ready.status_code != 401 or ready.json() != {"error": "missing credentials"}:
        raise SystemExit("The Functions emulator did not serve the expected unauthenticated response.")
    print("Confirmed demo-ldr Firestore and Functions on loopback; Gemini stub enabled.", flush=True)


def run_tool(script, *args):
    subprocess.run([sys.executable, str(Path(__file__).with_name(script)), *args],
                   check=True, cwd=ROOT)


def register(*args):
    run_tool("register_pair.py", "--token-a", TOKENS[0], "--token-b", TOKENS[1], *args)


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class RegressionTests(unittest.TestCase):
    def setUp(self):
        suffix = uuid4().hex[:12]
        self.pair = "regression-" + suffix
        self.a, self.b = f"{self.pair}-a", f"{self.pair}-b"
        register("--a", self.a, "--b", self.b, "--pair", self.pair)

    def headers(self, device):
        return {"X-Device-Id": device,
                "Authorization": "Bearer " + TOKENS[device == self.b]}

    def call(self, method, path, device=None, **kwargs):
        headers = kwargs.pop("headers", self.headers(device or self.a))
        return local_request(method, API + path, headers=headers, **kwargs)

    def event(self, event_id, kind="hug", payload=None):
        response = self.call("POST", "/event", json={"event_id": event_id, "type": kind,
                                                     "payload": payload or {}})
        response.raise_for_status()
        return response.json()

    def poll(self):
        response = self.call("GET", "/poll", self.b)
        response.raise_for_status()
        return response.json()["events"]

    def test_invalid_authentication(self):
        for headers in ({}, {"X-Device-Id": self.a, "Authorization": "Bearer wrong"},
                        {"X-Device-Id": "not-registered", "Authorization": "Bearer tokA"},
                        {"X-Device-Id": self.a, "Authorization": "tokA"}):
            with self.subTest(headers=headers):
                response = self.call("GET", "/poll", headers=headers)
                self.assertEqual(response.status_code, 401)

    def test_malformed_requests(self):
        cases = [("/event", {}), ("/event", [1]),
                 ("/event", {"event_id": 7, "type": "hug"}),
                 ("/event", {"event_id": "a", "type": ["hug"]}),
                 ("/event", {"event_id": "b", "type": "mood", "payload": "happy"}),
                 ("/ack", {"event_ids": "message"})]
        for route, body in cases:
            with self.subTest(route=route, body=body):
                response = self.call("POST", route, json=body)
                self.assertEqual(response.status_code, 400)
                self.assertIn("error", response.json())

    def test_unauthorized_ack_and_redelivery(self):
        self.event("hug-1")
        ack = {"event_ids": ["hug-1"]}
        response = self.call("POST", "/ack", json=ack)
        response.raise_for_status()
        for _ in range(2):
            self.assertEqual([event["event_id"] for event in self.poll()], ["hug-1"])
        self.assertEqual(response.json()["acked"], 0)
        received = self.call("POST", "/ack", self.b, json=ack)
        received.raise_for_status()
        self.assertEqual(received.json()["acked"], 1)
        self.assertEqual(self.poll(), [])

    def test_concurrent_duplicate_delivery(self):
        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(self.event, ["same-hug", "same-hug"]))
        self.assertCountEqual(outcomes, [{"ok": True}, {"ok": True, "duplicate": True}])
        self.assertEqual([event["event_id"] for event in self.poll()], ["same-hug"])

    def test_poll_orders_before_limiting(self):
        sent = [f"hug-{index:02}" for index in reversed(range(21))]
        for event_id in sent:
            self.event(event_id)
        first_page = self.poll()
        self.assertEqual(len(first_page), 20)
        response = self.call("POST", "/ack", self.b,
                             json={"event_ids": [event["event_id"] for event in first_page]})
        response.raise_for_status()
        self.assertEqual(response.json()["acked"], 20)
        next_page = self.poll()
        returned = first_page + next_page
        self.assertCountEqual([event["event_id"] for event in returned], sent)
        # Firestore can give multiple writes the same creation timestamp.
        timestamps = [event["created"] for event in returned]
        self.assertEqual(timestamps, sorted(timestamps))

    def test_gemini_failure_fallback(self):
        from flask import Flask, request

        cloud = load_module("local_cloud", ROOT / "backend/demo/main.py")
        app = Flask(__name__)
        app.add_url_rule("/<path:path>", view_func=lambda path: cloud.api(request),
                         methods=["POST"])
        profile = self.call("POST", "/profile", json={"nickname": "Super long test nickname " * 4})
        profile.raise_for_status()
        wav = wav_bytes()
        self.assertEqual(cloud.ask_gemini("stub check")["pet_message"], STUB)
        with patch.object(cloud, "ask_gemini", side_effect=TimeoutError("simulated timeout")) as gemini:
            with app.test_client() as client:
                mood = client.post("/event", headers=self.headers(self.a),
                                   json={"event_id": "fallback-mood", "type": "mood",
                                         "payload": {"mood": "calm"}})
                voice = client.post("/voice?event_id=fallback-voice", headers=self.headers(self.a),
                                    data=wav, content_type="audio/wav")
            self.assertEqual((mood.status_code, voice.status_code), (200, 200))
            self.assertEqual(gemini.call_count, 2)
        companions = {event["event_id"]: event["payload"] for event in self.poll()
                      if event["type"] == "companion"}
        self.assertEqual(companions["fallback-mood-pet"]["text"], cloud.FALLBACK)
        self.assertEqual(companions["fallback-voice-pet"]["kind"], "voice")
        self.assertTrue(companions["fallback-voice-pet"]["text"].endswith("(try again later)"))
        self.assertEqual(set(companions), {"fallback-mood-pet", "fallback-voice-pet"})
        for payload in companions.values():
            self.assertLessEqual(len(payload["text"]), 60)
            self.assertTrue(payload["text"].isascii())

    def test_firmware_transport_retries_after_lost_response(self):
        station = Mock()
        network = SimpleNamespace(WLAN=Mock(return_value=station), STA_IF=0)
        with patch.dict(sys.modules, {"network": network}):
            firmware = load_module("local_firmware_net", ROOT / "firmware/feather_v2/device/net.py")
        with TemporaryDirectory() as directory:
            storage = Path(directory)
            firmware.OUTBOX = storage / "outbox.json"
            firmware.VOICE_FILE = storage / "voice.wav"
            firmware.VOICE_META = storage / "voice.json"
            cfg = SimpleNamespace(API_URL=API, DEVICE_ID=self.a, DEVICE_TOKEN=TOKENS[0],
                                  WIFI=[("hotspot", "dummy"), ("fallback", "dummy")])
            station.isconnected.side_effect = [False, False, True]
            firmware.time = SimpleNamespace(ticks_ms=Mock(side_effect=[0, 0, 1000, 1000, 1000]),
                                            ticks_diff=lambda now, start: now - start,
                                            sleep_ms=Mock())
            sender = firmware.Net(cfg)
            self.assertTrue(sender.connect(timeout_s=1))
            self.assertEqual([entry.args[0] for entry in station.connect.call_args_list],
                             ["hotspot", "fallback"])
            sender.disconnect()

            receiver = firmware.Net(SimpleNamespace(API_URL=API, DEVICE_ID=self.b,
                                                    DEVICE_TOKEN=TOKENS[1]))
            mood = sender.queue_event("mood", {"mood": "happy"})
            hug = sender.queue_event("hug")
            voice = sender.save_voice(wav_bytes())
            interrupted = False

            def transport(method, url, **kwargs):
                nonlocal interrupted
                self.assertTrue(url.startswith(API + "/"), url)
                response = local_request(method, url, **kwargs)
                if method == "POST" and url.endswith("/event") and not interrupted:
                    response.raise_for_status()
                    response.close()
                    interrupted = True
                    raise OSError("simulated connection loss after server accepted the event")
                return response

            firmware.requests = SimpleNamespace(request=transport)
            with self.assertRaises(OSError):
                sender.flush()
            sender = firmware.Net(cfg)  # Simulated reboot reads the same outbox from disk.
            self.assertEqual([event["event_id"] for event in sender.outbox], [mood, hug])
            self.assertEqual(sender.flush(), 2)
            self.assertEqual(sender.upload_voice(), {"ok": True})
            self.assertIsNone(sender.upload_voice())
            events = receiver.poll()
            self.assertCountEqual([event["event_id"] for event in events],
                                  [mood, mood + "-pet", hug, voice + "-pet"])
            payloads = {event["event_id"]: event["payload"] for event in events}
            self.assertEqual(payloads[mood], {"mood": "happy"})
            self.assertEqual(payloads[mood + "-pet"], {"text": STUB})
            self.assertEqual(payloads[voice + "-pet"], {"text": STUB, "kind": "voice"})
            receiver.ack([event["event_id"] for event in events])
            self.assertEqual(receiver.poll(), [])
            self.assertEqual(firmware.Net(cfg).outbox, [])


def wav_bytes():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        wav.writeframes(b"\x00\x00" * 8000)
    return buffer.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("suite", choices=("existing", "regression"))
    args = parser.parse_args()
    verify_emulators()
    if args.suite == "existing":
        register()
        run_tool("fake_keychain.py", "--api", API, "--token-a", TOKENS[0], "--token-b", TOKENS[1])
    else:
        unittest.main(argv=[sys.argv[0], "-v"])

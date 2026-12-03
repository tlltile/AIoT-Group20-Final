"""Offline checks of the firmware queue and HTTP parser; no board simulation."""
from pathlib import Path
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Event
from unittest.mock import Mock, patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "firmware")] + sys.path):
    from cloud_client import HOST, ApiError, Client, parse_response, validate_pet
    from mood_keychain import COLORS, Link, NOTICE_MS, PetNotice, PetWork, event_color, screen_lines
    import cloud_client
    import mood_keychain


def snapshot(revision=1, source="generated", lines=None):
    return {"name": "Mochi", "revision": revision, "source": source,
            "event_id": "evt" if revision else None,
            "state": {"happiness": 50, "energy": 50, "bond": 0},
            "lines": ["Heart received", "Hello from Mochi"] if lines is None else lines}


class FirmwareTests(unittest.TestCase):
    def test_display_layout_and_notice_priority(self):
        for height in (32, 64):
            normal = screen_lines(height, "Online", "Good", "Unknown")
            self.assertEqual(normal[:3], ("Online", "You: Good", "Peer: Unknown"))
            lines = screen_lines(height, "Link/TLS retry", "Okay", "Busy",
                                 "Received Heart", snapshot())
            self.assertEqual(lines[2:4], ("Peer: Busy", "Received Heart"))
            self.assertTrue(all(len(line) <= 16 for line in lines))
            self.assertLessEqual(len(lines) * 8, height)
            pet_lines = screen_lines(height, "Online", "Good", "Busy", pet=snapshot())
            self.assertIn("Hello from Mochi", pet_lines)
            self.assertIn("Pet: Mochi", pet_lines)
            self.assertNotIn("Hello from Mochi", lines)
            if height == 64:
                self.assertIn("Peer: Busy", pet_lines)

    def test_notification_light_timing(self):
        heart = {"type": "heart"}
        self.assertEqual(NOTICE_MS, 4000)
        for start in (0, 800, 1600):
            self.assertEqual(event_color(heart, start), (48, 0, 0))
            self.assertEqual(event_color(heart, start + 400), (0, 0, 0))
        self.assertEqual(event_color(heart, 2400), (0, 0, 0))
        self.assertEqual(event_color({"type": "mood", "mood": "Busy"}, 3900), COLORS[3])

    def test_lost_send_reply_keeps_id(self):
        link = Link()
        self.assertTrue(link.enqueue("Good"))
        original = dict(link.outbox[0])
        client = Mock()
        client.request.side_effect = [OSError(), {"event_id": "e1", "created": False}]
        with self.assertRaises(OSError):
            link.exchange(client, False)
        self.assertEqual(link.outbox, [original])
        link.exchange(client, False)
        self.assertEqual(link.outbox, [])
        self.assertEqual(link.pet_signal, 1)
        for call in client.request.call_args_list:
            self.assertEqual(call.args, ("/events", original))

    def test_lost_ack_reply_retries_without_refetch(self):
        link = Link()
        event = {"event_id": "e1", "type": "heart"}
        client = Mock()
        client.request.side_effect = [
            {"events": [event]}, OSError(), {"event_id": "e1", "acknowledged": True, "changed": False}
        ]
        link.exchange(client, True)
        link.exchange(client, True)
        self.assertEqual(client.request.call_count, 1)  # Waiting for successful local presentation.
        link.presented = event["event_id"]
        with self.assertRaises(OSError):
            link.exchange(client, True)
        self.assertEqual(link.presented, "e1")
        link.exchange(client, False)
        self.assertIsNone(link.incoming)
        self.assertEqual(client.request.call_args_list[1], client.request.call_args_list[2])

    def test_bounded_queue_and_unique_presses(self):
        link = Link()
        for _ in range(8):
            self.assertTrue(link.enqueue())
        self.assertFalse(link.enqueue("Tired"))
        self.assertEqual(len({e["request_id"] for e in link.outbox}), 8)

    def test_response_framing(self):
        self.assertEqual(parse_response(b"HTTP/1.0 200 OK\r\nContent-Length: 2\r\n\r\n{}"), {})
        with self.assertRaises(ValueError):
            parse_response(b"HTTP/1.0 200 OK\r\nContent-Length: 8\r\n\r\n{}")
        with self.assertRaises(ApiError):
            parse_response(b"HTTP/1.0 302 Found\r\nLocation: https://example.org/\r\n\r\n")

    def test_pet_http_methods_auth_and_tls(self):
        client = Client.__new__(Client)
        client.token = "a" * 43
        client.context = Mock()
        wrapped = client.context.wrap_socket.return_value
        wrapped.write.side_effect = len
        wrapped.read.side_effect = [
            b'HTTP/1.0 200 OK\r\n\r\n{"processed":false}', b"",
            b'HTTP/1.0 200 OK\r\n\r\n{"name":"Mochi","revision":0,"source":null,'
            b'"event_id":null,"lines":[],"state":{"happiness":50,"energy":50,"bond":0}}', b"",
        ]
        with patch.object(cloud_client.socket, "getaddrinfo", return_value=[(("ip", 443),)]), \
             patch.object(cloud_client.socket, "socket") as socket:
            packets = []
            def capture(data):
                packets.append(bytes(data))
                return len(data)
            wrapped.write.side_effect = capture
            self.assertFalse(client.process_pet())
            self.assertEqual(client.get_pet(), snapshot(0, None, []))
            self.assertEqual(socket.return_value.settimeout.call_args_list[0].args, (15,))
        self.assertTrue(packets[0].startswith(b"POST /pet/process HTTP/1.0\r\n"))
        self.assertTrue(packets[0].endswith(b"Content-Length: 0\r\n\r\n"))
        self.assertTrue(packets[1].startswith(b"GET /pet HTTP/1.0\r\n"))
        for packet in packets:
            self.assertIn(b"Authorization: Bearer " + b"a" * 43, packet)
        self.assertEqual(client.context.wrap_socket.call_args.kwargs, {"server_hostname": HOST})

    def test_pet_validation(self):
        self.assertEqual(validate_pet(snapshot())["revision"], 1)
        with self.assertRaises(ValueError):
            validate_pet(snapshot(0, None))
        for lines in (["A" * 17], ["é"], ["A\nB"], [], ["A", "B", "C"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                validate_pet(snapshot(lines=lines))
        client = Client.__new__(Client)
        client.request = Mock(side_effect=[
            {"processed": True, "source": "fallback", "event_id": "evt"},
            {"processed": True, "source": "generated"},
        ])
        self.assertTrue(client.process_pet())
        with self.assertRaises(ValueError):
            client.process_pet()


class PetWorkTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        stack = self.enterContext(ExitStack())
        for name, function in (
            ("ticks_ms", lambda: self.now),
            ("ticks_add", lambda now, delay: now + delay),
            ("ticks_diff", lambda a, b: a - b),
        ):
            stack.enter_context(patch.object(mood_keychain.time, name, function, create=True))
        self.link = Link()
        self.link.set_pet_ready(True)
        self.work = PetWork(10000)
        self.client = Mock()
        self.client.get_pet.return_value = snapshot()

    def step(self, elapsed=0):
        self.now += elapsed
        return self.work.step(self.client, self.link.pet_signal, self.link.pet_active)

    def test_batch_empty_idle_and_reconnect(self):
        self.client.process_pet.side_effect = [True, True, True, False, False]
        self.step()
        self.assertEqual(self.client.process_pet.call_count, 3)
        self.step(1999)
        self.assertEqual(self.client.process_pet.call_count, 3)
        self.step(1)
        self.assertEqual(self.client.process_pet.call_count, 4)
        self.step(10000)
        self.assertEqual(self.client.process_pet.call_count, 4)
        self.assertEqual(self.client.get_pet.call_count, 2)
        self.link.set_pet_ready(False)
        self.link.set_pet_ready(True)
        self.step()
        self.assertEqual(self.client.process_pet.call_count, 5)

    def test_pet_error_backoff_does_not_block_core(self):
        self.client.process_pet.side_effect = OSError
        self.client.get_pet.side_effect = ValueError
        self.step()
        self.step(1999)
        self.assertEqual(self.client.process_pet.call_count, 1)
        core = Mock()
        core.request.side_effect = [{"created": True, "event_id": "new"}, {"events": []}]
        self.link.enqueue()
        self.assertTrue(self.link.exchange(core, True))
        self.assertEqual(core.request.call_count, 2)
        for delay in (1, 5000, 15000, 60000):
            self.step(delay)
        self.assertEqual(self.client.process_pet.call_count, 4)
        self.link.set_pet_ready(False)
        self.link.set_pet_ready(True)
        self.step()
        self.assertEqual(self.client.process_pet.call_count, 5)

    def test_waiting_for_ai_leaves_core_ack_and_poll_available(self):
        started, release = Event(), Event()
        def slow_request():
            started.set()
            if not release.wait(3):
                raise OSError
            return False
        self.client.process_pet.side_effect = slow_request
        self.link.presented = "incoming"
        core = Mock()
        core.request.side_effect = [
            {"event_id": "incoming", "acknowledged": True}, {"events": []},
        ]
        with ThreadPoolExecutor() as executor:
            pet = executor.submit(self.step)
            try:
                self.assertTrue(started.wait(2))
                self.assertTrue(self.link.exchange(core, True))
                self.assertEqual(core.request.call_count, 2)
                self.assertFalse(pet.done())
            finally:
                release.set()
            pet.result(timeout=2)

    def test_same_revision_update_and_duplicate_display(self):
        notice = PetNotice()
        self.assertIsNone(notice.select(snapshot(0, None, []), False, 0))
        rule = snapshot(source="rule", lines=["Wait a moment"])
        final = snapshot()
        self.link.set_pet(rule)
        self.assertIsNone(notice.select(self.link.pet, True, 0))
        self.assertIs(notice.select(self.link.pet, False, 4000), rule)
        self.link.set_pet(final)
        self.link.set_pet(rule)
        self.assertIs(notice.select(self.link.pet, False, 4100), final)
        self.assertIsNone(notice.select(self.link.pet, True, 5100))
        self.assertIs(notice.select(self.link.pet, False, 8100), final)
        self.link.set_pet(snapshot())
        self.assertIsNone(notice.select(self.link.pet, False, 11100))

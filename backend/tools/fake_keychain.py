"""Exercise two simulated keychains against the local Firebase emulators."""
import argparse
import secrets
import sys
import time

import requests


class Keychain:
    def __init__(self, api, device, token):
        self.api, self.device = api.rstrip("/"), device
        self.h = {"X-Device-Id": device, "Authorization": f"Bearer {token}"}

    def _eid(self):
        return f"{self.device}-{secrets.token_hex(6)}"

    def call(self, method, path, **kw):
        with requests.Session() as session:
            session.trust_env = False
            with session.request(method, self.api + path, headers=self.h,
                                 timeout=60, allow_redirects=False, **kw) as response:
                response.raise_for_status()
                return response.json()

    def event(self, etype, payload=None, event_id=None):
        eid = event_id or self._eid()
        res = self.call("POST", "/event", json={"event_id": eid, "type": etype, "payload": payload or {}})
        return eid, res

    def poll(self):
        return self.call("GET", "/poll")["events"]

    def ack(self, events):
        return self.call("POST", "/ack", json={"event_ids": [e["event_id"] for e in events]})

    def drain(self):
        evs = self.poll()
        self.ack(evs)
        return evs


passed = failed = 0


def check(name, cond, detail=""):
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}  {detail}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--a", default="keychain-a")
    ap.add_argument("--b", default="keychain-b")
    ap.add_argument("--token-a", required=True)
    ap.add_argument("--token-b", required=True)
    args = ap.parse_args()
    if args.api != "http://127.0.0.1:5001/demo-ldr/us-central1/api":
        ap.error("This diagnostic requires the local demo-ldr Functions emulator.")
    A = Keychain(args.api, args.a, args.token_a)
    B = Keychain(args.api, args.b, args.token_b)
    A.drain(), B.drain()

    print("Mood + companion")
    A.event("mood", {"mood": "happy"})
    evs = B.drain()
    types = [e["type"] for e in evs]
    check("B receives mood", "mood" in types, types)
    check("B receives a companion message", "companion" in types, types)
    comp = [e for e in evs if e["type"] == "companion"]
    check("companion text fits the OLED (<= 60 chars)",
          all(len(e["payload"]["text"]) <= 60 for e in comp), comp)

    print("Hug")
    A.event("hug")
    check("B receives hug", [e["type"] for e in B.drain()] == ["hug"])

    print("Dedupe")
    eid, _ = A.event("checkin", {"text": "I'm home"})
    _, res = A.event("checkin", {"text": "I'm home"}, event_id=eid)
    check("retry with same event_id is a duplicate", res.get("duplicate") is True, res)
    evs = B.drain()
    check("B gets the check-in once", [e["type"] for e in evs].count("checkin") == 1, evs)

    print("Offline replay order")
    ids = [A.event("hug")[0] for _ in range(3)]
    time.sleep(1)
    hugs = [e for e in B.drain() if e["type"] == "hug"]
    got = [event["event_id"] for event in hugs]
    created = [event["created"] for event in hugs]
    check("all 3 arrive once, ordered by creation timestamp",
          sorted(got) == sorted(ids) and created == sorted(created), got)
    check("nothing left after ack", B.poll() == [])

    print("Space Mode")
    A.event("space_mode", {"on": True})
    _, res = A.event("mood", {"mood": "sad"})
    check("mood dropped while in Space Mode", res.get("dropped") == "space_mode", res)
    A.event("checkin", {"text": "Call me"})
    types = [e["type"] for e in B.drain()]
    check("check-in still delivered, no companion", types == ["checkin"], types)
    A.event("space_mode", {"on": False})

    print("SOS via phone")
    eid, _ = A.event("sos")
    A.call("POST", "/sos", json={"event_id": eid, "lat": 40.8075, "lon": -73.9626, "accuracy_m": 15})
    evs = B.drain()
    check("B gets exactly one SOS", [e["type"] for e in evs].count("sos") == 1, evs)
    check("SOS event carries no location", all(not e["payload"] for e in evs if e["type"] == "sos"))
    latest = B.call("GET", "/sos/latest")["sos"]
    check("B's phone can fetch the location", latest and latest.get("lat") == 40.8075, latest)

    print(f"\n{passed} passed, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()

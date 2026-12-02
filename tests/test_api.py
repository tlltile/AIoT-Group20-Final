from datetime import datetime, timedelta, timezone
import os
import secrets
import unittest
from unittest.mock import Mock, patch

from backend import firestore_service as store
from backend.app import create_app
from backend.device_auth import configured_pair


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.tokens = {d: secrets.token_urlsafe(32) for d in ("device_A", "device_B")}
        self.store = Mock(spec=store)
        self.client = create_app(self.tokens, self.store).test_client()
        self.a, self.b = ({"Authorization": "Bearer " + t} for t in self.tokens.values())
        guard = patch.object(store, "_client", side_effect=AssertionError("Unexpected DB access"))
        self.db = guard.start()
        self.addCleanup(guard.stop)
        self.addCleanup(self.db.assert_not_called)

    def test_health_without_credentials(self):
        with patch.dict(os.environ, {}, clear=True):
            client = create_app().test_client()
            self.assertEqual(client.get("/health").json, {"status": "ok"})
            self.assertEqual(client.get("/events", headers=self.a).status_code, 401)

    def test_fail_closed_configuration(self):
        for token in (None, "", "short", " " * 43, self.tokens["device_A"]):
            with self.subTest(case=token is None):
                config = dict(self.tokens, device_B=token)
                client = create_app(config, self.store).test_client()
                self.assertEqual(client.get("/events", headers=self.a).status_code, 401)
        self.assertFalse(self.store.mock_calls)

    def test_environment_pair(self):
        with patch.dict(os.environ, dict(DEVICE_A_TOKEN=self.tokens["device_A"],
                                         DEVICE_B_TOKEN=self.tokens["device_B"])):
            self.assertEqual(configured_pair(), tuple(self.tokens.items()))

    def test_reject_before_service(self):
        for method, path in (("GET", "/events"), ("POST", "/events"), ("POST", "/events/ack")):
            for header in ("", "Basic x", "Bearer wrong", "Bearer é"):
                response = self.client.open(path, method=method, headers={"Authorization": header})
                self.assertEqual(response.status_code, 401)
        self.assertFalse(self.store.mock_calls)

    def test_send_and_replay(self):
        self.store.send_event.side_effect = [("h", True), ("h", False), ("m", True)]
        heart = {"type": "heart", "request_id": "one"}
        for created in (True, False):
            r = self.client.post("/events", json=heart, headers=self.a)
            self.assertEqual(r.status_code, 201 if created else 200)
            self.assertEqual(r.json, {"event_id": "h", "created": created})
            self.store.send_event.assert_called_with("device_A", "device_B", "one", "heart", None)
        mood = {"type": "mood", "mood": "Good", "request_id": "two"}
        self.assertEqual(self.client.post("/events", json=mood, headers=self.b).status_code, 201)
        self.store.send_event.assert_called_with("device_B", "device_A", "two", "mood", "Good")

    def test_bad_bodies(self):
        client = create_app(self.tokens).test_client()
        heart = {"type": "heart", "request_id": "id"}
        for body in ([], {}, {"type": "heart"}, dict(heart, sender_id="x"),
                     dict(heart, recipient_id="y"), dict(heart, mood=None),
                     dict(heart, type="other"), dict(heart, request_id="x/y"),
                     dict(heart, type="mood", mood="bad"), dict(heart, type="mood")):
            self.assertEqual(client.post("/events", json=body, headers=self.a).status_code, 400)
        for body, media, status in (("{", "application/json", 400), ("{}", "text/plain", 415),
                                    ("x" * 2049, "application/json", 413)):
            self.assertEqual(client.post("/events", data=body, content_type=media,
                                         headers=self.a).status_code, status)
        for body in ({"event_id": "a/b"}, {"event_id": "ok", "recipient_id": "other"}):
            self.assertEqual(client.post("/events/ack", json=body, headers=self.a).status_code, 400)

    def test_pending_and_utc(self):
        stamp = datetime(2026, 1, 1, 2, tzinfo=timezone(timedelta(hours=2)))
        self.store.get_pending_events.return_value = [{"created_at": stamp}]
        for headers, device in ((self.a, "device_A"), (self.b, "device_B")):
            r = self.client.get("/events?limit=1", headers=headers)
            self.assertEqual(r.json["events"][0]["created_at"], "2026-01-01T00:00:00.000000Z")
            self.store.get_pending_events.assert_called_with(device, 1)

    def test_invalid_queries(self):
        for query in ("limit=0", "limit=101", "limit=-2", "limit=a", "limit=1&limit=2",
                      "recipient_id=other"):
            self.assertEqual(self.client.get("/events?" + query, headers=self.a).status_code, 400)
        self.assertFalse(self.store.mock_calls)

    def test_ack_repeat_and_isolation(self):
        self.store.acknowledge_event.side_effect = [True, False, PermissionError(), KeyError()]
        for changed in (True, False):
            r = self.client.post("/events/ack", json={"event_id": "h"}, headers=self.b)
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.json, {"event_id": "h", "changed": changed, "acknowledged": True})
            self.store.acknowledge_event.assert_called_with("h", "device_B")
        for _ in range(2):
            r = self.client.post("/events/ack", json={"event_id": "h"}, headers=self.a)
            self.assertEqual((r.status_code, r.json), (404, {"error": "Not Found"}))
            self.store.acknowledge_event.assert_called_with("h", "device_A")

    def test_conflicts_and_failure(self):
        self.store.send_event.side_effect = store.EventConflict()
        self.store.acknowledge_event.side_effect = store.EventConflict()
        for path, body in (("/events", {"type": "heart", "request_id": "id"}),
                           ("/events/ack", {"event_id": "h"})):
            self.assertEqual(self.client.post(path, json=body, headers=self.a).status_code, 409)
        self.store.get_pending_events.side_effect = RuntimeError("internal diagnostic")
        r = self.client.get("/events", headers=self.a)
        self.assertEqual((r.status_code, r.json), (500, {"error": "Internal Server Error"}))

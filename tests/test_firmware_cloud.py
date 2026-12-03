"""Offline checks of the firmware queue and HTTP parser; no board simulation."""
from pathlib import Path
import sys
import unittest
from unittest.mock import Mock, patch

with patch.object(sys, "path", [str(Path(__file__).resolve().parents[1] / "firmware")] + sys.path):
    from cloud_client import ApiError, parse_response
    from mood_keychain import COLORS, Link, NOTICE_MS, event_color, screen_lines


class FirmwareTests(unittest.TestCase):
    def test_display_layout_and_notice_priority(self):
        for height in (32, 64):
            normal = screen_lines(height, "Online", "Good", "Unknown")
            self.assertEqual(normal[:3], ("Online", "You: Good", "Peer: Unknown"))
            lines = screen_lines(height, "Link/TLS retry", "Okay", "Busy",
                                 "Received Heart", "Future reply")
            self.assertEqual(lines[2:4], ("Peer: Busy", "Received Heart"))
            self.assertTrue(all(len(line) <= 16 for line in lines))
            self.assertLessEqual((len(lines)-1) * (8 if height == 32 else 14) + 8, height)
            self.assertEqual(screen_lines(height, "Online", "Good", "Busy",
                                          pet_text="Future reply")[3], "Future reply")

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

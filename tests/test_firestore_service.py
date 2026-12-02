import unittest
from unittest.mock import Mock, patch

from backend import firestore_service as service


def snapshot(key, **fields):
    return Mock(id=key, exists=True, to_dict=Mock(return_value=fields))


class EventTests(unittest.TestCase):
    def setUp(self):
        factory = patch.object(service, "_client")
        self.factory = factory.start()
        self.addCleanup(factory.stop)
        self.client = self.factory.return_value
        self.events = self.client.collection.return_value
        self.ref = self.events.document.return_value
        self.ref.id = "auto"
        wrapper = patch.object(service.firestore, "transactional", lambda fn: fn)
        wrapper.start()
        self.addCleanup(wrapper.stop)

    def check_created(self, kind, **extra):
        self.client.collection.assert_called_with("events")
        self.events.document.assert_called_with()
        self.ref.set.assert_called_with({
            "event_id": "auto", "type": kind, "sender_id": "a", "recipient_id": "b",
            "status": "pending", "created_at": service.firestore.SERVER_TIMESTAMP, **extra,
        })

    def test_create_heart(self):
        self.assertEqual(service.create_heart_event("a", "b"), "auto")
        self.check_created("heart")

    def test_create_moods(self):
        for mood in ("Good", "Okay", "Tired", "Busy"):
            with self.subTest(mood=mood):
                self.assertEqual(service.create_mood_event("a", "b", mood), "auto")
                self.check_created("mood", mood=mood)

    def test_invalid_moods(self):
        for mood in ("good", "Okay ", "", None, [], 1):
            with self.subTest(mood=mood), self.assertRaises(ValueError):
                service.create_mood_event("a", "b", mood)
        self.factory.assert_not_called()

    def test_invalid_ids(self):
        for bad in (None, 1, "", " a", "a ", "a b", "a\nb", "a/b", ".", "..",
                    "__bad__", "é" * 751, "\ud800"):
            for fn, args in (
                (service.create_heart_event, (bad, "b")),
                (service.create_mood_event, ("a", bad, "Busy")),
                (service.get_event, (bad,)),
                (service.get_pending_events, (bad,)),
                (service.acknowledge_event, (bad, "b")),
                (service.acknowledge_event, ("auto", bad)),
            ):
                with self.subTest(fn=fn.__name__, bad=bad), self.assertRaises(ValueError):
                    fn(*args)
        self.factory.assert_not_called()

    def test_self_send(self):
        for fn, args in ((service.create_heart_event, ("a", "a")),
                         (service.create_mood_event, ("a", "a", "Good"))):
            with self.assertRaises(ValueError):
                fn(*args)
        self.factory.assert_not_called()

    def test_existing_heart(self):
        fields = dict(event_id="old", type="heart", sender_id="a", recipient_id="b",
                      status="pending", created_at=123)
        self.ref.get.return_value = snapshot("old", **fields)
        self.assertEqual(service.get_event("old"), fields)

    def test_legacy_direct_read(self):
        self.ref.get.return_value = snapshot("test_heart_001", type="heart")
        self.assertEqual(service.get_event("test_heart_001"),
                         {"event_id": "test_heart_001", "type": "heart"})
        self.events.document.assert_called_once_with("test_heart_001")

    def test_missing_event(self):
        self.ref.get.return_value.exists = False
        self.assertIsNone(service.get_event("missing"))

    def test_pending_query(self):
        # Each assertion checks one stage of the real SDK's fluent query interface.
        for recipient, count in (("a", 1), ("b", 20), ("c", 100)):
            with self.subTest(recipient=recipient):
                by_recipient = self.events.where.return_value
                by_status = by_recipient.where.return_value
                by_time = by_status.order_by.return_value
                by_id = by_time.order_by.return_value
                by_id.limit.return_value.stream.return_value = [snapshot("first")]
                args = () if count == 20 else (count,)
                self.assertEqual(service.get_pending_events(recipient, *args),
                                 [{"event_id": "first"}])
                for parent, field, value in ((self.events, "recipient_id", recipient),
                                              (by_recipient, "status", "pending")):
                    condition = parent.where.call_args.kwargs["filter"]
                    self.assertEqual((condition.field_path, condition.op_string, condition.value),
                                     (field, "==", value))
                by_status.order_by.assert_called_with("created_at")
                by_time.order_by.assert_called_with("__name__")
                by_id.limit.assert_called_with(count)

    def test_pending_batch_with_mixed_documents(self):
        # Model field existence and ascending order locally for this fixture.
        rows = [snapshot(key, recipient_id=recipient, status=status, **fields)
                for key, recipient, status, fields in (
                    ("z", "b", "pending", {"created_at": 1}),
                    ("legacy", "b", "pending", {}),
                    ("other", "a", "pending", {"created_at": 0}),
                    ("done", "b", "acknowledged", {"created_at": 0}),
                    ("new", "b", "pending", {"created_at": 2}),
                    ("a", "b", "pending", {"created_at": 1}),
                )]
        orders = []

        def where(*, filter):
            rows[:] = [r for r in rows if r.to_dict().get(filter.field_path) == filter.value]
            return self.events

        def order_by(field):
            orders.append(field)
            if field != "__name__":
                rows[:] = [r for r in rows if field in r.to_dict()]
            return self.events

        def limit(size):
            rows.sort(key=lambda r: tuple(r.id if f == "__name__" else r.to_dict()[f]
                                          for f in orders))
            return Mock(stream=Mock(return_value=rows[:size]))

        self.events.where.side_effect = where
        self.events.order_by.side_effect = order_by
        self.events.limit.side_effect = limit
        self.assertEqual([e["event_id"] for e in service.get_pending_events("b", 2)],
                         ["a", "z"])

    def test_invalid_limits(self):
        for limit in (0, -1, 101, 2.5, True, None):
            with self.assertRaises(ValueError):
                service.get_pending_events("b", limit)
        self.factory.assert_not_called()

    def test_acknowledge_and_repeat(self):
        tx = self.client.transaction.return_value
        self.ref.get.side_effect = [
            snapshot("x", recipient_id="b", status="pending"),
            snapshot("x", recipient_id="b", status="acknowledged", acknowledged_at=123),
        ]
        self.assertTrue(service.acknowledge_event("x", "b"))
        self.assertFalse(service.acknowledge_event("x", "b"))
        self.ref.get.assert_called_with(transaction=tx)
        tx.update.assert_called_once_with(self.ref, {
            "status": "acknowledged", "acknowledged_at": service.firestore.SERVER_TIMESTAMP,
        })

    def test_missing_ack(self):
        self.ref.get.return_value.exists = False
        with self.assertRaises(KeyError):
            service.acknowledge_event("x", "b")
        self.client.transaction.return_value.update.assert_not_called()

    def test_unauthorized_ack(self):
        for status in ("pending", "acknowledged"):
            self.ref.get.return_value = snapshot("x", recipient_id="b", status=status)
            with self.assertRaises(PermissionError):
                service.acknowledge_event("x", "c")
        self.client.transaction.return_value.update.assert_not_called()

    def test_invalid_transition(self):
        self.ref.get.return_value = snapshot("x", recipient_id="b", status="closed")
        with self.assertRaises(ValueError):
            service.acknowledge_event("x", "b")
        self.client.transaction.return_value.update.assert_not_called()


class SendTransactionTests(unittest.TestCase):
    """Exercise transaction callbacks against stored fixtures without ADC."""

    def setUp(self):
        self.docs = {}
        self.ops = []
        self.tx = Mock()
        client = Mock()
        client.transaction.return_value = self.tx
        client.collection.side_effect = self.collection
        client_patch = patch.object(service, "_client", return_value=client)
        client_patch.start()
        self.addCleanup(client_patch.stop)
        wrapper = patch.object(service.firestore, "transactional", lambda callback: callback)
        wrapper.start()
        self.addCleanup(wrapper.stop)
        self.tx.create.side_effect = self.create
        self.tx.set.side_effect = self.write

    def collection(self, name):
        def document(key=None):
            key = key or f"auto-{len(self.docs)}"
            path = (name, key)
            ref = Mock(id=key, path=path)

            def read(transaction=None):
                if name == "send_requests":
                    self.assertIs(transaction, self.tx)
                return Mock(exists=path in self.docs,
                            to_dict=Mock(return_value=self.docs.get(path)))

            ref.get.side_effect = read
            return ref
        return Mock(document=document)

    def create(self, ref, data):
        self.assertNotIn(ref.path, self.docs)
        self.write(ref, data)

    def write(self, ref, data):
        self.ops.append(ref.path)
        self.docs[ref.path] = data

    def test_mood_replay_preserves_newer_state(self):
        self.assertIsNone(service.get_latest_mood("a"))
        first, _ = service.send_event("a", "b", "one", "mood", "Good")
        second, created = service.send_event("a", "b", "two", "mood", "Busy")
        self.assertTrue(created)
        self.assertNotEqual(first, second)
        self.assertEqual(service.send_event("a", "b", "one", "mood", "Good"), (first, False))
        self.assertEqual(len(self.ops), 6)
        self.assertEqual(service.get_latest_mood("a"), {
            "mood": "Busy", "event_id": second, "updated_at": service.firestore.SERVER_TIMESTAMP})
        self.assertEqual(self.docs["events", first], {
            "event_id": first, "sender_id": "a", "recipient_id": "b", "mood": "Good",
            "type": "mood", "status": "pending", "created_at": service.firestore.SERVER_TIMESTAMP})

    def test_conflict_and_sender_scope(self):
        first, created = service.send_event("a", "b", "one", "heart")
        self.assertTrue(created)
        self.assertEqual(service.send_event("a", "b", "one", "heart"), (first, False))
        with self.assertRaises(service.EventConflict):
            service.send_event("a", "b", "one", "mood", "Good")
        self.assertEqual(len(self.ops), 2)
        second, created = service.send_event("b", "a", "one", "heart")
        self.assertTrue(created)
        self.assertNotEqual(first, second)
        self.assertIsNone(service.get_latest_mood("a"))

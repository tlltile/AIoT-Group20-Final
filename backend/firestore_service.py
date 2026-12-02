from functools import lru_cache

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

PROJECT_ID = "eecs-e4764-aiot"
MOODS = ("Good", "Okay", "Tired", "Busy")


@lru_cache(maxsize=1)
def _client():
    return firestore.Client(project=PROJECT_ID)


def _validate_id(value, name):
    if (not isinstance(value, str) or not value or not value.isprintable()
            or any(ch.isspace() for ch in value) or "/" in value
            or value in (".", "..") or len(value.encode("utf-8")) > 1500
            or (value.startswith("__") and value.endswith("__"))):
        raise ValueError(f"Invalid {name}")


def _event(snapshot):
    return {**snapshot.to_dict(), "event_id": snapshot.id}


def get_event(event_id):
    _validate_id(event_id, "event_id")
    snapshot = _client().collection("events").document(event_id).get()
    return _event(snapshot) if snapshot.exists else None


def _create(sender_id, recipient_id, event_type, **fields):
    _validate_id(sender_id, "sender_id")
    _validate_id(recipient_id, "recipient_id")
    if sender_id == recipient_id:
        raise ValueError("Sender and recipient must be different")
    ref = _client().collection("events").document()
    ref.set({
        "event_id": ref.id,
        "type": event_type,
        "sender_id": sender_id,
        "recipient_id": recipient_id,
        "status": "pending",
        "created_at": firestore.SERVER_TIMESTAMP,
        **fields,
    })
    return ref.id


def create_heart_event(sender_id, recipient_id):
    return _create(sender_id, recipient_id, "heart")


def create_mood_event(sender_id, recipient_id, mood):
    if mood not in MOODS:
        raise ValueError("Unsupported mood")
    return _create(sender_id, recipient_id, "mood", mood=mood)


def get_pending_events(recipient_id, limit=20):
    _validate_id(recipient_id, "recipient_id")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    query = (_client().collection("events")
             .where(filter=FieldFilter("recipient_id", "==", recipient_id))
             .where(filter=FieldFilter("status", "==", "pending"))
             .order_by("created_at").order_by("__name__").limit(limit))
    return [_event(snapshot) for snapshot in query.stream()]


def _apply_ack(transaction, ref, recipient_id):
    snapshot = ref.get(transaction=transaction)
    if not snapshot.exists:
        raise KeyError(ref.id)
    event = snapshot.to_dict()
    if event.get("recipient_id") != recipient_id:
        raise PermissionError("Recipient mismatch")
    if event.get("status") == "acknowledged":
        return False
    if event.get("status") != "pending":
        raise ValueError("Only pending events can be acknowledged")
    transaction.update(ref, {
        "status": "acknowledged",
        "acknowledged_at": firestore.SERVER_TIMESTAMP,
    })
    return True


def acknowledge_event(event_id, recipient_id):
    _validate_id(event_id, "event_id")
    _validate_id(recipient_id, "recipient_id")
    client = _client()
    ref = client.collection("events").document(event_id)
    return firestore.transactional(_apply_ack)(client.transaction(), ref, recipient_id)

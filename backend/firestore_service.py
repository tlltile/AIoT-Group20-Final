from functools import lru_cache
from hashlib import sha256
import re

from google.cloud import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

PROJECT_ID = "eecs-e4764-aiot"
MOODS = ("Good", "Okay", "Tired", "Busy")


class EventConflict(ValueError):
    """The request conflicts with a stored event or send receipt."""


class InvalidEventInput(ValueError):
    """An argument failed service validation before database access."""


@lru_cache(maxsize=1)
def _client():
    return firestore.Client(project=PROJECT_ID)


def _validate_id(value, name):
    if (not isinstance(value, str) or not value or not value.isprintable()
            or any(ch.isspace() for ch in value) or "/" in value
            or value in (".", "..") or len(value.encode("utf-8")) > 1500
            or (value.startswith("__") and value.endswith("__"))):
        raise InvalidEventInput(f"Invalid {name}")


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
        raise EventConflict("Only pending events can be acknowledged")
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


def send_event(sender_id, recipient_id, request_id, event_type, mood=None, *, pet_outbox=False):
    """Return (event_id, created) for a device-scoped idempotent send."""
    _validate_id(sender_id, "sender_id")
    _validate_id(recipient_id, "recipient_id")
    if sender_id == recipient_id:
        raise InvalidEventInput("Sender and recipient must differ")
    if not isinstance(request_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", request_id):
        raise InvalidEventInput("Invalid request_id")
    if event_type not in ("heart", "mood"):
        raise InvalidEventInput("Invalid event type")
    if (event_type == "heart" and mood is not None) or (event_type == "mood" and mood not in MOODS):
        raise InvalidEventInput("Invalid mood")

    client = _client()
    # IDs cannot contain NUL, so the encoded pair has an unambiguous boundary.
    key = sha256(f"{sender_id}\0{request_id}".encode()).hexdigest()
    receipt = client.collection("send_requests").document(key)
    event = client.collection("events").document()
    payload = {"type": event_type, "recipient_id": recipient_id}
    if event_type == "mood":
        payload["mood"] = mood

    @firestore.transactional
    def send(transaction):
        previous = receipt.get(transaction=transaction)
        if previous.exists:
            stored = previous.to_dict()
            if stored["payload"] != payload:
                raise EventConflict("Request ID already used for another payload")
            return stored["event_id"], False

        stamp = firestore.SERVER_TIMESTAMP
        transaction.create(event, {**payload, "sender_id": sender_id, "event_id": event.id,
                                   "status": "pending", "created_at": stamp})
        transaction.create(receipt, {"event_id": event.id, "payload": payload})
        if event_type == "mood":
            state = client.collection("latest_moods").document(sender_id)
            transaction.set(state, {"mood": mood, "event_id": event.id, "updated_at": stamp})
        if pet_outbox:
            from backend.pet_firestore import pair_ref
            pair = pair_ref(client, sender_id, recipient_id)
            transaction.create(pair.collection("outbox").document(event.id), {
                "sender": "device_A" if sender_id < recipient_id else "device_B",
                "kind": event_type, "mood": mood, "created_at": stamp,
            })
        return event.id, True

    return send(client.transaction())


def get_latest_mood(device_id):
    """Return the latest explicit Mood record for this device, or None."""
    _validate_id(device_id, "device_id")
    snapshot = _client().collection("latest_moods").document(device_id).get()
    return snapshot.to_dict() if snapshot.exists else None

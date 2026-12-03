"""Firestore outbox consumer. Claim commits a fallback before calling Gemini."""

from dataclasses import asdict
from hashlib import sha256

from google.cloud import firestore

from backend.pet_logic import DEVICES, HISTORY_LIMIT, Interaction, PetState, advance, rule_response
from backend.pet_service import Claim


def pair_ref(client, device, peer):
    key = sha256("\0".join(sorted((device, peer))).encode()).hexdigest()
    return client.collection("shared_pets").document(key)


def initial_state():
    return {
        "revision": 0, "state": asdict(PetState()), "moods": dict.fromkeys(DEVICES),
        "history": [], "lines": [], "source": None, "event_id": None,
    }


class FirestorePetStore:
    def __init__(self, client, device, peer):
        self.client = client
        self.ref = pair_ref(client, device, peer)
        self.queue = self.ref.collection("outbox")

    def latest(self):
        snapshot = self.ref.get()
        return snapshot.to_dict() if snapshot.exists else initial_state()

    def next_event(self):
        for snapshot in self.queue.order_by("created_at").order_by("__name__").limit(1).stream():
            data = snapshot.to_dict()
            return Interaction(snapshot.id, data["sender"], data["kind"], data.get("mood"))
        return None

    def claim(self, event):
        job = self.queue.document(event.event_id)
        receipt = self.ref.collection("receipts").document(event.event_id)

        @firestore.transactional
        def apply(transaction):
            if not job.get(transaction=transaction).exists:
                return None
            snapshot = self.ref.get(transaction=transaction)
            current = snapshot.to_dict() if snapshot.exists else initial_state()
            revision = current["revision"] + 1
            state = advance(PetState(**current["state"]), event)
            moods = current["moods"]
            if event.kind == "mood":
                moods[event.sender] = event.mood
            history = tuple(Interaction(**item) for item in current["history"])
            transaction.create(receipt, {"revision": revision})
            transaction.delete(job)
            transaction.set(self.ref, {
                "revision": revision, "state": asdict(state), "moods": moods,
                "history": [asdict(item) for item in (*history, event)[-HISTORY_LIMIT:]],
                "lines": list(rule_response(event, moods)), "source": "rule",
                "event_id": event.event_id,
            })
            return Claim(revision, state, tuple(moods[device] for device in DEVICES), history)

        return apply(self.client.transaction())

    def finish(self, revision, result):
        @firestore.transactional
        def apply(transaction):
            current = self.ref.get(transaction=transaction).to_dict()
            if current["revision"] == revision:
                transaction.update(self.ref, {"lines": list(result.lines), "source": result.source})

        apply(self.client.transaction())

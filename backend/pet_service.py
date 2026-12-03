"""Event-driven pet processing with an atomic claim and independent inference."""

from dataclasses import asdict, dataclass
from threading import Lock
from typing import Protocol

from backend.pet_logic import (
    DEVICES, HISTORY_LIMIT, Interaction, PetState, advance, oled_line,
    rule_response, validate_response,
)


@dataclass(frozen=True)
class Result:
    lines: tuple[str, ...]
    source: str
    failure: str | None = None


@dataclass(frozen=True)
class Claim:
    revision: int
    state: PetState
    moods: tuple[str | None, str | None]
    history: tuple[Interaction, ...]


class Generator(Protocol):
    def generate(self, context: dict) -> str | None: ...


class PetStore(Protocol):
    """One store is scoped to one pair. Claim and finish are atomic operations."""

    def claim(self, event: Interaction) -> Claim | None:
        """Deduplicate, advance state, and save the event. Return prior history."""
        ...

    def finish(self, revision: int, result: Result) -> None:
        """Save the response only if it is for the current revision."""
        ...


class InMemoryPetStore:
    def __init__(self):
        self._lock = Lock()
        self._seen = set()
        self._state = PetState()
        self._moods = dict.fromkeys(DEVICES)
        self._history = ()
        self._revision = 0
        self._last_response = None

    @property
    def last_response(self):
        with self._lock:
            return self._last_response

    def claim(self, event):
        with self._lock:
            if event.event_id in self._seen:
                return None
            self._state = advance(self._state, event)
            if event.kind == "mood":
                self._moods[event.sender] = event.mood
            self._seen.add(event.event_id)
            self._revision += 1
            claim = Claim(self._revision, self._state, tuple(self._moods.values()), self._history)
            self._history = (*self._history, event)[-HISTORY_LIMIT:]
            # Retain a usable response even if the worker stops during inference.
            self._last_response = rule_response(event, self._moods)
            return claim

    def finish(self, revision, result):
        with self._lock:
            if revision == self._revision:
                self._last_response = result.lines


def interaction_data(event):
    return {"sender": event.sender, "kind": event.kind, "mood": event.mood}


class PetService:
    def __init__(self, store: PetStore, generator: Generator | None = None, name="Mochi"):
        if not oled_line(name):
            raise ValueError("Expected a printable pet name of up to 16 characters")
        self.store = store
        self.generator = generator
        self.name = name

    def process(self, event, *, include_history=True):
        claim = self.store.claim(event)
        if claim is None:
            return None
        moods = dict(zip(DEVICES, claim.moods))
        fallback = rule_response(event, moods)
        result = Result(fallback, "rule")
        if self.generator is not None:
            context = {
                "pet_name": self.name, "state": asdict(claim.state),
                "current": interaction_data(event), "moods": moods,
            }
            if include_history:
                context["history"] = [interaction_data(item) for item in claim.history]
            try:
                raw = self.generator.generate(context)
            except Exception:
                result = Result(fallback, "fallback", "unavailable")
            else:
                try:
                    result = Result(validate_response(raw), "generated")
                except ValueError:
                    result = Result(fallback, "fallback", "invalid")
        self.store.finish(claim.revision, result)
        return result

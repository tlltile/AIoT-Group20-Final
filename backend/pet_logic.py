"""Deterministic state and the shared OLED response contract."""

from dataclasses import dataclass
import json
import re

HISTORY_LIMIT = 6
DEVICES = ("device_A", "device_B")
MOOD_DELTAS = {"Good": (5, 2), "Okay": (1, 0), "Tired": (0, -4), "Busy": (0, -2)}


@dataclass(frozen=True)
class Interaction:
    event_id: str
    sender: str
    kind: str
    mood: str | None = None

    def __post_init__(self):
        if not self.event_id or self.sender not in DEVICES:
            raise ValueError("Expected an accepted event ID and paired sender")
        if (self.kind, self.mood) != ("heart", None) and (
            self.kind != "mood" or self.mood not in MOOD_DELTAS
        ):
            raise ValueError("Expected a Heart or an explicit Mood")


@dataclass(frozen=True)
class PetState:
    happiness: int = 50
    energy: int = 50
    bond: int = 0


def advance(state: PetState, event: Interaction) -> PetState:
    happiness, energy, bond = (4, 1, 3) if event.kind == "heart" else (
        *MOOD_DELTAS[event.mood], 1
    )
    return PetState(*(min(100, max(0, value)) for value in (
        state.happiness + happiness, state.energy + energy, state.bond + bond
    )))


def oled_line(value):
    return isinstance(value, str) and value == value.strip() and bool(
        re.fullmatch(r"[ -~]{1,16}", value)
    )


def validate_response(raw):
    if not isinstance(raw, str) or len(raw) > 256:
        raise ValueError("Missing or oversized model response")
    data = json.loads(raw)
    if not isinstance(data, dict) or set(data) != {"lines"}:
        raise ValueError("Expected an object with lines")
    lines = data["lines"]
    if not isinstance(lines, list) or not 1 <= len(lines) <= 2 or not all(map(oled_line, lines)):
        raise ValueError("Expected one or two printable ASCII OLED lines")
    return tuple(lines)


def rule_response(event: Interaction, moods: dict) -> tuple[str, ...]:
    if event.kind == "heart":
        if "Tired" in moods.values():
            return ("Heart received", "A quiet moment")
        if "Busy" in moods.values():
            return ("Heart received", "A little hello")
        return ("Heart received", "Closer together")
    return {
        "Good": ("Mood shared", "Savor the good"),
        "Okay": ("Mood shared", "Here with you"),
        "Tired": ("Mood shared", "Rest if you can"),
        "Busy": ("Mood shared", "One step at once"),
    }[event.mood]

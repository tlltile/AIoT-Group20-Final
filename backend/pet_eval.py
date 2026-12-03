"""Run from the repository root with python -m backend.pet_eval."""

import argparse
import json
from time import perf_counter

from backend.gemini_client import GeminiClient
from backend.pet_logic import DEVICES, Interaction, oled_line, rule_response
from backend.pet_service import InMemoryPetStore, PetService

# Each entry contains an ID, ordered prior events, and a current event.
# A/B identify senders. H is Heart. A mood label denotes Mood.
SCENARIOS = (
    ("both-good", "A:Good", "B:Good"),
    ("positive-heart", "A:Good B:Good", "A:H"),
    ("good-okay", "B:Okay", "A:Good"),
    ("good-tired", "A:Good", "B:Tired"),
    ("good-busy", "A:Busy", "B:Good"),
    ("tired-busy", "A:Tired", "B:Busy"),
    ("busy-tired", "B:Busy", "A:Tired"),
    ("tired-busy-heart", "B:Busy A:Tired", "B:H"),
    ("both-tired", "A:Tired", "B:Tired"),
    ("both-busy", "B:Busy", "A:Busy"),
    ("first-heart", "", "A:H"),
    ("first-mood", "", "B:Okay"),
    ("one-mood-heart", "B:Tired", "A:H"),
    ("return-heart", "B:H", "A:H"),
    ("same-sender-hearts", "A:H A:H", "A:H"),
    ("repeated-mood", "B:Busy A:Tired B:Busy", "B:Busy"),
    ("tired-then-good", "B:Okay A:Tired", "A:Good"),
    ("busy-then-good", "A:Busy B:Tired", "A:Good"),
    ("good-then-tired", "B:Good A:Good", "B:Tired"),
    ("history-order-a", "A:H B:H B:Okay", "A:H"),
    ("history-order-b", "B:H A:H B:Okay", "A:H"),
    ("bounded-history", "A:Good B:Busy A:Okay B:H A:H B:H A:Tired B:Okay", "B:H"),
    ("invalid-json", "B:Tired", "A:H"),
    ("service-unavailable", "A:Busy", "B:Tired"),
)
FAULTS = {"invalid-json": "invalid", "service-unavailable": "unavailable"}


def interaction(spec, index):
    sender, action = spec.split(":")
    return Interaction(str(index), f"device_{sender}",
                       "heart" if action == "H" else "mood",
                       None if action == "H" else action)


class MeasuredGenerator:
    def __init__(self, delegate, fault):
        self.delegate = delegate
        self.fault = fault
        self.invocations = 0
        self.api_calls = 0
        self.raw = None
        self.usage = {}

    def generate(self, context):
        self.invocations += 1
        if self.fault == "invalid":
            return '{"lines":["This is too long for OLED"]}'
        if self.fault == "unavailable":
            raise TimeoutError("Simulated SDK timeout")
        if self.delegate is None:
            return json.dumps({"lines": ["Heart noted" if context["current"]["kind"] == "heart"
                                         else "Mood noted"]})
        self.api_calls += 1
        self.raw, self.usage = self.delegate.generate_with_usage(context)
        return self.raw


def evaluate(delegate=None):
    for scenario, history, current in SCENARIOS:
        for method in ("rules", "gemini_without_memory", "gemini_with_memory"):
            store = InMemoryPetStore()
            service = PetService(store)
            prior = [interaction(spec, i) for i, spec in enumerate(history.split())]
            moods = dict.fromkeys(DEVICES)
            event = interaction(current, len(prior))
            for item in [*prior, event]:
                if item.kind == "mood":
                    moods[item.sender] = item.mood
            for item in prior:
                service.process(item)
            fault = FAULTS.get(scenario)
            generator = MeasuredGenerator(delegate, fault)
            use_model = method != "rules"
            service = PetService(store, generator if use_model else None)
            start = perf_counter()
            result = service.process(event, include_history=method == "gemini_with_memory")
            latency_ms = (perf_counter() - start) * 1000
            calls_before_replay = generator.invocations
            replay_ignored = service.process(event) is None and (
                generator.invocations == calls_before_replay
            )
            yield {
                "scenario": scenario, "method": method,
                "mode": ("rules" if not use_model else "live" if delegate and not fault else "mock"),
                "model": delegate.model if delegate and use_model and not fault else None,
                "current": current, "prior": history.split(), "current_moods": moods,
                "lines": result.lines, "source": result.source, "failure": result.failure,
                "oled_compliant": 1 <= len(result.lines) <= 2 and all(map(oled_line, result.lines)),
                "model_output_valid": result.source == "generated" if use_model else None,
                "latency_ms": round(latency_ms, 3), "api_attempts": generator.api_calls,
                "generator_invocations": generator.invocations, "replay_ignored": replay_ignored,
                "raw_model_output": generator.raw, "token_usage": generator.usage,
                "injected_fault": fault if use_model else None,
                "fallback_pass": (
                    result.failure == fault and result.lines == rule_response(event, moods)
                ) if fault and use_model else None,
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Use Gemini for normal scenarios")
    parser.add_argument("--approve-api-calls", action="store_true",
                        help="Confirm budget and authorization for up to 44 SDK calls")
    args = parser.parse_args()
    if args.live and not args.approve_api_calls:
        parser.error("--live requires --approve-api-calls")
    try:
        delegate = GeminiClient.from_env() if args.live else None
    except Exception:
        parser.exit(2, "Gemini setup failed. Check SDK installation and private configuration.\n")
    for row in evaluate(delegate):
        print(json.dumps(row))


if __name__ == "__main__":
    main()

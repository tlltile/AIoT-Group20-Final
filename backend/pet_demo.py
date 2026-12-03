"""Offline demo with a fixed stand-in for Gemini."""

from backend.pet_logic import Interaction
from backend.pet_service import InMemoryPetStore, PetService


class MockGemini:
    def generate(self, context):
        print("Mock Gemini input:", context)
        return '{"lines":["Heart received","Rest together"]}'


def main():
    store = InMemoryPetStore()
    PetService(store).process(Interaction("demo-1", "device_A", "mood", "Tired"))
    event = Interaction("demo-2", "device_B", "heart")
    service = PetService(store, MockGemini())
    print("Mock Gemini output:", service.process(event).lines)
    print("Duplicate result:", service.process(event))
    print("Rule-only output:", PetService(store).process(
        Interaction("demo-3", "device_B", "mood", "Busy")
    ).lines)


if __name__ == "__main__":
    main()

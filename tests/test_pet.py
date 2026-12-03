from concurrent.futures import ThreadPoolExecutor
import json
from threading import Event
import unittest
from unittest.mock import Mock

from backend.app import create_app
from backend.gemini_client import GeminiClient
from backend.pet_eval import evaluate
from backend.pet_logic import HISTORY_LIMIT, Interaction, PetState, advance, validate_response
from backend.pet_service import InMemoryPetStore, PetService


def heart(number):
    return Interaction(str(number), "device_A", "heart")


class PetTests(unittest.TestCase):
    def test_bounded_state_and_transitions(self):
        self.assertEqual(advance(PetState(), heart(0)), PetState(54, 51, 3))
        self.assertEqual(advance(PetState(99, 100, 99), heart(0)), PetState(100, 100, 100))
        tired = Interaction("tired", "device_B", "mood", "Tired")
        self.assertEqual(advance(PetState(20, 1, 5), tired), PetState(20, 0, 6))

    def test_output_contract(self):
        self.assertEqual(validate_response('{"lines":["1234567890123456","Hi"]}'),
                         ("1234567890123456", "Hi"))
        for lines in ([], [""], ["A", "B", "C"], ["12345678901234567"], ["é"],
                      ["x\ny"], [" "], "Hi", [1]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                validate_response(json.dumps({"lines": lines}))
        for raw in (None, "garbage", '{"lines":["Hi"],"energy":100}'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_response(raw)

    def test_context_ablation_and_bounded_prior_history(self):
        contexts = []
        for include_history in (True, False):
            store = InMemoryPetStore()
            service = PetService(store)
            service.process(Interaction("old", "device_B", "mood", "Good"))
            for i in range(8):
                service.process(heart(i))
            self.assertIsNone(service.process(Interaction("old", "device_B", "mood", "Good")))
            generator = Mock()
            generator.generate.return_value = '{"lines":["Hello"]}'
            service = PetService(store, generator, name="Pip")
            service.process(Interaction("new", "device_A", "mood", "Busy"),
                            include_history=include_history)
            contexts.append(generator.generate.call_args.args[0])
        with_history, without_history = contexts
        self.assertEqual(with_history["history"],
                         [{"sender": "device_A", "kind": "heart", "mood": None}] * HISTORY_LIMIT)
        self.assertEqual(with_history["moods"], {"device_A": "Busy", "device_B": "Good"})
        self.assertEqual(with_history["pet_name"], "Pip")
        del with_history["history"]
        self.assertEqual(with_history, without_history)

    def test_older_generation_cannot_overwrite_newer_response(self):
        store = InMemoryPetStore()
        started = Event()
        release = Event()
        generator = Mock()

        def generate(context):
            started.set()
            if not release.wait(5):
                raise TimeoutError()
            return '{"lines":["Old response"]}'

        generator.generate.side_effect = generate
        service = PetService(store, generator)
        with ThreadPoolExecutor() as executor:
            pending = executor.submit(service.process, heart(0))
            try:
                self.assertTrue(started.wait(5))
                self.assertEqual(store.last_response, ("Heart received", "Closer together"))
                duplicate = executor.submit(service.process, heart(0))
                self.assertIsNone(duplicate.result(timeout=2))
                fresh = PetService(store).process(Interaction("1", "device_B", "mood", "Busy"))
            finally:
                release.set()
            self.assertEqual(pending.result(timeout=2).source, "generated")
        self.assertEqual(store.last_response, fresh.lines)
        generator.generate.assert_called_once()

    def test_sdk_request(self):
        sdk = Mock()
        sdk.models.generate_content.return_value.text = '{"lines":["Hi"]}'
        client = GeminiClient(sdk, "configured-model")
        self.assertEqual(client.generate({"history": []}), '{"lines":["Hi"]}')
        request = sdk.models.generate_content.call_args.kwargs
        self.assertEqual(request["model"], "configured-model")
        self.assertEqual(request["config"]["response_mime_type"], "application/json")
        self.assertEqual(json.loads(request["contents"]), {"history": []})

    def test_offline_eval_and_faults(self):
        rows = list(evaluate())
        self.assertEqual(len(rows), 72)
        self.assertTrue(all(row["oled_compliant"] and row["replay_ignored"] for row in rows))
        self.assertTrue(all(row["api_attempts"] == 0 for row in rows))
        faults = [row for row in rows if row["injected_fault"]]
        self.assertEqual(len(faults), 4)
        self.assertTrue(all(row["fallback_pass"] and not row["model_output_valid"]
                            for row in faults))

    def test_authenticated_pet_endpoints_and_failure_isolation(self):
        store = Mock()
        store.latest.return_value = {
            "state": {"happiness": 50, "energy": 50, "bond": 0}, "revision": 0,
            "lines": [], "source": None, "event_id": None,
        }
        event = heart(0)
        store.next_event.return_value = event
        store.claim.side_effect = InMemoryPetStore().claim
        generator = Mock()
        generator.generate.side_effect = TimeoutError
        factory = Mock(return_value=store)
        legacy = Mock()
        legacy.get_pending_events.return_value = []
        legacy.send_event.return_value = ("0", True)
        app = create_app({"device_A": "a" * 43, "device_B": "b" * 43},
                         service=legacy, pet_store_factory=factory, generator=generator)
        client = app.test_client()
        auth = {"Authorization": "Bearer " + "a" * 43}
        self.assertEqual(client.get("/pet").status_code, 401)
        self.assertEqual(client.post("/pet/process").status_code, 401)
        self.assertEqual(client.get("/pet", headers=auth).json["revision"], 0)
        self.assertEqual(client.get("/events", headers=auth).status_code, 200)
        self.assertEqual(client.post("/events", headers=auth,
                                     json={"type": "heart", "request_id": "press"}).status_code, 201)
        factory.assert_called_once_with("device_A", "device_B")
        generator.generate.assert_not_called()
        result = client.post("/pet/process", headers=auth)
        self.assertEqual(result.json, {"processed": True, "event_id": "0", "source": "fallback"})
        self.assertEqual(client.post("/pet/process", headers=auth).json, {"processed": False})
        generator.generate.assert_called_once()


if __name__ == "__main__":
    unittest.main()

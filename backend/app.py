from datetime import datetime, timezone
from functools import lru_cache
import os
import re

from flask import Flask, abort, g, request
from flask.json.provider import DefaultJSONProvider
from werkzeug.exceptions import HTTPException

from backend import firestore_service
from backend.device_auth import authenticate, configured_pair
from backend.gemini_client import GeminiClient
from backend.pet_firestore import FirestorePetStore
from backend.pet_service import PetService


class DeviceJSON(DefaultJSONProvider):
    def default(self, value):
        if isinstance(value, datetime):
            return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
        return super().default(value)


def object_body(fields, optional=()):
    if request.mimetype != "application/json":
        abort(415)
    data = request.get_json()
    if not isinstance(data, dict) or not fields <= data.keys() or data.keys() - fields - set(optional):
        abort(400)
    return data


def create_app(tokens=None, service=firestore_service, pet_store_factory=None, generator=None):
    app = Flask(__name__, static_folder=None)
    app.json = DeviceJSON(app)
    app.config["MAX_CONTENT_LENGTH"] = 2048
    devices = configured_pair(tokens)
    use_outbox = service is firestore_service
    if pet_store_factory is None:
        def pet_store_factory(device, peer):
            return FirestorePetStore(firestore_service._client(), device, peer)

    @lru_cache(maxsize=1)
    def gemini():
        return GeminiClient.from_env()

    class ConfiguredGemini:
        def generate(self, context):
            return gemini().generate(context)

    if generator is None and os.getenv("PET_GEMINI_BACKEND"):
        generator = ConfiguredGemini()
    pet_name = os.getenv("PET_NAME", "Mochi")

    @app.before_request
    def identify():
        if request.endpoint in ("send", "pending", "ack", "pet", "process_pet"):
            identity = authenticate(request.headers.get("Authorization", ""), devices)
            if identity is None:
                abort(401)
            g.device, g.peer = identity

    @app.errorhandler(HTTPException)
    def http_error(exc):
        response = exc.get_response()
        response.data = app.json.dumps({"error": exc.name})
        response.content_type = "application/json"
        if exc.code == 401:
            response.headers["WWW-Authenticate"] = "Bearer"
        return response

    @app.errorhandler(Exception)
    def backend_error(exc):
        return {"error": "Internal Server Error"}, 500

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.post("/events")
    def send():
        data = object_body({"type", "request_id"}, ("mood",))
        if ("mood" in data) != (data["type"] == "mood"):
            abort(400)
        try:
            options = {"pet_outbox": True} if use_outbox else {}
            key, created = service.send_event(g.device, g.peer, data["request_id"],
                                              data["type"], data.get("mood"), **options)
        except firestore_service.EventConflict:
            abort(409)
        except firestore_service.InvalidEventInput:
            abort(400)
        return {"event_id": key, "created": created}, 201 if created else 200

    @app.get("/events")
    def pending():
        limits = request.args.getlist("limit")
        if request.args.keys() - {"limit"} or len(limits) > 1:
            abort(400)
        limit = limits[0] if limits else "20"
        if not re.fullmatch(r"[1-9][0-9]{0,2}", limit) or int(limit) > 100:
            abort(400)
        return {"events": service.get_pending_events(g.device, int(limit))}

    @app.post("/events/ack")
    def ack():
        data = object_body({"event_id"})
        try:
            changed = service.acknowledge_event(data["event_id"], g.device)
        except (KeyError, PermissionError):
            abort(404)
        except firestore_service.EventConflict:
            abort(409)
        except firestore_service.InvalidEventInput:
            abort(400)
        return {"event_id": data["event_id"], "acknowledged": True, "changed": changed}

    @app.get("/pet")
    def pet():
        current = pet_store_factory(g.device, g.peer).latest()
        return {
            "name": pet_name, "revision": current["revision"], "state": current["state"],
            "lines": current["lines"], "source": current["source"],
            "event_id": current["event_id"],
        }, 200, {"Cache-Control": "no-store"}

    @app.post("/pet/process")
    def process_pet():
        store = pet_store_factory(g.device, g.peer)
        event = store.next_event()
        if event is None:
            return {"processed": False}
        result = PetService(store, generator, name=pet_name).process(event)
        if result is None:
            return {"processed": False}
        return {"processed": True, "event_id": event.event_id, "source": result.source}

    return app

"""Shared input and output for the ESP32 and Windows cloud test consoles."""

MOODS = ("happy", "calm", "tired", "busy", "sad")
EVENT_PREFIX = "oneboard-"
CANNED = ("Pip says: thinking of you!", "Pip passes on a little hello!")


def validate_url(url):
    if not (url.startswith("https://ldrsharedpet-demo-") and url.endswith(".run.app/api")):
        raise ValueError("Expected the deployed ldrsharedpet-demo HTTPS API URL.")


def show_inbox(events, partner_id):
    ids = []
    for event in events:
        event_id = event["event_id"]
        if event["from"] != partner_id or not event_id.startswith(EVENT_PREFIX):
            continue
        ids.append(event_id)
        kind, payload = event["type"], event["payload"]
        if kind == "companion":
            message = payload.get("text", "")
            valid = (bool(message.strip()) and len(message) <= 60 and message not in CANNED
                     and all(32 <= ord(char) < 127 for char in message))
            verdict = "PASS live companion" if valid else "FAIL stub, fallback, or invalid text"
            print(event_id, verdict + ":", repr(message))
        elif kind == "mood":
            print(event_id, "mood:", payload.get("mood"))
        else:
            print(event_id, kind)
    if not ids:
        print("No pending one-board test events from the paired device.")
    return ids


def run_console(label, partner_id, call, invalid_poll, new_id):
    try:
        invalid_poll()
    except OSError as exc:
        if str(exc) != "HTTP 401 /poll":
            raise
        print("PASS invalid device token rejected (HTTP 401).")
    else:
        raise RuntimeError("Invalid device token was accepted. Stopping.")
    response = call("GET", "/poll")
    if not isinstance(response.get("events"), list):
        raise ValueError("Authenticated poll returned an unexpected response.")
    print("PASS authenticated HTTPS poll (HTTP 200).")
    print("Commands: mood happy|calm|tired|busy|sad, hug, poll, ack, space-off, quit")
    seen = []
    while True:
        try:
            command = input(label + "> ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            return
        try:
            if command == "quit":
                return
            if command == "poll":
                seen = show_inbox(call("GET", "/poll")["events"], partner_id)
            elif command == "ack":
                if not seen:
                    print("Poll for test events before acknowledging them.")
                    continue
                count = call("POST", "/ack", {"event_ids": seen}).get("acked")
                print("ACK:", count, "of", len(seen), "test events. Poll again to verify.")
                if count == len(seen):
                    seen = []
            elif command in ("hug", "space-off") or command.startswith("mood "):
                kind, _, mood = command.partition(" ")
                payload = {}
                if kind == "mood":
                    if mood not in MOODS:
                        print("Use a supported mood:", ", ".join(MOODS))
                        continue
                    payload = {"mood": mood}
                elif kind == "space-off":
                    kind, payload = "space_mode", {"on": False}
                event_id = EVENT_PREFIX + new_id()
                result = call("POST", "/event", {"event_id": event_id, "type": kind, "payload": payload})
                if result == {"ok": True}:
                    print("Sent", kind, event_id)
                else:
                    print("Unexpected event response for", event_id, result)
            elif command:
                print("Use mood <value>, hug, poll, ack, space-off, or quit.")
        except (OSError, ValueError) as exc:
            print("Request failed:", exc)

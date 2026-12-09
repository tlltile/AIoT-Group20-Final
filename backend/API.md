# Keychain REST API

The Cloud Run Python function exports `api` from [demo/main.py](demo/main.py). Both keychains use the same Cloud Run service URL with `/api` appended. For example, `https://ldrsharedpet-demo-REPLACE.run.app/api`. The handler dispatches by HTTP method and path after stripping the optional `/api` prefix. It returns JSON and has no root health route.

Known routes require `X-Device-Id` and `Authorization: Bearer <device token>`. Each Feather sends its own registered device ID and token. Its `PARTNER_ID` is the other Feather’s device ID and is used to check the sender of incoming events. The backend looks up `users/{deviceId}`, compares the token’s SHA-256 to the stored digest, and resolves the pair and partner from that record. Missing credentials, an unknown ID, or a wrong token returns HTTP 401. The Cloud Run deployment permits invocation by the clients, while the handler still enforces application authentication. See [deployment and pairing](DEPLOYMENT.md).

## Routes

| Method and path | Request | Response and behavior |
| --- | --- | --- |
| `POST /event` | `{"event_id":"oneboard-example","type":"mood","payload":{"mood":"sad"}}` | `{"ok":true}`. An existing event document yields `{"ok":true,"duplicate":true}` |
| `GET /poll` | No body | `{"events":[...]}`. Returns up to 20 events addressed to the caller with `acked=false`, ordered by `created` |
| `POST /ack` | `{"event_ids":["oneboard-example","oneboard-example-pet"]}` | `{"ok":true,"acked":2}` when both IDs belong to the recipient. Repeated acknowledgments succeed |
| `GET /weather` | No body | `{"city":"…","temp_c":18,"summary":"clear"}` when a city is configured. Used by the retained Weather menu |

The keychains use these event types with `POST /event`.

- `mood` uses `{"mood":"happy"}`, with happy, calm, tired, busy, and sad as client choices.
- `presence` uses `{"presence":"online"}`, with online, busy, and dnd as client choices.
- `hug` uses an empty payload.
- `checkin` uses `{"text":"I'm home"}`. Both keychains also offer “I'm safe” and “Call me”.
- `space_mode` uses `{"on":true}` or `{"on":false}`. The server updates state directly without adding an inbox event.

`POST /voice` (a WAV body and `event_id` query parameter), `POST /sos`, `GET /sos/latest` and `POST /profile` are retained server routes. The backend also accepts `sos` as an event type with the location stripped. Voice capture, BLE SOS relay, and city switching are reserved for mobile and extended client builds.

## Firestore and event lifecycle

| Document | Purpose |
| --- | --- |
| `users/{deviceId}` | Token hash, `pair_id`, `partner_id`, nickname, optional profile/city, and Gemini usage counter |
| `pairs/{pairId}` | Pair membership |
| `pairs/{pairId}/state/{deviceId}` | Latest mood or presence, `space_mode`, and `last_seen` |
| `pairs/{pairId}/events/{eventId}` | Sender, recipient, type, payload, server creation timestamp, `delivered` and `acked` flags |
| `pairs/{pairId}/memory/summary` | Up to eight recent companion context lines |
| `pairs/{pairId}/sos/{eventId}` | Separate location records for the retained phone route |

1. The sending keychain queues an event and reuses its ID if delivery must be retried. The server uses a create-only write on the pair’s event document. For mood and presence, the state update occurs before this duplicate check.
2. For an eligible mood or check-in, the server calls Vertex AI synchronously after persisting the base event. It derives a separate companion ID by appending `-pet`. The hour-based limit is 20 model calls per device. The prompt uses explicit shared fields and pair memory. The server clips responses to 60 ASCII characters and uses a canned fallback on model errors or absent text.
3. Polling marks returned documents `delivered=true`. The item stays eligible for polling until acknowledged. Poll results expose `event_id`, `type`, `from`, `payload` and `created`. Documents with the same creation timestamp can be returned in a different order from the original sends.
4. Acknowledgment deduplicates the submitted IDs and sets `acked=true` only for documents addressed to the caller. The `acked` count includes previously acknowledged events that belong to the caller.

Space Mode suppresses physical notification playback on the keychain that enables it. The keychain continues to display and acknowledge incoming events. The server drops mood and presence updates from a sender in Space Mode and skips companion generation when either partner’s flag is on. Hugs and check-ins remain deliverable. Client access to Firestore is denied by the [rules](demo/firestore.rules). The server uses IAM through its Admin SDK, and the [events index](demo/firestore.indexes.json) covers the inbox query.

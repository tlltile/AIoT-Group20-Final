# Device API

The deployed base URL is [mood-api in us-east1](https://mood-api-249619932245.us-east1.run.app).
Cloud Run checks invocation IAM and grants `roles/run.invoker` to `allUsers`.
Flask checks the device bearer token on each event route.

Run from the repository root with the project virtual environment. Set
`DEVICE_A_TOKEN` and `DEVICE_B_TOKEN` privately before starting the process.
Generate each independently from at least 32 random bytes (for example using
Python's `secrets.token_urlsafe(32)`). The API checks the URL-safe alphabet,
43–128 character length, and uniqueness. Randomness depends on provisioning.
The two-device course demo uses the fixed identities `device_A` and `device_B`.
The application factory also accepts a server-supplied mapping for isolated
tests. HTTP clients cannot select the mapping or their peer. Restart after changing
tokens. Missing or invalid settings disable protected routes for both devices.

```powershell
.\.venv\Scripts\python.exe -B -m flask --app backend.app:create_app run
```

The local development server binds to loopback by default. Use HTTPS when
transmitting real device tokens across a network. Protected calls require
`Authorization: Bearer <device-token>`. POST bodies are JSON objects with
`Content-Type: application/json`, limited to 2048 bytes. Unexpected fields,
including sender and recipient overrides, are rejected. All responses are JSON.

| Method and route | Request | Example success |
|---|---|---|
| GET /health | Public, no database access | 200 `{"status":"ok"}` |
| POST /events | `{"type":"heart","request_id":"press-1"}` or `{"type":"mood","mood":"Good","request_id":"press-2"}` | 201 `{"event_id":"evt1","created":true}`. Replay returns 200 with the same ID and `created:false`. |
| GET /events?limit=20 | Authenticated recipient's pending inbox. Optional integer 1–100, default 20. | 200 `{"events":[{"event_id":"evt1","type":"heart","sender_id":"device_A","recipient_id":"device_B","created_at":"2026-12-02T12:00:00.000000Z","status":"pending"}]}` |
| POST /events/ack | `{"event_id":"evt1"}` | 200 `{"event_id":"evt1","acknowledged":true,"changed":true}`. Repeat returns `changed:false`. |
| GET /pet | Paired device bearer token | 200 with the latest shared pet snapshot, described below. |
| POST /pet/process | Paired device bearer token, empty body | 200 `{"processed":true,"event_id":"evt1","source":"generated"}` or `{"processed":false}` when no job was claimed. |

The pet snapshot is `{"name":"Mochi","revision":1,"state":{"happiness":54,"energy":51,"bond":3},"lines":["Heart received","Closer together"],"source":"rule","event_id":"evt1"}`.
Before processing the first event, revision is 0, stats are 50/50/0, lines
are empty, and source and event ID are null. Afterwards event ID is the
accepted send ID, revision is a positive integer and source is `rule`,
`generated`, or `fallback`. Lines contain one or two printable ASCII strings
of at most 16 characters. Pet reads use `Cache-Control: no-store` and never
invoke inference. While an inference request is in progress, a read can
return its committed rule response before the same revision gains final lines.

After a successful send, a device or demo operator can issue a separate
`POST /pet/process` to consume the oldest queued event for the pair. Repeat
to drain a backlog. Use a request timeout longer than the Gemini transport
timeout plus Firestore overhead. A retry may process the next event. Render
the latest `GET /pet` response using the revision and lines, and keep ordinary
send, inbox and acknowledgment loops independent of this optional call.

Generate one request ID per deliberate send. Reuse it for retries, including
after reconnecting. IDs accept 1–128 ASCII letters, digits, hyphens, or
underscores. Only Mood sends have a mood field. Its values are Good, Okay,
Tired, and Busy. Polling sorts by creation time and then document ID. UTC
timestamps use six fractional digits and a Z suffix.

Errors have the form `{"error":"Not Found"}`. Invalid input returns 400,
failed authentication 401, missing or other-device acknowledgments 404,
payload conflicts or incompatible acknowledgment states 409, oversized JSON
413, and unsupported content types 415. Unexpected failures return a generic
500. The API only exposes the authenticated device's inbox.

## Persistent data

The API calls `send_event(sender_id, recipient_id, request_id, event_type, mood=None)`.
It returns an event ID and a creation flag. One Firestore transaction reads a
receipt before writing. Its key in `send_requests` is the lowercase SHA-256
hex digest of UTF-8 sender ID, a NUL separator, and the request ID. Its fields
are `event_id` and `payload` (type, paired recipient, and mood when applicable).
Retain receipts for the desired replay lifetime. Reads use document keys.

A fresh send creates the receipt and a Phase 1-compatible event together.
For a Mood it also sets `latest_moods/{sender_id}` with `mood`, `event_id`,
and a server-generated `updated_at`. Latest means the most recently committed
new Mood send. Replays compare the normalized payload and perform no writes.
Competing creates share a receipt key. The transaction read and create
precondition protect it, and the SDK handles retryable transaction contention.
Each transaction attempt uses the same candidate event reference.

Internal consumers may call `get_latest_mood(device_id)` for a dictionary or
`None` before the first API Mood. Phase 1 low-level creation functions retain
their original behavior. Old events are readable without migration. The new
collections use direct document access and require no additional composite
index. Polling uses the verified Phase 1 index.

## Verification

From the root run `.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v`.
Phase 2 functional verification is complete. All 27 offline tests passed,
including authentication, fail-closed configuration, and input validation.
Seven live verification groups passed using isolated identities, Flask test
clients, and real Firestore:

1. Two concurrent Heart sends created one event and one receipt.
2. Reusing the request ID with a different payload returned 409.
3. A fresh Python process replayed the Heart and returned its ID without writes.
4. Replaying Good after Tired preserved the Tired event ID and state timestamp.
5. The recipient retrieved its ordered, bounded inbox using the existing index.
6. Cross-device acknowledgment returned 404. Repeated recipient acknowledgment
   preserved timestamps and document versions.
7. API creation timestamps matched the stored values in UTC JSON format.

The run created seven test documents, updated those records four times, and
deleted none. Phase 3 verified HTTPS health, both device credentials, isolated
Heart and Good Mood writes, replay and conflict responses, ordered and bounded
retrieval, cross-device rejection, and repeated acknowledgment. The test inbox
was empty afterward. The final demo revision serves the fixed pairing.
Arbitrary contention, interrupted commits, broader network failures, and physical
ESP32 integration (including duplicate presentation prevention) remain unverified.

# AIoT Final Project — Group 20

**Columbia University | EECS E4764 — Artificial Intelligence of Things | Fall 2026**

## Project Overview

**LDR Mood Tracker — Low-Effort Emotional Connection Keychain**

*Small Device. Small Interactions. Meaningful Connections.*

This project aims to develop two portable ESP32-based keychain devices that help people stay emotionally connected through simple, low-effort interactions.

Designed for long-distance couples, families, and friends, the devices allow users to voluntarily share their moods, send Heart/Poke interactions, and receive simple feedback without relying on traditional messaging apps.

The system combines **Embedded Systems, IoT Networking, Google Cloud, Firestore, and Generative AI**.

## Planned Features

- **Mood Sharing:** Share Good, Okay, Tired, or Busy.
- **Heart / Poke:** Send a simple interaction to the paired device.
- **OLED Display:** Display moods, messages, and interaction feedback.
- **RGB LED:** Provide visual feedback for moods and Heart events.
- **Vibration Motor:** Provide haptic feedback for incoming interactions.
- **Weather Sharing:** Share weather information for a user-selected city.
- **Daily Check-in:** Send a simple "I'm Okay" status.
- **Space Mode:** Temporarily disable sharing through cloud-enforced privacy settings.
- **Shared AI Companion:** Generate short, personalized responses using Gemini based on voluntarily shared information and limited interaction history.

The AI companion is not intended to infer users' emotions automatically or send messages without user confirmation.

## System Architecture

```text
ESP32 Device A                 ESP32 Device B
       |                              |
       +---------- Wi-Fi -------------+
                      |
                HTTPS Backend
                 (Cloud Run)
                      |
             +--------+--------+
             |                 |
          Firestore       Gemini API
             |                 |
       Events / States    AI Companion
       Device Pairing     Pet Responses
       Interaction Data   Personalization
```

The planned design connects both devices to a shared cloud backend. The Phase 1 service stores interaction events in Firestore. Shared companion state and Gemini responses are planned.

## Technology Stack

| Component | Technology |
|---|---|
| Microcontroller | ESP32 |
| Firmware | MicroPython |
| Display | Tested prototype: SSD1306 OLED, 128×32. Final hardware specification: 128×64 OLED, pending device integration. |
| Input | Physical Buttons |
| Feedback | NeoPixel RGB LED, Vibration Motor |
| Connectivity | Wi-Fi / HTTPS |
| Cloud Backend | Python, Google Cloud |
| Database | Google Firestore |
| AI / LLM | Google Gemini API |
| Collaboration | GitHub |

## Development Progress

### Completed / Verified

- [x] ESP32 MicroPython environment and USB serial connection
- [x] OLED initialization and display testing
- [x] Button input testing
- [x] Local Mood Selection (Good / Okay / Tired / Busy)
- [x] Local Heart interaction
- [x] NeoPixel RGB feedback for Mood and Heart
- [x] ESP32 Wi-Fi connectivity
- [x] HTTPS GET request testing
- [x] GCP project and education credits verified
- [x] Firestore database created
- [x] Firestore `events` collection and test document created manually
- [x] Prior live ADC read and Heart write/read verified by the project team
- [x] Firestore Event Service functional verification complete. All 15 offline tests and 12 live integration checks passed.
- [x] Pending-event composite index created and verified with the live query.
- [x] Phase 2 functional verification complete. All 27 offline tests and seven controlled live verification groups passed.
- [x] Device authentication and recipient isolation passed the documented checks. Concurrent Heart sends and a fresh-process replay returned one event ID. Replaying an older Mood preserved the latest Mood and its timestamp. See [API contracts and verification](backend/API.md).

- [x] Prototype ESP32-to-cloud event transmission with a laptop peer

### Pending

- [ ] Two-device communication and acknowledgment
- [ ] Gemini API integration
- [ ] Shared AI Companion and memory logic
- [ ] Weather Sharing and Daily Check-in
- [ ] Cloud-enforced Space Mode
- [ ] Vibration motor driver and testing
- [ ] Battery and power optimization
- [ ] Final hardware integration and enclosure

## Repository Structure

```text
AIoT-Group20-Final/
├── firmware/        # ESP32 MicroPython firmware
├── backend/         # GCP backend and Firestore integration
├── ai/              # Gemini and shared AI companion
├── hardware/        # Wiring diagrams and enclosure design
├── docs/            # API documentation and architecture
└── tests/           # Software and integration tests
```

*The repository structure is planned and will be populated as development progresses.*

## Firestore event service

The Phase 1 functions below use the `events` collection. The client initializes on first use with ADC.

| Function | Result |
|---|---|
| `create_heart_event(sender_id, recipient_id)` | Creates a pending Heart and returns its generated document ID. |
| `create_mood_event(sender_id, recipient_id, mood)` | Same lifecycle, with one of Good, Okay, Tired, Busy (case-sensitive). |
| `get_event(event_id)` | Event dictionary including its document ID, or `None` if missing. |
| `get_pending_events(recipient_id, limit=20)` | Oldest pending events for this recipient, up to an integer limit of 1–100. Equal timestamps sort by ascending document ID. |
| `acknowledge_event(event_id, recipient_id)` | Transactionally returns `True` on first acknowledgment and `False` on repeat, preserving the first timestamp. Raises `KeyError` for missing events, `PermissionError` for a recipient mismatch, and `ValueError` for an unsupported transition. |

ID validation rejects empty strings, whitespace, nonprintable characters, slashes,
reserved Firestore IDs, and IDs exceeding 1,500 UTF-8 bytes. Creation rejects
self-directed events. Invalid arguments raise `ValueError`. The caller currently
supplies the recipient identity. The Flask API derives it from device authentication.

New events contain `event_id`, `type` (heart or mood), `sender_id`, `recipient_id`,
`status` (pending), and `created_at` (server timestamp). Mood events also carry
`mood`. Acknowledgment sets `status` to acknowledged and adds `acknowledged_at`
as a server timestamp. Direct reads use the document key as the returned event ID.

Firestore ordering by `created_at` excludes documents missing that field, including
`test_heart_001`. Direct lookup still returns those documents without synthesizing
a timestamp. No migration is required for direct reads. The verified pending query
uses a collection-scope composite index on `events` with `recipient_id ASC`,
`status ASC`, and `created_at ASC`, with the default final `__name__ ASC` ordering.

### Offline tests

From the repository root in PowerShell, using the existing virtual environment:

```powershell
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

Tests inject a mock client and exercise the transaction callback offline. They
check query construction and model expected results on fixtures. Separate live
checks verified server timestamps, ordered retrieval, recipient isolation, and
repeat acknowledgment. The two-client deduplication test used the existing
Firestore indexes. Broader contention and network-failure scenarios remain untested.

### Future live integration tests

Run only after separate approval with ADC configured for `eecs-e4764-aiot`.
The first command only reads the existing legacy document.

```powershell
.\.venv\Scripts\python.exe -B -m backend.test_firestore
```

The following PowerShell command creates two new test documents and acknowledges
only those documents. It uses a fresh recipient each run and leaves both records
in Firestore. The pending-query index must be ready.

```powershell
@'
from uuid import uuid4
from backend import firestore_service as s

r = "integration-" + uuid4().hex
h = s.create_heart_event("integration-sender", r)
m = s.create_mood_event("integration-sender", r, "Good")
rows = s.get_pending_events(r)
assert {e["event_id"] for e in rows} == {h, m}
assert all(e["created_at"] is not None for e in rows)
for key in (h, m):
    assert s.acknowledge_event(key, r)
    first = s.get_event(key)["acknowledged_at"]
    assert first is not None and not s.acknowledge_event(key, r)
    assert s.get_event(key)["acknowledged_at"] == first
assert s.get_pending_events(r) == []
print("Live lifecycle passed")
'@ | .\.venv\Scripts\python.exe -B -
```

## Team Collaboration

Development is divided into three main workstreams:

1. **Hardware & Firmware:** ESP32 peripherals, MicroPython, device assembly, and hardware testing.
2. **Cloud & Networking:** GCP deployment, REST APIs, Firestore, and device synchronization.
3. **AI & Application Logic:** Gemini integration, shared virtual pet behavior, and personalized responses.

Team members can develop on separate feature branches and merge tested changes through pull requests.

## Security

- Do not commit Wi-Fi passwords, API keys, service account credentials, or device secrets.
- Use local configuration files or environment variables for sensitive settings.
- Devices should communicate through authenticated backend APIs rather than accessing Firestore directly with privileged credentials.
- User-controlled sharing preferences must be enforced by the backend.

## Current Status

**Phase 3 complete.** The Linux backend serves HTTPS in `us-east1`. Isolated
Cloud Run requests verified Heart and Mood delivery through Firestore, request
replay, recipient isolation, and acknowledgment. The Invoker IAM check is enabled
with `roles/run.invoker` for `allUsers`; Flask authenticates event requests.
[Service URL](https://mood-api-249619932245.us-east1.run.app)

Local Mood/Heart interactions, OLED feedback, NeoPixel feedback, Wi-Fi, and HTTPS connectivity have been verified on a development ESP32.

**Phase 4 core physical regression passed** on one ESP32 with the 128×32 OLED
and a laptop as Device B. The board sent Heart and Good Mood events, retained
the peer Mood when local selection changed, and automatically acknowledged an
incoming Heart (longer red indication) and Busy Mood (purple LED and correct OLED
text). At 10-second polling, measured Heart/Mood send-to-ACK times were
7.255/7.460 s, compared with 24.040/25.263 s at 30-second polling.

Three distinct red pulses were not observed. Exact notice duration, button
response during a notice, Wi-Fi interruption recovery, and wrong-hostname TLS
rejection still need physical verification. Peer Mood and retry state are
RAM-based. Two-board integration, the final 128×64 panel, vibration, and battery
operation remain pending. [Event IDs and COM3 procedure](firmware/BOARD_TEST.md)

**Phase 5B** adds a shared pet backed by Firestore, a separate authenticated
processor, and authenticated pet reads. [Pet design and firmware handoff](backend/PET_AI.md)
· [Live evaluation](evaluation/PHASE5B.md)

**Phase 5C core physical checks passed** on one ESP32 with a 128×32 OLED
and a laptop as Device B. The board displayed pet responses, both Heart and
Mood interactions triggered Gemini, and Device B's Busy Mood was automatically
acknowledged in 11.014 seconds. Exact OLED text matching, the 128×64 panel,
and two-board verification remain open. [Physical and cloud results](firmware/BOARD_TEST.md#phase-5c-physical-and-cloud-results)

---

**Group 20 — Columbia University, Fall 2026**

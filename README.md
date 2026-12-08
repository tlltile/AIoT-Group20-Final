# LDR Mood Tracker

**Low-Effort Emotional Connection Keychain**

Columbia University · EECS E4764 — Artificial Intelligence of Things · Group 20 · Fall 2026

## Overview and objectives

LDR Mood Tracker is a wearable system for exchanging brief check-ins across distance. The intended pair of keychains lets users send a Heart or choose and send one of four explicit moods: Good, Okay, Tired, or Busy. An OLED and a NeoPixel provide incoming feedback, and both participants share a virtual pet named Mochi.

The design reduces the interaction required to send a check-in, delivers it to the intended peer, and provides visible feedback and device acknowledgment. Users provide explicit mood inputs via device buttons, and the companion combines deterministic state transitions with an LLM (Gemini) to interpret interaction context and emotional cues and generate short context-aware replies.

## System architecture

![System architecture showing two ESP32 clients, a Cloud Run API, Firestore, and Gemini through Vertex AI](project_website/images/architecture.svg)

Each ESP32 uses Wi-Fi and authenticated HTTPS to access a Flask REST API on Cloud Run. The API derives sender and peer identities from the device bearer credential. Firestore stores events, deduplication receipts, queued companion updates, and shared pet state. A recipient polls for pending messages, presents feedback, and acknowledges the event. Retries reuse the same request identifier, and repeated acknowledgments preserve the first server timestamp. See the [REST API contract](backend/API.md).

The firmware separates event delivery and companion requests from the foreground interface. Button A cycles the selected mood, B sends a Heart, and C sends the selected Mood. The sample configuration polls every 10 seconds. The firmware bounds the configured interval to 10–3,600 seconds and fetches one pending event per inbox poll.

To avoid superficial API wrapping under embedded hardware constraints, the companion uses a deterministic-generative hybrid architecture. Deterministic rules govern core pet state transitions (happiness, energy, and bond) and guarantee reliable message delivery, while Vertex AI Gemini conditions on the updated pet state, explicit mood signals, and a sliding window of up to six preceding interactions to interpret cross-turn emotional context. Outputs are strictly constrained to 1–2 printable ASCII lines of up to 16 characters for the micro-OLED display; any formatting violation, timeout, or upstream fault triggers deterministic rule-based fallback text without blocking event delivery or acknowledgment. See the [companion design and evaluation protocol](backend/PET_AI.md).

## Components and validation status

| Component | Implementation and validation |
| --- | --- |
| Embedded interface | ESP32 and MicroPython v1.26.0, three active-low inputs, SSD1306 OLED, and NeoPixel. Laboratory validation used a 128×32 panel. The firmware also supports a 128×64 layout, pending physical validation with the final panel. |
| Cloud communication | Flask and Gunicorn on Cloud Run, Firestore persistence, a fixed device pairing, and device bearer authentication over TLS. Preliminary checks covered delivery, request replay, and acknowledgment with one ESP32 and a laptop peer. |
| Shared companion | Deterministic state updates and optional Gemini inference through Vertex AI. Preliminary cloud and one-board observations are recorded separately from final system evaluation. |
| Final hardware | Two assembled keychains with external buttons, 128×64 OLEDs, battery power, and vibration are planned. Vibration has no active firmware path. Final assembly, battery and vibration measurements, and full two-device testing remain pending. |

The [prototype validation record](firmware/BOARD_TEST.md) and [AI evaluation report](evaluation/AI_EVALUATION.md) document single-board bring-up, cloud reliability checks, fault-injection tests, and multi-arm ablation benchmarks (rule baseline vs. stateless Gemini vs. history-conditioned Gemini). Full two-device enclosure assembly and end-to-end hardware benchmarks are in final integration.

## Repository structure

| Directory | Contents |
| --- | --- |
| [backend/](backend/) | REST API, Firestore integration, companion logic, model adapter, and [cloud deployment guide](backend/DEPLOYMENT.md) |
| [firmware/](firmware/) | MicroPython application, HTTPS client, configuration template, trust anchor, and [board setup and validation procedures](firmware/BOARD_TEST.md) |
| [tests/](tests/) | Offline backend and firmware tests |
| [evaluation/](evaluation/) | Preliminary evaluation report, raw scenario outputs, blinded worksheet, method key, and archived figures |
| [project_website/](project_website/) | Academic report and design diagrams |

## Installation and offline reproduction

Python 3.12 matches the backend container. From the repository root, create a virtual environment and install the pinned dependencies. The commands below use PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt -r backend/requirements-pet.txt
.\.venv\Scripts\python.exe -B -m unittest discover -s tests -v
.\.venv\Scripts\python.exe -B -m backend.pet_demo
.\.venv\Scripts\python.exe -B -m backend.pet_eval
```

The offline tests and evaluation use local test doubles and require no cloud credentials. The [AI evaluation protocol](backend/PET_AI.md#evaluation-protocol) explains the scenario conditions, output measures, and human-rating rubric.

### Backend setup

Set separate `DEVICE_A_TOKEN` and `DEVICE_B_TOKEN` values privately as described in the [authentication specification](backend/API.md). Start the local Flask process from the repository root.

```powershell
.\.venv\Scripts\python.exe -B -m flask --app backend.app:create_app run
```

The health route requires no database access. The event and pet routes use Firestore through Application Default Credentials (ADC) and the project identifier configured in the Firestore client. The local Flask process does not redirect those routes to a local database. The [deployment guide](backend/DEPLOYMENT.md) documents the Firestore index, runtime permissions, and cloud configuration. The [model configuration](backend/PET_AI.md#model-configuration) describes the Gemini backend, location, and model identifier. With `PET_GEMINI_BACKEND` unset, the application uses deterministic responses.

### Firmware setup

Use the MicroPython and SSD1306 driver configuration documented in the [board setup guide](firmware/BOARD_TEST.md#first-time-upload). Create an ignored `firmware/config.py` from the [configuration template](firmware/config_example.py), enter Wi-Fi settings and the credential for the assigned device privately, and select the OLED height. The guide documents GPIO assignments, serial upload, TLS prerequisites, and physical checks. The firmware client uses the course Cloud Run hostname configured in its source.

## Report, references, and acknowledgments

The [project report](project_website/index.html) includes the technical design and proposed experimental methodology. See the [local preview instructions](project_website/PREVIEW.md) to serve the report without publishing it.

Technical references are collected in the [report bibliography](project_website/index.html#references). The report uses the course-provided template based on [Prologue by HTML5 UP](https://html5up.net/prologue). The companion system relies on Gemini through Vertex AI for contextual mood interpretation and response generation, as detailed in the design documentation.

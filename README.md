# LDR Shared Pet

**Columbia University · EECS E4764 · Artificial Intelligence of Things · Group 20 · Fall 2026**

LDR Shared Pet gives people in long-distance relationships a low-effort way to share a mood, send a hug, or check in. The pair shares a virtual pet named Pip. A button press can send an update, and the recipient can see it on an OLED or receive it in a terminal. After a mood or a check-in, Pip can add a short, context-aware message.

The final demonstration paired a fully assembled, USB-powered Adafruit ESP32 Feather V2 breadboard running MicroPython v1.29.0 (Device A) with a Windows Python simulator (Device B). Device A supports five moods (happy, calm, tired, busy, and sad), hugs, three preset check-ins, a replay button, and Space Mode. The OLED displays the local mood as Pip’s expression and renders incoming messages beneath it. Device A’s onboard NeoPixel provides incoming event cues. The firmware also includes PWM paths for a piezo and a transistor-driven vibration motor.

## Project Website / Web Report

Read the [final project web report](project_website/index.html) for the system design, validation results, prototype media, and demonstration.

To preview locally, run this command from the repository root:

```powershell
python -m http.server 8000 --directory project_website
```

Open [the local preview](http://127.0.0.1:8000/).

## System architecture

```mermaid
flowchart LR
    A["Device A<br/>Feather V2, buttons, OLED, NeoPixel"]
    B["Device B<br/>Windows Python terminal"]
    API["Google Cloud Run<br/>Flask HTTP function (api)"]
    DB[("Cloud Firestore<br/>Pair, state, events, memory")]
    AI["Vertex AI Gemini<br/>Companion text"]
    A <-->|"Wi-Fi + HTTPS /api"| API
    B <-->|"HTTPS /api"| API
    API <-->|"Admin SDK and runtime identity"| DB
    API <-->|"Server-side inference"| AI
```

Both clients use a device ID and bearer token. Firestore stores the token’s SHA-256 hash and the server-side pairing. Device A keeps its outgoing events on flash and retries them with the same event ID. The server creates a Firestore document keyed by that ID. The recipient polls its unacknowledged events, renders them, and acknowledges event IDs in a separate request. The Windows console uses manual `poll` and `ack` commands. See the [REST API and Firestore schema](backend/API.md).

For an eligible mood or check-in, the backend calls Vertex AI Gemini after saving the original event. The prompt uses the current event, explicitly shared profile fields, and up to eight recent companion interactions. A companion reply becomes a separate event with a `-pet` suffix and up to 60 ASCII characters for the OLED. The server uses a canned fallback when model generation raises an error or returns no companion text. Space Mode mutes Device A’s physical cues while preserving incoming OLED rendering and acknowledgments. It also pauses outgoing mood and presence sharing and suppresses new mood/check-in companion replies when either partner is in Space Mode. Hugs and check-ins still travel.

## Device A hardware

| Component | GPIO / setting |
| --- | --- |
| SSD1306 OLED | SDA 22, SCL 20, 3.3 V and GND. 128×64, address `0x3C`, 100 kHz |
| B1 through B4 | 33, 15, 4, 19 respectively. Active-low with internal pull-ups |
| Onboard NeoPixel | Data 0, active-high power enable 2 |
| Piezo | PWM on 27 |
| Motor driver and external red LED | PWM control on 13 |
| INMP441 microphone | Power 21, SCK 26, WS 25, SD 34. Reserved in firmware |

See the [pin allocation and wiring notes](hardware/PIN_ALLOCATION.md) and the [firmware controls](firmware/README.md#controls-and-feedback).

| Incoming event | Onboard NeoPixel |
| --- | --- |
| Happy | Green |
| Calm | Cyan |
| Tired | Yellow |
| Busy | Orange |
| Sad | Blue |
| Hug | Pink, two flashes |
| Gemini companion | Purple |
| Check-in | White |

## Repository layout

| Path | Contents |
| --- | --- |
| [backend/demo/](backend/demo/) | Final Cloud Run handler, dependencies, prompt, Firestore rules and index |
| [backend/tools/](backend/tools/) | Device registration and local emulator diagnostics |
| [firmware/feather_v2/](firmware/feather_v2/) | Final Device A MicroPython app, config template, bundled drivers, and license |
| [firmware/diagnostics/feather_v2_neopixel.py](firmware/diagnostics/feather_v2_neopixel.py) | Standalone onboard RGB diagnostic |
| [simulator/](simulator/) | Final Windows Device B and private-config template |
| [hardware/](hardware/) and [docs/](docs/) | Final wiring, reproduction evidence, and demo scope |
| [Dockerfile](Dockerfile) | Optional container build of the final HTTP function |

## Install and reproduce the demo

Use Python 3.12 on the Windows PC. From the repository root in PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/demo/requirements.txt mpremote
```

1. Follow the [backend deployment guide](backend/DEPLOYMENT.md) to deploy the `api` handler to a separate Cloud Run service, set up a named Firestore database and its index, and register a pair. Keep the two device tokens private.
2. Follow the [firmware upload and run guide](firmware/README.md#upload-and-run). Copy `firmware/feather_v2/device/config.example.py` to `config.py` in the same directory. Fill in Device A’s Wi-Fi credentials, API URL, and pair credentials privately.
3. Set up [Device B](simulator/README.md) from `simulator/config.example.py`. In another PowerShell window run `.\.venv\Scripts\python.exe simulator/windows_peer.py`. Its startup checks expect HTTP 401 for a dummy token followed by a successful authenticated poll.
4. With Space Mode off, tap B1 on Device A. Use `poll` on Device B to see the mood and its companion reply, then `ack` and `poll` to confirm removal from the inbox. Send `mood sad` and `hug` from Device B. Check Device A’s OLED, RGB feedback and `ACK OK` serial output.
5. On Device A, tap B3 to open and advance the menu, then tap B2 on a preset check-in. Poll and acknowledge it on Device B. Hold B1 on Device A to enable Space Mode, then send a hug from Device B. Device A should still show and acknowledge the hug with the physical cues muted. Hold B1 again to leave Space Mode.
6. In Firestore, compare the mood, companion, hug and check-in documents with the terminal event IDs. `delivered` is set during polling. `acked` is set by the recipient’s acknowledgment.

For emulator-based verification with synthetic credentials and a Gemini stub, see [offline regression checks](backend/DEPLOYMENT.md#offline-regression-checks).

## Demo scope and future work

The project team verified Wi-Fi association, authenticated HTTPS and HTTP 401 rejection, physical buttons and OLED rendering, bidirectional mood delivery, hugs, preset check-ins, Space Mode, live Gemini replies, Firestore persistence and acknowledgment, and onboard NeoPixel feedback. An observed Gemini reply was “Pip sends a cozy cuddle!” See the [final validation record](docs/FINAL_VALIDATION.md) for detailed results.

- **Prototype configuration:** The live demo pairs a USB-powered Feather V2 breadboard (Device A) with a Windows Python client (Device B), alongside an enclosure prototype representing the target form factor.
- **Peripherals and firmware scope:** Buttons, 128×64 OLED rendering, and onboard NeoPixel cues are fully integrated. Piezo output was verified in standalone audio tests; full integration of the external vibration motor and indicator LED, battery telemetry, deep sleep, city switching, and voice/BLE SOS routes are scoped for future hardware iterations.
- **Network security:** Device A uses MicroPython TLS without root certificate pinning for rapid prototyping; use disposable credentials on a trusted demo network.

## Team Contributions and Acknowledgments

- **Loon Wei Foo** led hardware design, physical prototype development, peripheral integration, and hardware testing, and contributed the associated hardware control and embedded firmware code.
- **Aparnna Ajay** developed the cloud backend and associated cloud software.
- **Tongxuan Li** integrated Gemini AI and brought the hardware, embedded firmware, cloud backend, and generative AI components together in the final working prototype.

The bundled SSD1306 and MicroPython Requests drivers retain their [upstream notices](firmware/feather_v2/LIBRARY-NOTICES.txt) and [license text](firmware/feather_v2/LICENSE-micropython-lib.txt).

## References

- Board pinout and serial tooling. [Adafruit ESP32 Feather V2 pinout](https://learn.adafruit.com/adafruit-esp32-feather-v2/pinouts) · [MicroPython mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html)
- Cloud source deployment, Firestore, and inference model. [Cloud Run functions](https://docs.cloud.google.com/run/docs/deploy-functions) · [Firestore rules for named databases](https://firebase.google.com/docs/firestore/manage-databases) · [Gemini 3.5 Flash-Lite](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash-lite)
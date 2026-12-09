# LDR Shared Pet

**Columbia University · EECS E4764 · Artificial Intelligence of Things · Group 20 · Fall 2026**

LDR Shared Pet is designed for two people in a long-distance relationship. Device A and Device B are identical Adafruit ESP32 Feather V2 keychains running the same MicroPython v1.29.0 firmware. Each partner can send and receive five moods (happy, calm, tired, busy, and sad), hugs, and three preset check-ins. An eligible mood or check-in from either keychain can trigger a reply from Pip, the pair’s shared virtual pet.

Each keychain has four buttons, a 128×64 SSD1306 OLED, and an onboard NeoPixel. The buttons handle mood sharing, hugs, menus, message replay, and Space Mode. The OLED renders the local mood as Pip’s expression and displays incoming messages and companion replies. The NeoPixel signals incoming event types, and the firmware includes PWM paths for a piezo and a transistor-driven vibration motor.

## Project Website / Web Report

Read the [final project web report](project_website/index.html) for the system design, validation results, prototype media, and demonstration.

Visit the [published web report on GitHub Pages](https://tlltile.github.io/AIoT-Group20-Final/).

To preview locally, run this command from the repository root:

```powershell
python -m http.server 8000 --directory project_website
```

Open [the local preview](http://127.0.0.1:8000/).

## System architecture

```mermaid
flowchart LR
    A["Device A<br/>ESP32 Feather V2 · Buttons, OLED, NeoPixel"]
    B["Device B<br/>ESP32 Feather V2 · Buttons, OLED, NeoPixel"]
    API["Google Cloud Run<br/>Flask HTTP function (api)"]
    DB[("Cloud Firestore<br/>Pair, state, events, memory")]
    AI["Vertex AI Gemini<br/>Companion text"]
    A <-->|"Wi-Fi + HTTPS /api"| API
    B <-->|"Wi-Fi + HTTPS /api"| API
    API <-->|"Admin SDK and runtime identity"| DB
    API <-->|"Server-side inference"| AI
```

Each keychain uses its own registered device ID and bearer token. Its firmware configuration uses the other keychain’s ID as the partner ID. Firestore stores each token’s SHA-256 hash and the registered pairing. Each keychain queues outgoing events in flash and reuses their IDs on retry. The server creates a Firestore document keyed by the event ID. The receiving keychain polls its unacknowledged events, renders them, and acknowledges their IDs in a separate request. See the [REST API and Firestore schema](backend/API.md).

For an eligible mood or check-in, the backend calls Vertex AI Gemini after saving the original event. The prompt uses the current event, explicitly shared profile fields, and up to eight recent companion interactions. A companion reply becomes a separate event with a `-pet` suffix and up to 60 ASCII characters for the OLED. The server uses a canned fallback when model generation raises an error or returns no companion text. Space Mode mutes physical cues on whichever keychain enables it while preserving incoming OLED rendering and acknowledgments. It also pauses outgoing mood and presence sharing and suppresses new mood/check-in companion replies when either partner is in Space Mode. Hugs and check-ins still travel.

## Keychain Hardware

Both Feather V2 keychains use the same peripheral connections.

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
| [firmware/feather_v2/](firmware/feather_v2/) | Shared keychain MicroPython app, config template, bundled drivers, and license |
| [firmware/diagnostics/feather_v2_neopixel.py](firmware/diagnostics/feather_v2_neopixel.py) | Standalone onboard RGB diagnostic |
| [simulator/](simulator/) | Optional PC development and validation utility with a private-config template |
| [hardware/](hardware/) and [docs/](docs/) | Final wiring, reproduction evidence, and demo scope |
| [Dockerfile](Dockerfile) | Optional container build of the final HTTP function |

## Configure the dual-keychain system

Use Python 3.12 on the setup computer. From the repository root in Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/demo/requirements.txt mpremote
```

1. Follow the [backend deployment guide](backend/DEPLOYMENT.md) to deploy the API, configure Firestore, and register the pair. Use separate IDs and tokens for the two keychains and keep both tokens private.
2. Follow the [shared firmware upload and run guide](firmware/README.md#upload-and-run) for each Feather. Set its own `DEVICE_ID` and `DEVICE_TOKEN`, the other Feather’s ID as `PARTNER_ID`, and the shared `API_URL`. Set Wi-Fi credentials for each unit’s network.
3. With Space Mode off, tap B1 on each keychain to send a mood and observe the peer’s OLED and NeoPixel. Use B2 to send a hug. Use B3 to navigate the menu and B2 to send a preset check-in. With live Gemini enabled, look for a separate Pip reply to an eligible mood or check-in.
4. Enable Space Mode on one keychain and send it a hug from its partner. The receiving unit should display and acknowledge the hug with physical cues muted. In Firestore, `delivered` is set on polling and `acked` is set on acknowledgment.

## Optional PC-assisted testing

The [optional PC test client](simulator/README.md) can act as the test peer for a single Feather. Set up its private configuration and run `.\.venv\Scripts\python.exe simulator/windows_peer.py`. Its startup checks expect HTTP 401 for a dummy token followed by a successful authenticated poll.

With Space Mode off, send a mood or check-in from the Feather. Use `poll` to inspect the original event and any companion reply, then use `ack` to acknowledge the returned IDs. Send `mood sad` or `hug` from the test client and check the Feather’s OLED, NeoPixel, and `ACK OK` serial output. Use those event IDs to inspect the corresponding Firestore documents.

For emulator-based verification with synthetic credentials and a Gemini stub, see [offline regression checks](backend/DEPLOYMENT.md#offline-regression-checks).

## Validation and future work

The integrated demonstration paired one USB-powered Feather V2 breadboard with the Windows test client as its peer. An enclosure prototype represented the target form factor. The project team verified Wi-Fi association, authenticated HTTPS and HTTP 401 rejection, physical buttons and OLED rendering, bidirectional mood delivery, hugs, preset check-ins, Space Mode, live Gemini replies, Firestore persistence and acknowledgment, and onboard NeoPixel feedback. An observed Gemini reply was “Pip sends a cozy cuddle!” See the [final validation record](docs/FINAL_VALIDATION.md) for detailed results.

- **Peripherals and firmware scope:** Buttons, 128×64 OLED rendering, and onboard NeoPixel cues are fully integrated. Piezo output was verified in standalone audio tests; full integration of the external vibration motor and indicator LED, battery telemetry, deep sleep, city switching, and voice/BLE SOS routes are scoped for future hardware iterations.
- **Network security.** The prototype firmware uses MicroPython TLS without root certificate pinning. Use disposable credentials on a trusted test network.

## Team Contributions and Acknowledgments

- **Loon Wei Foo** led hardware design, physical prototype development, peripheral integration, and hardware testing, and contributed the associated hardware control and embedded firmware code.
- **Aparnna Ajay** developed the cloud backend and associated cloud software.
- **Tongxuan Li** integrated Gemini AI and brought the hardware, embedded firmware, cloud backend, and generative AI components together in the final working prototype.

The bundled SSD1306 and MicroPython Requests drivers retain their [upstream notices](firmware/feather_v2/LIBRARY-NOTICES.txt) and [license text](firmware/feather_v2/LICENSE-micropython-lib.txt).

## References

- Board pinout and serial tooling. [Adafruit ESP32 Feather V2 pinout](https://learn.adafruit.com/adafruit-esp32-feather-v2/pinouts) · [MicroPython mpremote](https://docs.micropython.org/en/latest/reference/mpremote.html)
- Cloud source deployment, Firestore, and inference model. [Cloud Run functions](https://docs.cloud.google.com/run/docs/deploy-functions) · [Firestore rules for named databases](https://firebase.google.com/docs/firestore/manage-databases) · [Gemini 3.5 Flash-Lite](https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash-lite)

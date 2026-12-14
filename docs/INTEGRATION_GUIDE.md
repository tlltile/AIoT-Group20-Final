# Earlier Feather V2 integration guide

This document records the earlier hardware and cloud integration build, not the final assembled ESP32-S3 keychains. Run commands from the repository root. For the final product see the [project README](../README.md).

## Earlier Feather V2 integration hardware

The following wiring and notification colors document the earlier integration build retained in this repository.

| Component | GPIO / setting |
| --- | --- |
| SSD1306 OLED | SDA 22, SCL 20, 3.3 V and GND. 128×64, address `0x3C`, 100 kHz |
| B1 through B4 | 33, 15, 4, 19 respectively. Active-low with internal pull-ups |
| Onboard NeoPixel | Data 0, active-high power enable 2 |
| Piezo | PWM on 27 |
| Motor driver and external red LED | PWM control on 13 |
| INMP441 microphone | Power 21, SCK 26, WS 25, SD 34. Reserved in firmware |

See the [pin allocation and wiring notes](../hardware/PIN_ALLOCATION.md) and the [firmware controls](../firmware/README.md#controls-and-feedback).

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
| [backend/demo/](../backend/demo/) | Final Cloud Run handler, dependencies, prompt, Firestore rules and index |
| [backend/tools/](../backend/tools/) | Device registration and local emulator diagnostics |
| [firmware/feather_v2/](../firmware/feather_v2/) | Shared keychain MicroPython app, config template, bundled drivers, and license |
| [firmware/diagnostics/feather_v2_neopixel.py](../firmware/diagnostics/feather_v2_neopixel.py) | Standalone onboard RGB diagnostic |
| [simulator/](../simulator/) | Optional PC development and validation utility with a private-config template |
| [hardware/](../hardware/) and [docs/](../docs/) | Final wiring, reproduction evidence, and demo scope |
| [Dockerfile](../Dockerfile) | Optional container build of the final HTTP function |

## Reproduce the earlier Feather V2 integration build

Use Python 3.12 on the setup computer. From the repository root in Windows PowerShell:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/demo/requirements.txt mpremote
```

1. Follow the [backend deployment guide](../backend/DEPLOYMENT.md) to deploy the API, configure Firestore, and register the pair. Use separate IDs and tokens for the two keychains and keep both tokens private.
2. Follow the [shared firmware upload and run guide](../firmware/README.md#upload-and-run) for each Feather. Set its own `DEVICE_ID` and `DEVICE_TOKEN`, the other Feather’s ID as `PARTNER_ID`, and the shared `API_URL`. Set Wi-Fi credentials for each unit’s network.
3. With Space Mode off, tap B1 on each keychain to send a mood and observe the peer’s OLED and NeoPixel. Use B2 to send a hug. Use B3 to navigate the menu and B2 to send a preset check-in. With live Gemini enabled, look for a separate Pip reply to an eligible mood or check-in.
4. Enable Space Mode on one keychain and send it a hug from its partner. The receiving unit should display and acknowledge the hug with physical cues muted. In Firestore, `delivered` is set on polling and `acked` is set on acknowledgment.

## Optional PC-assisted testing

The [optional PC test client](../simulator/README.md) can act as the test peer for a single Feather. Set up its private configuration and run `.\.venv\Scripts\python.exe simulator/windows_peer.py`. Its startup checks expect HTTP 401 for a dummy token followed by a successful authenticated poll.

With Space Mode off, send a mood or check-in from the Feather. Use `poll` to inspect the original event and any companion reply, then use `ack` to acknowledge the returned IDs. Send `mood sad` or `hug` from the test client and check the Feather’s OLED, NeoPixel, and `ACK OK` serial output. Use those event IDs to inspect the corresponding Firestore documents.

For emulator-based verification with synthetic credentials and a Gemini stub, see [offline regression checks](../backend/DEPLOYMENT.md#offline-regression-checks).

## Validation and future work

The final team report presents the completed red and blue keychains and their functional demonstrations, including the SOS alert and voice-note interface. The earlier instrumented integration measurements below are a separate test phase. The final report’s 749 ms and 843 ms values are observed Firestore mood-to-companion creation intervals, not device-to-device latency. The preliminary Gemini-with-history evaluation recorded median 737 ms and p95 887 ms on normal scenarios (22 normal and 2 fault scenarios in the study). See the [archived evaluation](https://github.com/tlltile/AIoT-Group20-Final/blob/13652943469999fac2a3a202e59d544b4ce6558c/evaluation/AI_EVALUATION.md).


The integrated demonstration paired one USB-powered Feather V2 breadboard with the Windows test client as its peer. An enclosure prototype represented the target form factor. The project team verified Wi-Fi association, authenticated HTTPS and HTTP 401 rejection, physical buttons and OLED rendering, bidirectional mood delivery, hugs, preset check-ins, Space Mode, live Gemini replies, Firestore persistence and acknowledgment, and onboard NeoPixel feedback. An observed Gemini reply was “Pip sends a cozy cuddle!” See the [final validation record](../docs/FINAL_VALIDATION.md) for detailed results.

- **Earlier integration firmware scope:** Buttons, 128×64 OLED rendering, and onboard NeoPixel cues are fully integrated. Piezo output was verified in standalone audio tests; full integration of the external vibration motor and indicator LED, battery telemetry, deep sleep, city switching, and voice/BLE SOS routes are scoped for future hardware iterations.
- **Earlier integration network security:** The bundled MicroPython Requests implementation disables server-certificate verification. Use disposable credentials on a trusted test network.


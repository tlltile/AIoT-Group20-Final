# LDR Shared Pet

**Columbia University · EECS E4764 · Artificial Intelligence of Things · Group 20 · Fall 2026**

LDR Shared Pet helps long-distance partners exchange moods, hugs and check-ins through a shared virtual pet named Pip. The completed red and blue ESP32-S3 keychains use the same hardware and firmware, with separate device identities.

## Final project report

[**View the final interactive web report**](https://claude.ai/artifact/4ecriXcsc7cMzkML3Sp7y2) · [System demonstration video](https://www.youtube.com/watch?v=EfvwdhUy4Dw)

The report presents the assembled prototypes, interactive visualization, hardware design, cloud architecture and experimental results. The website deliverable is maintained separately by Aparnna Ajay; this branch contains the engineering design and code materials.

## Features

- Five moods (happy, calm, tired, busy, sad), online presence status, and preset check-ins.
- Haptic hugs, OLED pet expressions, NeoPixel feedback and Space Mode.
- Voice notes, SOS alerts, weather, battery monitoring and sleep-aware communication.
- Gemini-powered companion replies using shared context and memory.

## System architecture

```mermaid
flowchart LR
    A["Keychain A<br/>ESP32-S3 · OLED · Buttons · Feedback"]
    B["Keychain B<br/>ESP32-S3 · OLED · Buttons · Feedback"]
    API["Authenticated HTTPS API<br/>Google Cloud Run"]
    DB[("Cloud Firestore<br/>Events · State · Memory")]
    AI["Gemini<br/>Companion replies"]
    A <-->|Wi-Fi| API
    B <-->|Wi-Fi| API
    API <--> DB
    API <--> AI
```

Each keychain sends authenticated events to the cloud, where Firestore persists messages for the recipient to poll and acknowledge. The original event is saved before AI inference. The integrated Gemini pipeline uses shared profile fields and recent interactions, constrains companion replies to 60 ASCII characters for the OLED, and provides a fallback on generation failure.

## Final hardware

| Component | ESP32-S3 configuration |
| --- | --- |
| SSD1306 OLED, 128×64 | SDA 3, SCL 4, I2C power 7 |
| Buttons B1–B4 | GPIO 5, 6, 9, 10 |
| NeoPixel | Data 33, power 21 |
| Vibration motor and piezo | GPIO 11 and 12 |
| INMP441 microphone | Power 15, SCK 18, WS 17, SD 16 |
| Power and enclosure | 500 mAh LiPo, fuel gauge, rocker switch, 3D-printed case |

B1 cycles mood, B2 sends a hug, B3 opens the menu, holding B4 records a voice note, and holding B1 + B4 triggers SOS. The SOS firmware supports a separate BLE phone-location relay.

## Code and reproducibility

The final assembled S3 firmware and hardware design documentation are maintained in the [team hardware/firmware repository](https://github.com/LoonWeiFoo/LDRSharedPet/tree/08347bd99f237dd28b342c1b01e86a3ff75ba477) (pinned revision). Use the following instructions for the final keychains:

- [S3 firmware installation and configuration](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/firmware/README.md)
- [Wiring](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/hardware/README.md), [pin map](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/hardware/pinmap.csv), [BOM](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/hardware/bom.csv), [enclosure guide](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/hardware/enclosure/README.md)
- [Final-build cloud setup](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/software/README.md) and [test procedure](https://github.com/LoonWeiFoo/LDRSharedPet/blob/08347bd99f237dd28b342c1b01e86a3ff75ba477/TESTING.md)

This repository contains the integrated cloud/Gemini implementation and supporting engineering materials.

| Path | Contents |
| --- | --- |
| [backend/](backend/) | Integrated Cloud Run API, Firestore and Gemini implementation; [deployment guide](backend/DEPLOYMENT.md), [API reference](backend/API.md) |
| [firmware/](firmware/), [hardware/](hardware/), [simulator/](simulator/) | Earlier Feather V2 integration and test tools; [reproduction guide](docs/INTEGRATION_GUIDE.md) |
| [docs/](docs/) | Experimental evidence and engineering documentation |
| [hardware/designs/](hardware/designs/) | Enclosure design illustrations |
| [docs/evidence/](docs/evidence/) | Integration diagrams and experimental evidence |

Use the S3-specific instructions for the assembled devices; the retained Feather V2 wiring and firmware are not interchangeable. Keep all real credentials and private configuration files out of version control and submission ZIPs.

## Results

End-to-end demonstrations of the assembled ESP32-S3 keychains—including voice notes and SOS alerts—are shown in the final team web report and demo video. The instrumented validation metrics below cover the earlier Feather V2 and cloud integration build.

### System validation

The instrumented integration tests verified:

- Bidirectional mood delivery, hugs, preset check-ins, and Space Mode.
- OLED rendering and event-specific NeoPixel feedback.
- Live Gemini companion replies limited to 60 ASCII characters.
- Invalid device credentials rejected with HTTP 401.
- 20 offline checks passed: 7 emulator regression tests and 13 smoke tests.

### Performance evaluation

| Metric | Result |
| --- | --- |
| Firestore mood-to-companion creation interval, observation 1 | 749 ms |
| Firestore mood-to-companion creation interval, observation 2 | 843 ms |
| Gemini with conversation history — median processing time | 737 ms |
| Gemini with conversation history — p95 processing time | 887 ms |
| Preliminary AI evaluation scenarios | 24 |

The Firestore measurements represent event creation intervals, not complete device-to-device latency. The preliminary AI evaluation included 22 normal scenarios and 2 fault scenarios; the latency statistics describe the normal scenarios.

See the [validation record](docs/FINAL_VALIDATION.md), [experimental evidence](docs/evidence/), and [archived AI evaluation](https://github.com/tlltile/AIoT-Group20-Final/blob/13652943469999fac2a3a202e59d544b4ce6558c/evaluation/AI_EVALUATION.md) for detailed methods and results. Additional prototype demonstrations are available in the final team web report.

Long-term battery life and extended field reliability have not yet been evaluated.

## Team Contributions and Acknowledgments

- **Loon Wei Foo** — Hardware design, fabrication, peripheral integration, embedded firmware and hardware testing.
- **Aparnna Ajay** — Cloud backend, hardware prototyping, embedded firmware and final interactive web report.
- **Tongxuan Li** — Gemini AI integration, AI evaluation and system integration.

Thanks to the EECS E4764 teaching staff and the MicroPython community. Claude assisted with the interactive report visualization. Bundled libraries retain their [notices](firmware/feather_v2/LIBRARY-NOTICES.txt) and [license](firmware/feather_v2/LICENSE-micropython-lib.txt).

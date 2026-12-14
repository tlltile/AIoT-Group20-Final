# Earlier instrumented integration validation

Group 20 demonstrated a fully assembled, USB-powered Adafruit ESP32 Feather V2 breadboard with MicroPython v1.29.0 as Device A and a Windows Python simulator as Device B. The results below come from the project team’s final hardware demonstration, terminal observations, and Firestore records.

| Area | Verified result |
| --- | --- |
| Connectivity and authentication | Physical ESP32 associated with Wi-Fi and reached the Cloud Run API over HTTPS. An invalid device bearer token returned HTTP 401. Valid device credentials allowed authenticated requests. |
| Embedded interface | Physical buttons drove mood selection and menu actions. The 128×64 OLED rendered Pip, mood changes and incoming messages. |
| Pair interactions | Moods traveled in both directions between the Feather and Windows. Hugs, preset check-in submission, and Space Mode switching were exercised. |
| Physical feedback | The onboard NeoPixel provided incoming event indicators with Space Mode off. Space Mode suppressed physical notification feedback and preserved OLED rendering and event acknowledgment. |
| Backend lifecycle | Firestore persisted events. The paired recipient polled them and acknowledged delivery. |
| AI companion | Live Vertex AI Gemini generated short replies. One observed reply was “Pip sends a cozy cuddle!” |

In a representative test run, the companion event was persisted in Firestore **843 ms** after the triggering mood event (inter-event creation interval, excluding client network transit).

## Earlier integration scope

- **Prototype configuration:** The integrated demonstration paired one USB-powered ESP32 breadboard with a Windows simulator, accompanied by an enclosure prototype representing the target form factor.
- **Peripherals and firmware scope:** Piezo output was verified in standalone audio tests; full integration of the external vibration motor and red LED, microphone voice capture, BLE SOS relay, battery readout, city switching, and deep sleep are scoped for future hardware iterations.
- **Network security:** Device A uses the demo MicroPython Requests library with server-certificate verification disabled; server-side authentication is enforced via per-device bearer token hashes.

The [offline regression procedure](../backend/DEPLOYMENT.md#offline-regression-checks) covers seven regression tests and 13 smoke checks with test doubles and local emulators.

## Final assembled pair

The [final team web report](https://claude.ai/artifact/4ecriXcsc7cMzkML3Sp7y2) documents the subsequent red and blue assembled ESP32-S3 keychains, including the SOS demonstration and voice-note interface. The [final S3 firmware and hardware source](https://github.com/LoonWeiFoo/LDRSharedPet/tree/08347bd99f237dd28b342c1b01e86a3ff75ba477) provides the corresponding configuration and reproduction guides. The earlier Feather V2 measurements above are retained unchanged as historical experimental evidence; they do not measure the final S3 pair's end-to-end latency.

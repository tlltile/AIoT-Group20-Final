# Final demonstration validation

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

## Demo scope and future work

- **Prototype configuration:** The integrated demonstration paired one USB-powered ESP32 breadboard with a Windows simulator, accompanied by an enclosure prototype representing the target form factor.
- **Peripherals and firmware scope:** Piezo output was verified in standalone audio tests; full integration of the external vibration motor and red LED, microphone voice capture, BLE SOS relay, battery readout, city switching, and deep sleep are scoped for future hardware iterations.
- **Network security:** Device A uses the demo MicroPython Requests library without root certificate pinning; server-side authentication is enforced via per-device bearer token hashes.

The [offline regression procedure](../backend/DEPLOYMENT.md#offline-regression-checks) covers seven regression tests and 13 smoke checks with test doubles and local emulators.
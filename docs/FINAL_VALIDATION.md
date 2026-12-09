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

For one sad mood event, the companion event’s Firestore creation timestamp followed the mood event’s timestamp by **843 ms**. This is a single observed cloud event creation interval. It measures the separation between two stored events. Inference latency and the full end-to-end path were not measured by this observation.

## Remaining limits

- The integrated demonstration used one physical ESP32 and one PC simulator. The breadboard worked, and the enclosure represented the intended product form factor.
- The team replaced the piezo and obtained a physical sound recording. Comprehensive integrated audio validation remained incomplete. External vibration motor and red LED operation were inconclusive.
- Microphone capture, voice recording, BLE SOS relay, battery readout, city switching, and deep sleep were disabled in the final device firmware.
- Battery life and long-term field reliability were not measured.
- Device A used the demo MicroPython Requests library with server-certificate verification disabled. The verified authentication was the server’s validation of device credentials.

The [offline regression procedure](../backend/DEPLOYMENT.md#offline-regression-checks) covers seven regression tests and 13 smoke checks with test doubles and local emulators.

# LDR Mood Tracker — preliminary three-minute storyboard

Columbia University · EECS E4764 · Group 20 · Fall 2026

Update the demonstration, results, and closing narration after final hardware integration. Use the clearly labeled lab setup if final-device footage is still pending.

**YouTube deadline** December 8, 2026 at 11:59 p.m. Eastern.

**Project report and reproducible materials deadline** December 16, 2026 at 11:59 p.m. Eastern.

| Time | Visuals and editing | Narration |
| --- | --- | --- |
| 0:00–0:20 | Open with a close-up of the device in hand, then show the project title and Group 20. If the enclosure is still pending, identify the board as the lab prototype. | “When someone lives far away, even an ordinary check-in can get lost between classes, work, and time zones. We built LDR Mood Tracker to let two people send a little signal without opening a messaging app or starting a full conversation.” |
| 0:20–0:45 | Show the two-device concept using the architecture SVG cropped to its top row. Cut to a real close-up of buttons and OLED. Pause for a button press. | “The idea is a pair of ESP32 keychains. One button cycles through Good, Okay, Tired, and Busy. Another sends a Heart, and the third shares the selected Mood. The receiver sees the alert on its OLED and gets a color cue from the NeoPixel. Mood sharing is voluntary and explicit.” |
| 0:45–1:12 | Show the full architecture, then highlight the delivery lifecycle. Reveal pending and ACK stages in order. | “Both devices connect over Wi-Fi to a Cloud Run API using authenticated HTTPS. Firestore stores each event until its recipient polls, displays the notice, and acknowledges it. A retry reuses the original request ID, so it can recover the same event instead of creating duplicates. A separate path processes pet work, so the message can arrive while Gemini is still running.” |
| 1:12–1:42 | **Demo footage pending.** After integration, record a Heart in one direction and a Mood in the other. Capture the sender button, recipient OLED and feedback, and the recorded ACK. For lab footage, label the ESP32 and laptop peer. | **Narration pending footage.** Identify the sending and receiving devices and describe the event and feedback visible on screen. |
| 1:42–2:15 | Show the pet-processing figure, then a pet OLED close-up and a sanitized capture of the corresponding revision and response source. Hold the two lines long enough to read them. | “The same events also affect Mochi, our shared virtual pet. Rules update its happiness, energy, and bond. Gemini gets the current event, the last explicit Mood from each participant, the new pet state, and up to six prior interactions. Its reply must fit in one or two lines of sixteen characters. If the reply fails validation or inference is unavailable, the device still has deterministic text to show.” |
| 2:15–2:46 | **Results segment pending.** Use the final two-device and AI findings once reviewed. Include sample sizes and distinguish generated text from fallback. A methodology segment can explain the evaluation if final measurements are pending. | “We’ll check delivery and acknowledgment in both directions, measure send-to-acknowledgment time, and compare rule-based and Gemini replies for display compatibility and relevance.” Replace this with verified findings when available. |
| 2:46–3:00 | Close with the project title and approved device footage. Update the closing line after results review. | “LDR Mood Tracker is designed to let two people exchange a small sign of attention and care for a shared companion with a button press.” |

## Footage and information needed from teammates

- **For December 8** — Clean close-ups of button presses, OLED, and NeoPixel in both directions. Capture a full incoming alert and ACK in one take if possible. Record a pet reply on the OLED and a sanitized API view with matching text, revision, and response source. Use existing prototype footage where available and label the laptop peer accurately.
- **For the hardware report** — Approved prototype and final assembly photos, enclosure details, bill of materials, wiring and verified pinout, display specification, external button details, vibration driver, and battery and charging configuration.
- **For results** — Two-board trial logs with sample count, polling setting, and timestamps, plus battery, vibration, and recovery test notes. Collect blinded human ratings using the existing worksheet and rubric.
- **For publication** — Confirm names, approved photos, contact details, contribution statements, and the final YouTube URL.

Use only verified footage and redact Wi-Fi settings, tokens, headers, and private console output. The report’s three standalone design diagrams can be used in the edit. Preliminary experimental charts are stored separately in evaluation/figures/ for later review.

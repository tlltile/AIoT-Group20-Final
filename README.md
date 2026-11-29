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
              (GCP VM / Cloud Run)
                      |
             +--------+--------+
             |                 |
          Firestore       Gemini API
             |                 |
       Events / States    AI Companion
       Device Pairing     Pet Responses
       Interaction Data   Personalization
```

Both devices communicate with a shared cloud backend. Firestore stores interaction events and shared states, while Gemini provides context-aware AI responses.

## Technology Stack

| Component | Technology |
|---|---|
| Microcontroller | ESP32 |
| Firmware | MicroPython |
| Display | SSD1306 OLED (128×32) |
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

### Pending

- [ ] Python Cloud Backend API
- [ ] Firestore SDK integration
- [ ] ESP32-to-Cloud event transmission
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

**Active development — Hardware prototype and initial cloud database setup.**

Local Mood/Heart interactions, OLED feedback, NeoPixel feedback, Wi-Fi, and HTTPS connectivity have been verified on a development ESP32.

Cloud API integration, Gemini functionality, and communication between two physical devices have not yet been completed.

---

**Group 20 — Columbia University, Fall 2026**

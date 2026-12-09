# Feather V2 keychain pin allocation

Use this GPIO map for both keychains. The [shared firmware configuration template](../firmware/feather_v2/device/config.example.py) lists the same assignments. Use a common ground for each Feather and its peripherals, and check board labels against the [Adafruit pinout](https://learn.adafruit.com/adafruit-esp32-feather-v2/pinouts). The breadboard used for final validation was USB-powered.

| Connection | GPIO or rail | Wiring and scope |
| --- | --- | --- |
| SSD1306 SDA | 22 | I²C data, verified on the final build |
| SSD1306 SCL | 20 | I²C clock, verified on the final build |
| SSD1306 VCC, GND | 3.3 V, GND | Verified for the 128×64 panel at `0x3C` and 100,000 Hz |
| B1 Mood | 33 | Switch to ground, internal pull-up |
| B2 Hug / select | 15 | Switch to ground, internal pull-up |
| B3 Menu | 4 | Switch to ground, internal pull-up |
| B4 Replay | 19 | Switch to ground, internal pull-up |
| Onboard NeoPixel data | 0 | One integrated RGB pixel |
| Onboard NeoPixel power | 2 | Active high. Also enables the STEMMA QT supply |
| Piezo | 27 | PWM signal with common ground |
| Motor and external red LED driver | 13 | PWM control through the external driver, with a common ground |
| INMP441 | 21 power, 26 SCK, 25 WS, 34 SD | Reserved pin map for future audio capture |

The motor schematic uses a low-side transistor, a base resistor and a flyback diode across the motor, with the diode cathode on the positive supply and the anode on the transistor side. The external LED needs a current-limiting resistor. GPIO13 is the control signal for the driver. See [final validation](../docs/FINAL_VALIDATION.md) for test results.
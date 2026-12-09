# Copy to config.py in this directory and fill in private values.
DEVICE_ID = "ldr-demo-device-a"
PARTNER_ID = "ldr-demo-device-b"
DEVICE_TOKEN = "<replace-with-device-a-token>"
PARTNER_NAME = "Partner"
PET_NAME = "Pip"

WIFI = [("<replace-with-2.4GHz-ssid>", "<replace-with-wifi-password>")]
API_URL = "https://ldrsharedpet-demo-REPLACE.run.app/api"

OLED_ADDR = 0x3C
OLED_FREQ = 100_000
LONG_PRESS_MS = 800
PINS = {
    "SDA": 22, "SCL": 20,
    "B1": 33, "B2": 15, "B3": 4, "B4": 19,
    "MOTOR": 13, "PIEZO": 27,
    "NEOPIXEL": 0, "NEOPIXEL_POWER": 2,
    # The demo does not power or record from the microphone.
    "MIC_PWR": 21, "MIC_SCK": 26, "MIC_WS": 25, "MIC_SD": 34,
}

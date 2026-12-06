
from machine import Pin, I2C
import ssd1306
import time
import neopixel

# =========================
# Hardware
# =========================

pixel_power = Pin(2, Pin.OUT)
pixel_power.value(1)

np = neopixel.NeoPixel(Pin(0), 1)
np[0] = (0, 0, 0)
np.write()

i2c = I2C(0, sda=Pin(22), scl=Pin(20), freq=100000)
oled = ssd1306.SSD1306_I2C(128, 32, i2c)

button_a = Pin(26, Pin.IN, Pin.PULL_UP)
button_b = Pin(27, Pin.IN, Pin.PULL_UP)
button_c = Pin(32, Pin.IN, Pin.PULL_UP)

# =========================
# Application State
# =========================

moods = ["Good", "Okay", "Tired", "Busy"]

mood_index = 0
current_mood = "Okay"

# =========================
# OLED Functions
# =========================

def show_screen(line1="", line2="", line3=""):
    oled.fill(0)
    oled.text(str(line1)[:16], 0, 0)
    oled.text(str(line2)[:16], 0, 12)
    oled.text(str(line3)[:16], 0, 24)
    oled.show()

MOOD_COLORS = {
    "Good": (0, 25, 0),
    "Okay": (0, 0, 25),
    "Tired": (25, 18, 0),
    "Busy": (18, 0, 25)
}

def flash_led(color, duration_ms=500):
    np[0] = color
    np.write()
    time.sleep_ms(duration_ms)
    np[0] = (0, 0, 0)
    np.write()

def heart_led():
    for _ in range(2):
        flash_led((30, 0, 0), 200)
        time.sleep_ms(150)

def show_mood_selection():
    show_screen(
        "Select Mood:",
        "> " + moods[mood_index],
        "A:Next C:Save"
    )

def send_heart():
    show_screen(
        "Sending Heart",
        "    <3",
        "Heart sent!"
    )
    print("HEART_EVENT_LOCAL")
    heart_led()
    time.sleep_ms(800)
    show_mood_selection()

def confirm_mood():
    global current_mood
    current_mood = moods[mood_index]

    show_screen(
        "Mood Updated!",
        current_mood,
        "Saved locally"
    )

    flash_led(MOOD_COLORS[current_mood])

    print("MOOD_EVENT_LOCAL:", current_mood)

    time.sleep_ms(800)
    show_mood_selection()


# =========================
# Button Handling
# =========================

def wait_release(button):
    while button.value() == 0:
        time.sleep_ms(10)


show_mood_selection()

print("AIoT Mood & Heart Test Ready")

while True:

    if button_a.value() == 0:
        time.sleep_ms(30)
        if button_a.value() == 0:
            mood_index = (mood_index + 1) % len(moods)
            show_mood_selection()
            wait_release(button_a)

    elif button_b.value() == 0:
        time.sleep_ms(30)
        if button_b.value() == 0:
            wait_release(button_b)
            send_heart()

    elif button_c.value() == 0:
        time.sleep_ms(30)
        if button_c.value() == 0:
            wait_release(button_c)
            confirm_mood()

    time.sleep_ms(20)
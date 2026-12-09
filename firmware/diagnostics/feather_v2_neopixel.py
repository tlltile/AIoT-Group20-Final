"""Run in RAM with mpremote to test the Feather V2 onboard NeoPixel alone."""
import os
import time
from machine import Pin

import neopixel


def run():
    print("Board:", os.uname().machine)
    print("NeoPixel module:", getattr(neopixel, "__file__", "built-in/frozen"))
    power = Pin(2, Pin.OUT, value=0)
    pixel = None
    try:
        data = Pin(0, Pin.OUT, value=0)
        power.value(1)
        time.sleep_ms(50)
        print("GPIO2 driven high, NeoPixel data on GPIO0")
        pixel = neopixel.NeoPixel(data, 1)
        for name, color in (("red", (64, 0, 0)), ("green", (0, 64, 0)),
                            ("blue", (0, 0, 64)), ("white", (48, 48, 48))):
            pixel[0] = color
            pixel.write()
            print("Write OK:", name, color, "(look at the onboard RGB LED)")
            time.sleep_ms(1000)
    finally:
        try:
            if pixel is not None:
                pixel[0] = (0, 0, 0)
                pixel.write()
        finally:
            power.value(0)
            print("GPIO2 driven low")


run()

# Active-low, debounced button polling adapted from the tested Feather V2 hw.py.
import time
from machine import Pin


class Buttons:
    def __init__(self, pin_map, long_ms):
        self.pins = {name: Pin(gpio, Pin.IN, Pin.PULL_UP) for name, gpio in pin_map.items()}
        self.state = {name: 1 for name in self.pins}
        self.pressed_at = {name: 0 for name in self.pins}
        self.long_fired = {name: False for name in self.pins}
        self.long_ms = long_ms

    def poll(self):
        events = []
        now = time.ticks_ms()
        for name, pin in self.pins.items():
            value = pin.value()
            if value != self.state[name]:
                time.sleep_ms(20)
                if pin.value() != value:
                    continue
                self.state[name] = value
                if value == 0:
                    self.pressed_at[name] = now
                    self.long_fired[name] = False
                elif not self.long_fired[name]:
                    events.append((name, "tap"))
            elif (value == 0 and not self.long_fired[name] and
                  time.ticks_diff(now, self.pressed_at[name]) >= self.long_ms):
                self.long_fired[name] = True
                events.append((name, "long"))
        return events

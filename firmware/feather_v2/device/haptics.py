# Tested Feather V2 PWM settings and independently powered onboard RGB feedback.
import asyncio
import time
from machine import Pin, PWM

BLIP = ((1800, 40),)
CHIME = ((1047, 90), (1319, 90), (1568, 160))
HEARTBEAT = ((90, 110), (140, 650))

OFF = (0, 0, 0)
MOOD_COLORS = {
    "happy": (0, 36, 0),
    "calm": (0, 28, 28),
    "tired": (32, 24, 0),
    "busy": (36, 12, 0),
    "sad": (0, 0, 36),
}
EVENT_COLORS = {
    "hug": (36, 4, 18),
    "companion": (18, 0, 32),
    "checkin": (24, 24, 24),
}


def _start_pwm(gpio):
    try:
        pwm = PWM(Pin(gpio, Pin.OUT, value=0), freq=1000, duty_u16=0)
        print("PWM ready on GPIO%d" % gpio)
        return pwm
    except Exception as exc:
        print("PWM disabled on GPIO%d:" % gpio, exc)
        return None


def _zero_pwm(pwm, gpio):
    if pwm is None:
        return None
    try:
        pwm.duty_u16(0)
        return pwm
    except Exception as exc:
        print("PWM shutdown on GPIO%d:" % gpio, exc)
    try:
        pwm.deinit()
    except Exception as exc:
        print("PWM deinit on GPIO%d:" % gpio, exc)
    try:
        Pin(gpio, Pin.OUT, value=0)
    except Exception as exc:
        print("GPIO%d low failed:" % gpio, exc)
    return None


class Feedback:
    def __init__(self, pins, quiet):
        self.piezo_gpio = pins["PIEZO"]
        self.motor_gpio = pins["MOTOR"]
        self.piezo = _start_pwm(self.piezo_gpio)
        self.motor = _start_pwm(self.motor_gpio)
        self.pixel = None
        self.pixel_power = None
        self.quiet = quiet
        self.generation = 0
        self.pending = []
        self.ready = asyncio.Event()
        print("Feedback diagnostics: Space Mode %s" % ("on" if quiet else "off"))
        data_gpio, power_gpio = pins["NEOPIXEL"], pins["NEOPIXEL_POWER"]
        print("NeoPixel init: data GPIO%d, power GPIO%d active high" % (data_gpio, power_gpio))
        try:
            import neopixel
            self.pixel_power = Pin(power_gpio, Pin.OUT, value=0)
            data = Pin(data_gpio, Pin.OUT, value=0)
            self.pixel_power.value(1)
            time.sleep_ms(2)
            self.pixel = neopixel.NeoPixel(data, 1)
            if self._write_pixel(OFF):
                print("NeoPixel ready: power high requested, initial black write OK, module:",
                      getattr(neopixel, "__file__", "built-in/frozen"))
        except Exception as exc:
            print("NeoPixel init failed:", type(exc).__name__, exc)
            self._disable_pixel()

    def _disable_pixel(self):
        self.pixel = None
        if self.pixel_power is not None:
            try:
                self.pixel_power.value(0)
            except Exception as exc:
                print("NeoPixel power off failed:", exc)

    def _write_pixel(self, color):
        if self.pixel is None:
            if color != OFF:
                print("RGB unavailable:", color)
            return False
        try:
            self.pixel[0] = color
            self.pixel.write()
            print("RGB write OK:", color)
            return True
        except Exception as exc:
            print("RGB write failed:", color, type(exc).__name__, exc)
            self._disable_pixel()
            return False

    def set_quiet(self, quiet):
        self.quiet = quiet
        if quiet:
            self.generation += 1
            self.pending.clear()
            self._write_pixel(OFF)
            self.piezo = _zero_pwm(self.piezo, self.piezo_gpio)
            self.motor = _zero_pwm(self.motor, self.motor_gpio)

    def submit(self, kind, mood=None, incoming=False):
        source = "incoming" if incoming else "local"
        if self.quiet:
            print("Feedback skipped:", source, kind, "Space Mode on")
            return
        if len(self.pending) >= 24:
            print("Feedback skipped:", source, kind, "queue full")
            return
        color = None
        if incoming:
            if kind == "mood":
                if isinstance(mood, str):
                    color = MOOD_COLORS.get(mood)
            else:
                color = EVENT_COLORS.get(kind)
        self.pending.append((kind, color))
        self.ready.set()
        print("Feedback queued:", source, kind, "RGB", color, "depth", len(self.pending))

    async def _play(self, kind, generation):
        # Keep each powered burst bounded even if blocking HTTPS runs next.
        # Release the output before yielding during each inter-pulse gap.
        if kind == "hug":
            for on_ms, gap_ms in HEARTBEAT:
                if generation != self.generation:
                    return
                if self.motor is None:
                    print("PWM unavailable on GPIO%d" % self.motor_gpio)
                    return
                try:
                    self.motor.duty_u16(65535)
                    time.sleep_ms(on_ms)
                except Exception as exc:
                    print("Motor/LED GPIO%d playback failed:" % self.motor_gpio, type(exc).__name__, exc)
                    return
                finally:
                    self.motor = _zero_pwm(self.motor, self.motor_gpio)
                if self.motor is not None:
                    print("PWM sent: GPIO%d 1000 Hz duty 65535 for %d ms, then off" %
                          (self.motor_gpio, on_ms))
                await asyncio.sleep_ms(gap_ms)
        else:
            notes = CHIME if kind == "companion" else BLIP
            for frequency, duration in notes:
                if generation != self.generation:
                    return
                if self.piezo is None:
                    print("PWM unavailable on GPIO%d" % self.piezo_gpio)
                    return
                try:
                    self.piezo.freq(frequency)
                    self.piezo.duty_u16(32768)
                    time.sleep_ms(duration)
                except Exception as exc:
                    print("Piezo GPIO%d playback failed:" % self.piezo_gpio, type(exc).__name__, exc)
                    return
                finally:
                    self.piezo = _zero_pwm(self.piezo, self.piezo_gpio)
                if self.piezo is not None:
                    print("PWM sent: GPIO%d %d Hz duty 32768 for %d ms, then off" %
                          (self.piezo_gpio, frequency, duration))
                await asyncio.sleep_ms(30)

    async def run(self):
        print("Feedback worker started")
        while True:
            if not self.pending:
                self.ready.clear()
                await self.ready.wait()
                continue
            kind, color = self.pending.pop(0)
            generation = self.generation
            print("Feedback playing:", kind, "RGB", color)
            lit = False
            try:
                lit = color is not None and self._write_pixel(color)
                started = time.ticks_ms()
                await self._play(kind, generation)
                if not lit or generation != self.generation:
                    continue
                hold_ms = 1100 if kind == "hug" else 2400
                await asyncio.sleep_ms(max(0, hold_ms - time.ticks_diff(time.ticks_ms(), started)))
                if kind == "hug" and generation == self.generation:
                    self._write_pixel(OFF)
                    await asyncio.sleep_ms(200)
                    if generation == self.generation and self._write_pixel(color):
                        await asyncio.sleep_ms(1100)
            except Exception as exc:
                print("Feedback playback failed:", kind, type(exc).__name__, exc)
            finally:
                if lit:
                    self._write_pixel(OFF)

    def close(self):
        self.set_quiet(True)
        self._disable_pixel()

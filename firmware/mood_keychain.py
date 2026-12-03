"""Manual entry point: import mood_keychain; mood_keychain.run()."""
import _thread
import binascii
import gc
import os
import time

from cloud_client import ApiError, Client

MOODS = ("Good", "Okay", "Tired", "Busy")
COLORS = ((0, 25, 0), (0, 0, 25), (25, 18, 0), (18, 0, 25))
NOTICE_MS = 4000
PET_BATCH_SIZE = 3
PET_BATCH_PAUSE_MS = 2000
PET_RETRY_MS = (2000, 5000, 15000)


def screen_lines(height, status, selected, peer, notice="", pet=None):
    """Each row occupies eight vertical pixels and fits 16 characters."""
    lines = (status, "You: " + selected, "Peer: " + peer, notice)
    if pet and not notice:
        title = "Pet: " + pet["name"]
        body = tuple(pet["lines"]) + ("",) * (2 - len(pet["lines"]))
        if height == 32 and pet["lines"]:
            lines = (status, title) + body
        elif height == 64:
            lines += (title,) + body
    if height == 64:
        lines += ("",) * (7 - len(lines))
        lines += ("A:Next B:<3 C:Go",)
    return tuple(line[:16] for line in lines)


class PetNotice:
    """Show a distinct reply once on the 32-pixel display, pausing for notices."""
    def __init__(self):
        self.key = None
        self.remaining = 0
        self.visible_since = None

    def select(self, pet, blocked, now):
        if self.visible_since is not None:
            self.remaining -= time.ticks_diff(now, self.visible_since)
        self.visible_since = None
        if not pet or not pet["lines"]:
            return None
        key = (pet["revision"], pet["lines"])
        if key != self.key:
            self.key = key
            self.remaining = NOTICE_MS
        if blocked or self.remaining <= 0:
            return None
        self.visible_since = now
        return pet


class PetWork:
    """One pet worker owns its deadlines and its TLS client."""
    def __init__(self, interval):
        self.interval = interval
        self.signal = None
        self.pending = False
        self.next_batch = None
        self.next_read = None
        self.failures = 0

    def step(self, client, signal, active):
        if self.signal != signal:
            self.signal = signal
            if not self.pending:
                self.pending = True
                self.next_batch = None
                self.failures = 0
        now = time.ticks_ms()
        if self.pending and (self.next_batch is None or time.ticks_diff(now, self.next_batch) >= 0):
            try:
                for _ in range(PET_BATCH_SIZE):
                    if not active():
                        return None
                    if not client.process_pet():
                        self.pending = False
                        break
                    self.failures = 0
                    self.next_read = None
                self.next_batch = time.ticks_add(time.ticks_ms(), PET_BATCH_PAUSE_MS)
            except Exception:
                if self.failures == len(PET_RETRY_MS):
                    self.pending = False
                else:
                    self.next_batch = time.ticks_add(time.ticks_ms(), PET_RETRY_MS[self.failures])
                    self.failures += 1
        now = time.ticks_ms()
        if active() and (self.next_read is None or time.ticks_diff(now, self.next_read) >= 0):
            try:
                return client.get_pet()
            except Exception:
                return None
            finally:
                self.next_read = time.ticks_add(time.ticks_ms(), self.interval)
        return None


def event_color(event, elapsed):
    if event["type"] == "mood":
        return COLORS[MOODS.index(event["mood"])]
    if elapsed >= 2400:
        return (0, 0, 0)
    # Three red pulses, bright immediately and again every 800 ms.
    return (abs(400 - elapsed % 800) * 48 // 400, 0, 0)


class Link:
    # Only the UI enqueues/presents. Only the worker removes sends/ACKs.
    def __init__(self):
        self.lock = _thread.allocate_lock()
        self.outbox = []
        self.incoming = None
        self.presented = None
        self.status = "Connecting"
        self.running = True
        self.pet_ready = False
        self.pet_signal = 0
        self.pet = None

    def set_pet_ready(self, ready):
        with self.lock:
            if ready and not self.pet_ready:
                self.pet_signal += 1  # Recover unclaimed work on startup or reconnect.
            self.pet_ready = ready

    def set_pet(self, snapshot):
        with self.lock:
            current = self.pet
            if current and (snapshot["revision"] < current["revision"] or (
                snapshot["revision"] == current["revision"]
                and current["source"] in ("generated", "fallback") and snapshot["source"] == "rule"
            )):
                return
            self.pet = snapshot

    def pet_active(self):
        with self.lock:
            return self.running and self.pet_ready

    def pet_worker(self, poll_seconds):
        import config
        try:
            client = Client(config.DEVICE_TOKEN)
        except Exception:
            return
        work = PetWork(max(10, min(3600, poll_seconds)) * 1000)
        while self.running:
            with self.lock:
                ready, signal = self.pet_ready, self.pet_signal
            if ready:
                snapshot = work.step(client, signal, self.pet_active)
                if snapshot is not None:
                    self.set_pet(snapshot)
            time.sleep_ms(200)

    def enqueue(self, mood=None):
        with self.lock:
            if len(self.outbox) >= 8:
                return False
            event = {"request_id": binascii.hexlify(os.urandom(16)).decode(),
                     "type": "heart" if mood is None else "mood"}
            if mood is not None:
                event["mood"] = mood
            self.outbox.append(event)
        return True

    def exchange(self, client, poll_due):
        with self.lock:
            ack = self.presented
            send = self.outbox[0] if self.outbox else None
        if ack:
            reply = client.request("/events/ack", {"event_id": ack})
            if reply.get("event_id") != ack or reply.get("acknowledged") is not True:
                raise ValueError("Unexpected ACK")
            with self.lock:
                self.incoming = self.presented = None
        if send:
            reply = client.request("/events", send)
            if not reply.get("event_id") or not isinstance(reply.get("created"), bool):
                raise ValueError("Unexpected send reply")
            with self.lock:
                self.outbox.pop(0)
                self.pet_signal += 1
            self.status = "Online"
        if poll_due and self.incoming is None:
            events = client.request("/events?limit=1")["events"]
            if events:
                event = events[0]
                if not event.get("event_id") or not (event["type"] == "heart" or
                        (event["type"] == "mood" and event.get("mood") in MOODS)):
                    raise ValueError("Unknown event")
                with self.lock:
                    self.incoming = event
            return True
        return False

    def worker(self, poll_seconds):
        # DNS, Wi-Fi, NTP and TLS run off the button/OLED thread.
        import config
        import network
        try:
            client = Client(config.DEVICE_TOKEN)
            wlan = network.WLAN(network.STA_IF)
            wlan.active(True)
        except Exception:
            self.status = "Check TLS/config"
            return
        next_poll = time.ticks_ms()
        interval = max(10, min(3600, poll_seconds)) * 1000
        delay = 2
        while self.running:
            try:
                if not wlan.isconnected():
                    self.set_pet_ready(False)
                    self.status = "Joining Wi-Fi"
                    # A boot script or ESP-IDF auto-reconnect may already be joining.
                    if wlan.status() != network.STAT_CONNECTING and not wlan.isconnected():
                        wlan.connect(config.WIFI_SSID, config.WIFI_PASSWORD)
                    for _ in range(60):
                        if wlan.isconnected() or not self.running:
                            break
                        time.sleep_ms(200)
                    if not wlan.isconnected():
                        wlan.disconnect()
                        raise OSError("Wi-Fi offline")
                if time.gmtime()[0] < 2026:
                    self.status = "Set UTC clock"
                    import ntptime
                    ntptime.settime()
                    if time.gmtime()[0] < 2026:
                        raise ValueError("RTC unsynced")
                due = time.ticks_diff(time.ticks_ms(), next_poll) >= 0
                if self.exchange(client, due):
                    next_poll = time.ticks_add(time.ticks_ms(), interval)
                    self.status = "Online"
                self.set_pet_ready(True)
                delay = 2
                time.sleep_ms(150)
                continue
            except ApiError as exc:
                self.status = "HTTP " + str(exc.args[0])
            except Exception:
                if self.status != "Set UTC clock":
                    self.status = "Link/TLS retry"
            gc.collect()
            for _ in range(delay * 5):
                if not self.running:
                    return
                time.sleep_ms(200)
            delay = min(60, delay * 2)


def run(poll_seconds=None):
    import config
    import neopixel
    import ssd1306
    from machine import I2C, Pin

    height = config.OLED_HEIGHT
    if height not in (32, 64):
        raise ValueError("OLED_HEIGHT must be 32 or 64")
    power = Pin(2, Pin.OUT)
    power.value(1)
    pixel = neopixel.NeoPixel(Pin(0), 1)
    pixel[0] = (0, 0, 0)
    pixel.write()
    bus = I2C(0, sda=Pin(22), scl=Pin(20), freq=100000)
    oled = ssd1306.SSD1306_I2C(128, height, bus, addr=0x3C)
    pins = [Pin(n, Pin.IN, Pin.PULL_UP) for n in (26, 27, 32)]
    raw = [p.value() for p in pins]
    stable = raw[:]
    changed = [time.ticks_ms()] * 3
    link = Link()
    _thread.stack_size(16 * 1024)
    interval = config.POLL_SECONDS if poll_seconds is None else poll_seconds
    _thread.start_new_thread(link.worker, (interval,))
    try:
        _thread.start_new_thread(link.pet_worker, (interval,))
    except (OSError, MemoryError):
        print("Pet worker unavailable")
    index = 0
    notice = ""
    until = time.ticks_ms()
    peer = "Unknown"
    showing = None
    started = until
    previous = None
    pet_notice = PetNotice()
    try:
        while True:
            now = time.ticks_ms()
            for i, pin in enumerate(pins):
                level = pin.value()
                if level != raw[i]:
                    raw[i], changed[i] = level, now
                if level == stable[i] or time.ticks_diff(now, changed[i]) < 30:
                    continue
                stable[i] = level
                if level:
                    continue
                if i == 0:
                    index = (index + 1) % len(MOODS)
                else:
                    mood = MOODS[index] if i == 2 else None
                    notice = ("Queued " + (mood or "Heart")) if link.enqueue(mood) else "Queue full"
                    until = time.ticks_add(now, 1200)
            if showing is None:
                with link.lock:
                    if link.presented is None:
                        showing = link.incoming
                if showing:
                    started = now
                    if showing["type"] == "mood":
                        peer = showing["mood"]
            footer = notice if time.ticks_diff(until, now) > 0 else ""
            color = (0, 0, 0)
            if showing:
                elapsed = time.ticks_diff(now, started)
                if elapsed < NOTICE_MS:
                    footer = "Received " + showing.get("mood", "Heart")
                    color = event_color(showing, elapsed)
                else:
                    # Release the single inbox slot only after the full presentation.
                    with link.lock:
                        link.presented = showing["event_id"]
                    showing = None
            with link.lock:
                pet = link.pet
            if height == 32:
                pet = pet_notice.select(pet, bool(footer), now)
            lines = screen_lines(height, link.status, MOODS[index], peer, footer, pet)
            if lines != previous:
                oled.fill(0)
                for i, line in enumerate(lines):
                    oled.text(line, 0, i * 8)
                oled.show()
                previous = lines
            if pixel[0] != color:
                pixel[0] = color
                pixel.write()
            time.sleep_ms(15)
    finally:
        link.running = False
        pixel[0] = (0, 0, 0)
        pixel.write()

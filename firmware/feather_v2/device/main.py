# Feather V2 USB demo. Tap B1 for mood, B2 for hug, and B3 for the menu.
import asyncio
import gc
import json
import sys

from machine import Pin, SoftI2C

import config as C
from buttons import Buttons
from display import Display
from haptics import Feedback
from net import Net, new_event_id

MOODS = ("happy", "calm", "tired", "busy", "sad")
PRESENCE = ("online", "busy", "dnd")
CHECKINS = ("I'm home", "I'm safe", "Call me")
STATE_FILE = "state.json"
POLL_MS = 6_000
DEMO_PREFIX = "oneboard-"  # Used by the existing Windows Device B console.


def load_state():
    state = {"mood": "calm", "presence": "online", "space": False,
             "partner_mood": "calm", "last_msg": "", "last_received": ""}
    try:
        with open(STATE_FILE) as file:
            state.update(json.load(file))
    except (OSError, ValueError):
        pass
    return state


class App:
    def __init__(self):
        pins = C.PINS
        bus = SoftI2C(scl=Pin(pins["SCL"]), sda=Pin(pins["SDA"]), freq=C.OLED_FREQ)
        if C.OLED_ADDR not in bus.scan():
            raise OSError("OLED %s not found on SDA GPIO%d / SCL GPIO%d" %
                          (hex(C.OLED_ADDR), pins["SDA"], pins["SCL"]))
        self.disp = Display(bus, addr=C.OLED_ADDR)
        self.btn = Buttons({name: pins[name] for name in ("B1", "B2", "B3", "B4")}, C.LONG_PRESS_MS)
        self.net = Net(C)
        self.state = load_state()
        self.offline = True
        self.sync_requested = asyncio.Event()
        self.wifi_lock = asyncio.Lock()
        self.menu_index = None
        self.feedback = Feedback(pins, self.state["space"])

    def save(self):
        with open(STATE_FILE, "w") as file:
            json.dump(self.state, file)

    def show_home(self, text=None):
        if text is not None:
            self.state["last_msg"] = text
            self.save()
        self.disp.home(self.state["mood"], self.state["last_msg"],
                       offline=self.offline, space=self.state["space"])

    def send(self, kind, payload=None):
        event_id = new_event_id(DEMO_PREFIX + C.DEVICE_ID)
        self.net.queue_event(kind, payload, event_id)
        print("Queued", kind, event_id)
        self.sync_requested.set()

    async def sync(self):
        was_offline = self.offline
        async with self.wifi_lock:
            try:
                gc.collect()
                if not self.net.connect():
                    raise OSError("Wi-Fi connection failed")
                sent = self.net.flush()
                if sent:
                    print("Sent", sent, "event(s)")
                events = self.net.poll()
                self.offline = False
                if was_offline:
                    print("Connected: authenticated cloud poll OK")
                done = []
                for event in events:
                    event_id = event["event_id"]
                    if event.get("from") != C.PARTNER_ID:
                        continue
                    if self.handle_incoming(event):
                        done.append(event_id)
                if done:
                    self.net.ack(done)
                    print("ACK OK:", ", ".join(done))
            except OSError as exc:
                self.offline = True
                print("Sync:", exc)
            finally:
                self.net.disconnect()
        if self.offline != was_offline and self.menu_index is None:
            self.show_home()

    def handle_incoming(self, event):
        kind, payload, who = event.get("type"), event.get("payload", {}), C.PARTNER_NAME
        if kind == "mood":
            self.state["partner_mood"] = payload.get("mood", "calm")
            text = "%s feels %s" % (who, self.state["partner_mood"])
        elif kind == "presence":
            text = "%s is %s" % (who, payload.get("presence", "?"))
        elif kind == "hug":
            text = "%s sent you a hug" % who
        elif kind == "checkin":
            text = "%s: %s" % (who, payload.get("text", ""))
        elif kind == "companion":
            text = payload.get("text", "")
        else:
            return False

        self.menu_index = None
        self.state["last_received"] = text
        self.show_home(text)
        print("Received", kind, event["event_id"], "-", text)
        if kind != "presence":
            self.feedback.submit(kind, mood=payload.get("mood", "calm"), incoming=True)
        return True

    def next_mood(self):
        index = (MOODS.index(self.state["mood"]) + 1) % len(MOODS)
        self.state["mood"] = MOODS[index]
        if not self.state["space"]:
            self.send("mood", {"mood": self.state["mood"]})
        self.show_home("Mood: %s" % self.state["mood"])
        self.feedback.submit("mood")

    def hug(self):
        self.send("hug")
        self.show_home("Hug queued")
        self.feedback.submit("hug")

    def toggle_space(self):
        self.state["space"] = not self.state["space"]
        self.feedback.set_quiet(self.state["space"])
        self.save()
        self.send("space_mode", {"on": self.state["space"]})

    def menu_items(self):
        return ["Presence: " + self.state["presence"],
                "Space Mode: " + ("on" if self.state["space"] else "off")] + \
               list(CHECKINS) + ["Weather", "Back"]

    async def menu_input(self, name, kind):
        items = self.menu_items()
        if name == "B3" and kind == "tap":
            self.menu_index = (self.menu_index + 1) % len(items)
        elif name == "B1" and kind == "tap":
            self.menu_index = None
        elif name == "B2" and kind == "tap":
            item = items[self.menu_index]
            if item.startswith("Presence"):
                index = (PRESENCE.index(self.state["presence"]) + 1) % len(PRESENCE)
                self.state["presence"] = PRESENCE[index]
                self.save()
                if not self.state["space"]:
                    self.send("presence", {"presence": self.state["presence"]})
            elif item.startswith("Space Mode"):
                self.toggle_space()
            elif item in CHECKINS:
                self.send("checkin", {"text": item})
                self.menu_index = None
                self.show_home("Sent: " + item)
                return
            elif item == "Weather":
                await self.show_weather()
                return
            else:
                self.menu_index = None
        if self.menu_index is None:
            self.show_home()
        else:
            self.disp.menu("Menu", self.menu_items(), self.menu_index)

    async def show_weather(self):
        self.disp.message("Weather", "Checking...")
        text = "No connection"
        async with self.wifi_lock:
            try:
                if self.net.connect():
                    weather = self.net.weather()
                    text = "%s: %s, %dC" % (weather.get("city", "?"), weather.get("summary", ""),
                                             round(weather.get("temp_c", 0)))
            except OSError:
                pass
            finally:
                self.net.disconnect()
        self.disp.message("Weather", text)

    async def handle_button(self, name, kind):
        if self.menu_index is not None:
            await self.menu_input(name, kind)
        elif name == "B1" and kind == "long":
            self.toggle_space()
            self.show_home("Space Mode %s" % ("on" if self.state["space"] else "off"))
        elif kind == "tap":
            if name == "B1":
                self.next_mood()
            elif name == "B2":
                self.hug()
            elif name == "B3":
                self.menu_index = 0
                self.disp.menu("Menu", self.menu_items(), 0)
            elif name == "B4":
                self.disp.message(C.PET_NAME, self.state["last_received"] or "No messages yet.")

    async def ui(self):
        while True:
            for name, kind in self.btn.poll():
                try:
                    await self.handle_button(name, kind)
                except Exception as exc:
                    sys.print_exception(exc)
            await asyncio.sleep_ms(20)

    async def run(self):
        self.show_home()
        asyncio.create_task(self.ui())
        asyncio.create_task(self.feedback.run())
        while True:
            self.sync_requested.clear()
            await self.sync()
            try:
                await asyncio.wait_for_ms(self.sync_requested.wait(), POLL_MS)
            except asyncio.TimeoutError:
                pass


def start():
    app = App()
    try:
        asyncio.run(app.run())
    finally:
        app.feedback.close()
        app.net.disconnect()


if __name__ == "__main__":
    start()

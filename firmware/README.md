# Feather V2 Device A

The final Device A app is in [feather_v2/device/](feather_v2/device/). It runs on an Adafruit ESP32 Feather V2 with MicroPython v1.29.0 and a 128×64 SSD1306. See the [pin allocation](../hardware/PIN_ALLOCATION.md) before wiring. If your board needs the runtime, follow the [Adafruit MicroPython setup guide](https://learn.adafruit.com/adafruit-esp32-feather-v2/micropython-setup) for installation and use the runtime and GPIO assignment recorded for this demo. The MicroPython runtime provides `machine`, `network`, `framebuf`, `asyncio`, `tls`, and `neopixel`. `lib/` bundles the SSD1306 and Requests drivers.

## Upload and run

First create the pair and get its HTTPS URL using the [deployment guide](../backend/DEPLOYMENT.md). Run from the repository root in PowerShell using the virtual environment from the [README](../README.md#install-and-reproduce-the-demo).

```powershell
Copy-Item firmware/feather_v2/device/config.example.py firmware/feather_v2/device/config.py
.\.venv\Scripts\mpremote.exe connect list
```

Edit the ignored `config.py` privately. Use Device A’s ID and token, Device B’s ID as `PARTNER_ID`, an internet-connected 2.4 GHz Wi-Fi network, and the service URL ending in `/api` with no trailing slash. Connect the board by USB, close any other serial monitor, set the detected COM port, and leave buttons released.

```powershell
$port = 'COM3'
$mp = '.\.venv\Scripts\mpremote.exe'
& $mp connect $port exec "from machine import Pin, SoftI2C; b=SoftI2C(sda=Pin(22), scl=Pin(20), freq=100000); print([hex(a) for a in b.scan()]); assert 0x3c in b.scan()"
& $mp connect $port exec "import os; 'huzzah32-demo-a' in os.listdir('/') or os.mkdir('/huzzah32-demo-a')"
& $mp connect $port fs cp -r firmware/feather_v2/device :/huzzah32-demo-a/
& $mp connect $port exec "import os, sys; p='/huzzah32-demo-a/device'; os.chdir(p); sys.path.insert(0,p); sys.path.insert(1,p+'/lib'); import main; main.start()"
```

Proceed after the scan shows `0x3c` and the file copy succeeds. The app displays Pip and prints `Connected: authenticated cloud poll OK`. It polls about every six seconds when idle and requests a sync when a local event is queued. Keep the serial terminal open. To rerun, interrupt the current session with Ctrl+C and run the launch command again. The dedicated device directory holds `state.json` and `outbox.json` across runs.

## Controls and feedback

| Button | Home screen | Menu |
| --- | --- | --- |
| B1 | Tap to cycle and send a mood. Hold for 800 ms to toggle Space Mode | Tap to return home |
| B2 | Tap to send a hug | Select the highlighted item |
| B3 | Open the menu | Advance the selection |
| B4 | Replay the last received message on the OLED | — |

The menu includes Presence, Space Mode, “I'm home”, “I'm safe”, “Call me”, Weather and Back. Weather is a retained menu path and needs a configured city and external weather service. The `SP` icon indicates Space Mode. The board still renders and acknowledges incoming supported events while its NeoPixel and PWM feedback are muted. See the [incoming color table](../README.md#device-a-hardware).

The PWM driver plays a piezo blip or companion chime and requests two short motor pulses for hugs. The [validation record](../docs/FINAL_VALIDATION.md) gives the evidence for physical outputs. A standalone RGB check runs in RAM when the main app is stopped.

```powershell
& $mp connect $port run firmware/diagnostics/feather_v2_neopixel.py
```

The diagnostic steps through red, green, blue, and white. Compare the actual light with the serial messages.

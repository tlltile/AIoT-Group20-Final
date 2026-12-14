# Shared Feather V2 keychain firmware

Both keychains run the same app from [feather_v2/device/](feather_v2/device/). Each uses an Adafruit ESP32 Feather V2 with MicroPython v1.29.0 and a 128×64 SSD1306. See the [pin allocation](../hardware/PIN_ALLOCATION.md) before wiring. If your board needs the runtime, follow the [Adafruit MicroPython setup guide](https://learn.adafruit.com/adafruit-esp32-feather-v2/micropython-setup) for installation and use the runtime and GPIO assignment listed here. The MicroPython runtime provides `machine`, `network`, `framebuf`, `asyncio`, `tls`, and `neopixel`. `lib/` bundles the SSD1306 and Requests drivers.

## Upload and run

First create the pair and get its HTTPS URL using the [deployment guide](../backend/DEPLOYMENT.md). Run from the repository root in PowerShell using the virtual environment from the [README](../docs/INTEGRATION_GUIDE.md#reproduce-the-earlier-feather-v2-integration-build). Copy the template once to create the ignored local `config.py`, then list the connected boards.

```powershell
Copy-Item firmware/feather_v2/device/config.example.py firmware/feather_v2/device/config.py
.\.venv\Scripts\mpremote.exe connect list
```

Configure and upload one Feather at a time. In the local `config.py`, use the connected Feather’s registered ID and token as `DEVICE_ID` and `DEVICE_TOKEN`. Set `PARTNER_ID` to the other Feather’s registered ID. For Device A, enter A’s ID and token with B’s ID as the partner. For Device B, enter B’s ID and token with A’s ID as the partner. Both use the same `API_URL` ending in `/api` with no trailing slash. Set `WIFI` to an internet-connected 2.4 GHz network for the board and keep the config private.

Connect the Feather by USB, close any other serial monitor, set its detected COM port, and leave the buttons released. The upload commands use the same directory on both boards. Each board stores its configuration and state on its own flash.

```powershell
$port = 'COM3'
$mp = '.\.venv\Scripts\mpremote.exe'
& $mp connect $port exec "from machine import Pin, SoftI2C; b=SoftI2C(sda=Pin(22), scl=Pin(20), freq=100000); print([hex(a) for a in b.scan()]); assert 0x3c in b.scan()"
& $mp connect $port exec "import os; 'huzzah32-demo-a' in os.listdir('/') or os.mkdir('/huzzah32-demo-a')"
& $mp connect $port fs cp -r firmware/feather_v2/device :/huzzah32-demo-a/
& $mp connect $port exec "import os, sys; p='/huzzah32-demo-a/device'; os.chdir(p); sys.path.insert(0,p); sys.path.insert(1,p+'/lib'); import main; main.start()"
```

Proceed after the scan shows `0x3c` and the file copy succeeds. The app displays Pip and prints `Connected: authenticated cloud poll OK`. It polls about every six seconds when idle and requests a sync when a local event is queued. The dedicated device directory holds `state.json` and `outbox.json` across runs.

Leave the first board running in its serial terminal while configuring and uploading the second board in another terminal. Use the second board’s COM port for that upload. Each board reads the copy of `config.py` on its own flash. Keep both serial sessions open during a paired test. To restart a board, interrupt its session with Ctrl+C and rerun the launch command for its COM port.

## Controls and feedback

| Button | Home screen | Menu |
| --- | --- | --- |
| B1 | Tap to cycle and send a mood. Hold for 800 ms to toggle Space Mode | Tap to return home |
| B2 | Tap to send a hug | Select the highlighted item |
| B3 | Open the menu | Advance the selection |
| B4 | Replay the last received message on the OLED | — |

The menu includes Presence, Space Mode, “I'm home”, “I'm safe”, “Call me”, Weather and Back. Weather is a retained menu path and needs a configured city and external weather service. The `SP` icon indicates Space Mode. Either Feather continues to display and acknowledge supported incoming events when Space Mode mutes its NeoPixel and PWM feedback. See the [incoming color table](../docs/INTEGRATION_GUIDE.md#earlier-feather-v2-integration-hardware).

The PWM driver plays a piezo blip or companion chime and drives two short haptic pulses on the motor pin for incoming hugs. A standalone RGB check runs in RAM when the main app is stopped:

```powershell
& $mp connect $port run firmware/diagnostics/feather_v2_neopixel.py
```

The diagnostic steps through red, green, blue, and white. Compare the actual light with the serial messages.

# Physical test on COM3

Use the ESP32 MicroPython v1.26.0 board with the existing SSD1306 driver.
The cloud loop runs on an ESP32 worker thread; only the foreground loop touches
the buttons, OLED, or NeoPixel. The demo template polls for one event every 10 seconds
(10–3600 configurable). The eight-item FIFO, request IDs, and presented-but-unacknowledged
event ID are held in RAM. Retries within the same run preserve them. A reset
can lose queued sends or present a pending event again.

## Verified before the display refinement

One real ESP32 with the 128×32 OLED acted as Device A; the laptop acted as Device B
through the deployed HTTPS API. COM3 upload, Wi-Fi, authenticated polling, and A
mood selection worked. The laptop received the board's Heart (`PZIqUgAfPLmyEHLdZJPz`)
and Tired Mood (`Qn0W68wwxMTYHezoBbRT`). The incoming Heart
(`DCuVwGfUorQKFLx9tSJ7`) showed a Received message and red NeoPixel feedback.
Both that Heart and the incoming Busy Mood (`k7j9mJQ2GNOwDIoSJbgU`) were
acknowledged. Busy's visual presentation was not explicitly observed. Measured
send-to-ACK times were about 24–25 seconds with 30-second polling.

## Phase 4 physical regression

The same one-board setup passed the refined firmware regression. Wi-Fi and
authenticated HTTPS worked. The updated OLED showed separate local and peer
Moods; changing the local selection preserved the displayed peer Mood.

| Direction (ESP32 is A) | Event | Firestore event ID | Observation |
|---|---|---|---|
| A → laptop | Heart | `QdUZaUAAujv6OMgdrtEQ` | Sent successfully |
| A → laptop | Good Mood | `fYcVve2VDXlwxdBmopth` | Sent successfully |
| Laptop → A | Heart | `A0sHDNCAVydXjXn4OdYn` | Longer red indication and automatic ACK |
| Laptop → A | Busy Mood | `S2iaPHshGJgJ1N3rilzi` | Busy on OLED, purple NeoPixel, and automatic ACK |

| Configured polling interval | Incoming Heart send-to-ACK | Incoming Mood send-to-ACK |
|---|---:|---:|
| Previous, 30 s | 24.040 s | 25.263 s |
| Refined, 10 s | 7.255 s | 7.460 s |

These are individual observations. Three distinct red pulses were not observed.
Exact four-second notice duration and button responsiveness during a notice
were not independently measured. Wi-Fi interruption testing was deferred on
apartment Wi-Fi. Wrong-hostname rejection on the board, two physical ESP32s,
the final 128×64 panel, vibration, and battery integration remain unverified.
Peer Mood, queued sends, and ACK retry state last only for the current run.

## Update the already-tested board

From the repository root, run `Set-Location firmware` and `mpfshell`.
Stop the old program with Ctrl+C if the REPL is already open. At the shell:

```text
open COM3
put mood_keychain.py
repl
```

At the board REPL press Ctrl+D to clear any cached module and old worker. If an
existing startup script launches an application, interrupt it with Ctrl+C. Run
`import mood_keychain` and `mood_keychain.run(poll_seconds=10)`. This override
works with the existing private config. For a persistent setting, set
`POLL_SECONDS = 10` when preparing the next private config; choose 30–60
for normal use. Running without the override honors the board's config.

For a future regression, confirm Online, You, and Peer: Unknown on startup. Queue
a Heart and a Busy Mood from the laptop close together. Watch each notification
for four seconds, the Heart's three red pulses over 2.4 seconds, and the Busy
color. Press A during a notice: You should change immediately and the notice
should stay visible. Afterward Peer should retain Busy even when You changes or
another Heart arrives. Check ACKs and both outgoing buttons. ACK starts after
the full notification.
Also watch for the Wi-Fi driver warning on restart. Wi-Fi interruption recovery,
wrong-hostname TLS rejection, two physical boards, and the final 128×64 panel
still need physical checks. Vibration is unverified and remains inactive.

## Prepare private settings

Run from the repository root in PowerShell as the Windows user that owns the
DPAPI files. Select `a` or `b` for the board. This creates/replaces the local
plaintext `firmware/config.py` from the placeholder template; it never prints
the token or Wi-Fi password. Keep the machine and board private. Prepare and
upload each board separately; using the same token on both selects one identity.

```powershell
git check-ignore -q -- firmware/config.py
if ($LASTEXITCODE -ne 0) { throw 'Private configuration must be ignored and untracked' }
$slot = Read-Host 'Device slot (a or b)'
if ($slot -cnotin @('a','b')) { throw 'Expected a or b' }
$path = Join-Path $env:LOCALAPPDATA "EE4764\mood-api\mood-device-$slot-token.dpapi"
$secure = ConvertTo-SecureString ([IO.File]::ReadAllText($path))
$env:MOOD_SETUP_TOKEN = [Net.NetworkCredential]::new('', $secure).Password
try {
  $setup = @'
from getpass import getpass
from pathlib import Path
import os, runpy
settings = runpy.run_path('firmware/config_example.py')
settings['WIFI_SSID'] = input('Wi-Fi SSID: ')
settings['WIFI_PASSWORD'] = getpass('Wi-Fi password: ')
settings['DEVICE_TOKEN'] = os.environ.pop('MOOD_SETUP_TOKEN')
settings['OLED_HEIGHT'] = int(input('OLED height (32 or 64): '))
assert settings['OLED_HEIGHT'] in (32, 64)
lines = [k + ' = ' + repr(v) for k, v in settings.items() if k.isupper()]
Path('firmware/config.py').write_text(chr(10).join(lines) + chr(10), encoding='utf-8')
'@
  .\.venv\Scripts\python.exe -B -c $setup
  if ($LASTEXITCODE) { throw 'Private configuration failed' }
} finally { Remove-Item Env:MOOD_SETUP_TOKEN }
```

## First-time upload

Close other serial monitors. In PowerShell run `Set-Location firmware`, then
`mpfshell`. Enter the following at the mpfshell prompt, pausing after `ls` to
check for existing names. Back up any files you intend to replace. Keep the
existing smoke scripts and boot files. This test starts manually without a
`main.py` upload.

```text
open COM3
ls
put cloud_root.der
put cloud_client.py
put mood_keychain.py
put config.py
repl
```

At the MicroPython prompt run:

```python
import sys, time, machine, ssl, _thread
print(sys.version)
import mood_keychain
mood_keychain.run()
```

Ctrl+C stops the UI. Use Ctrl+D to soft-reset before starting another run, so
any previous network worker exits. Ctrl+Q returns from the Windows mpfshell
REPL. Never display the config module, its file, or HTTP headers.

## Physical checks

1. Start on the 128×32 prototype. Wait for **Online** (a successful authenticated
   inbox poll). A cycles Good, Okay, Tired, Busy, including while Wi-Fi is down.
   GPIO22/20 use I²C at 100 kHz, OLED address 0x3C, buttons 26/27/32 are
   active-low, NeoPixel data/power are 0/2. The motor has no code path.
2. TLS requires a correct UTC RTC. The worker tries `ntptime.settime()` when the
   year is below 2026. If NTP is unavailable or the date is wrong, stop, soft-reset,
   and set `machine.RTC().datetime((year, month, day, weekday, hour, minute, second, 0))`
   to current UTC at the REPL, then restart. A missing DER, unsupported SSL API,
   or untrusted chain blocks cloud traffic. The bundled public DER is GTS Root R4
   from the installed certifi bundle. If Google changes chains, verify a new
   Google trust anchor on the desktop before updating the board.
3. After a successful poll, stop the UI and test hostname rejection on the connected
   board, with **no HTTP request or token**. The wrap must raise a certificate
   verification error. A DNS, clock, or connectivity error is inconclusive. If a
   wrong name is accepted, stop using the build and investigate before sending events.
   Run these lines in the REPL (finish the block with a blank line):

   ```python
   import socket, ssl
   from cloud_client import HOST
   ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
   ctx.verify_mode = ssl.CERT_REQUIRED
   ctx.load_verify_locations(cafile="cloud_root.der")
   sock = socket.socket()
   sock.settimeout(12)
   sock.connect(socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)[0][-1])
   try:
       ctx.wrap_socket(sock, server_hostname="wrong.invalid")
       print("FAIL: wrong hostname accepted")
   finally:
       sock.close()
   ```
4. Prepare the peer with the other slot. Start both. B sends one Heart; C sends
   the selected Mood. Check peer OLED and LED (two distinct interactions), then
   wait two polls for absence of repeats. Repeat in reverse. With only one board,
   mark two-device presentation pending.
5. Interrupt Wi-Fi, enqueue a Heart and a Mood, cycle A, and reconnect without
   resetting. Expect one event of each type on the peer. Try interrupting the
   recipient link during presentation; if ACK is delayed, the same event should
   not flash again in that run. A lost ACK specifically is also covered offline.
6. Repeat with height 64 and the final panel. Verify visibility and pin mapping
   physically. A full power cycle is outside the RAM deduplication guarantee.

[MicroPython v1.26 TLS](https://docs.micropython.org/en/v1.26.0/library/ssl.html) ·
[ESP32 mbedTLS hostname verification implementation](https://github.com/micropython/micropython/blob/v1.26.0/extmod/modtls_mbedtls.c)

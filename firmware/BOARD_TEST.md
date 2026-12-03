# Physical test on COM3

Use the ESP32 MicroPython v1.26.0 board with the existing SSD1306 driver.
Heart and Mood delivery and pet work use separate ESP32 worker threads.
Only the foreground loop touches the buttons, OLED, or NeoPixel.
The demo template polls for one event every 10 seconds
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

## Phase 5C physical and cloud results

One ESP32 with a 128×32 OLED ran as Device A, with a laptop as Device B.
The firmware started and connected, and the ESP32 displayed pet responses.
Heart and Mood interactions triggered real Gemini inference. The laptop
retrieved the shared pet state and triggered processing using its device
token. The shared state advanced across interactions, and the ESP32 received
Device B's Busy Mood and acknowledged it automatically.

| Pet revision | Interaction | Event ID | Source | API response lines | Happiness / Energy / Bond |
|---:|---|---|---|---|---|
| 2 | Heart | `sRyl2GlvXpFwjFeEm6AX` | generated | `Hello friends!` / `Mochi loves you` | 58 / 52 / 6 |
| 3 | Device A Tired | `TZKCbBE6O4sgPvbBbIrO` | generated | `Rest well, A.` / `I am here.` | 58 / 48 / 7 |
| 4 | Device B Busy | `pSN6SZSx64Xdx6E8kS9u` | generated | `Busy day ahead?` / `I am right here!` | 58 / 46 / 8 |

Firestore confirmed the ESP32's ACK for the Busy event. Its send-to-ACK
latency was **11.014 seconds**, a single observation. The response lines in
the table are cloud evidence. Pet display was observed on the OLED, but exact
matching of the latest generated lines against the OLED remains unconfirmed.

Remaining checks include exact OLED text matching, the final 128×64 panel,
two physical ESP32s, button responsiveness and notification priority while
inference is pending, concurrent TLS memory use under repeated activity,
Wi-Fi interruption and restart recovery, ACK timing across repeated trials,
and wrong-hostname TLS rejection. Vibration remains inactive pending hardware
verification. Battery operation also remains unverified.

## Phase 5C update on COM3

From the repository root, close other serial monitors and run:

```powershell
Set-Location .\firmware
mpfshell
```

If the board is still running an app, use `open COM3` and `repl`, then press
Ctrl+C and Ctrl+Q to stop it and return to mpfshell. Upload only these two files
on the already-tested board:

```text
open COM3
put cloud_client.py
put mood_keychain.py
repl
```

If COM3 is already open in mpfshell, start at the first `put` command.

At the board REPL press Ctrl+D to clear any cached module and old worker. If an
existing startup script launches an application, interrupt it with Ctrl+C.
Start Phase 5C manually:

```python
import mood_keychain; mood_keychain.run(poll_seconds=10)
```

Keep the board's existing `config.py`, `cloud_root.der`, SSD1306 driver,
`boot.py`, `main.py`, and hardware smoke scripts. The override applies to
this run and uses the configured OLED height and Device A credentials.

### One-board Phase 5C test

In a separate PowerShell window, load the Device B token into memory. The
commands below expect the Windows user who owns the existing DPAPI files.
Run them on a private console and keep the bearer headers out of logs.

```powershell
$petApi = 'https://mood-api-249619932245.us-east1.run.app'
$petTokenDir = Join-Path $env:LOCALAPPDATA 'EE4764\mood-api'
function Get-PetDeviceHeaders($slot) {
    $path = Join-Path $petTokenDir "mood-device-$slot-token.dpapi"
    $secret = ConvertTo-SecureString ([IO.File]::ReadAllText($path))
    @{ Authorization = 'Bearer ' + [Net.NetworkCredential]::new('', $secret).Password }
}
$petB = Get-PetDeviceHeaders b
$before = Invoke-RestMethod "$petApi/pet" -Headers $petB
```

1. With the board Online, press A to cycle Mood, B to send a Heart, and C to
   send the selected Mood. Press A while the pet is processing and confirm
   that the selection changes immediately. On the 128×32 OLED, expect a
   temporary pet card followed by Online, You and Peer. The 128×64 layout
   reserves space for the latest pet reply below the main screen.
2. On the laptop, confirm receipt of both outgoing events, then ACK only
   the two test events. Wait for the pet version to advance and verify the
   reply as shown below. With an idle backlog, the most recent send's event
   ID should match the snapshot. The board may show only the newest response
   when two sends are close together.

   ```powershell
   $inbox = (Invoke-RestMethod "$petApi/events?limit=20" -Headers $petB).events
   $inbox | Select-Object event_id,type,mood,sender_id
   $testId = Read-Host 'Event ID of the board Heart or Mood to acknowledge'
   Invoke-RestMethod "$petApi/events/ack" -Method Post -Headers $petB -ContentType 'application/json' `
       -Body (@{event_id=$testId} | ConvertTo-Json -Compress)
   $latest = Invoke-RestMethod "$petApi/pet" -Headers $petB
   $latest | ConvertTo-Json -Depth 4
   ```

3. Send a Mood from B and explicitly process queued pet work. Verify that the
   board presents the incoming Mood with LED feedback and updates Peer. If an
   inbox notice and pet reply overlap, the inbox notice and ACK must proceed
   first. Repeat with a Heart using `type='heart'` and omitting the mood.
   Use a fresh request ID per deliberate send. If `processed` is false and
   the event ID is already visible in the snapshot, the board may have claimed it.

   ```powershell
   $fromB = Invoke-RestMethod "$petApi/events" -Method Post -Headers $petB -ContentType 'application/json' `
       -Body (@{type='mood'; mood='Busy'; request_id=[guid]::NewGuid().ToString('N')} | ConvertTo-Json -Compress)
   Invoke-RestMethod "$petApi/pet/process" -Method Post -Headers $petB -TimeoutSec 20
   Invoke-RestMethod "$petApi/pet" -Headers $petB | ConvertTo-Json -Depth 4
   ```

4. Allow any concurrent processing to finish. Compare A and B reads and
   check that revision and event ID changed from the starting snapshot.
   A `source` of `generated` confirms Gemini supplied the lines. `rule`
   can be an intermediate response. `fallback` confirms deterministic
   handling and does not establish a live Gemini reply. Wait at least two
   inbox polls to confirm the 32-pixel card does not reappear. For the
   64-pixel panel, confirm the latest reply stays readable between notices.

   ```powershell
   $petA = Get-PetDeviceHeaders a
   $a = Invoke-RestMethod "$petApi/pet" -Headers $petA
   $b = Invoke-RestMethod "$petApi/pet" -Headers $petB
   ($a | ConvertTo-Json -Depth 4 -Compress) -ceq ($b | ConvertTo-Json -Depth 4 -Compress)
   $b | ConvertTo-Json -Depth 4
   Remove-Variable petA,petB
   ```

5. If practical, interrupt Wi-Fi, queue a send, and reconnect. Verify it
   arrives once and pet work resumes. To check restart recovery, submit a
   new B event without processing it, then soft-reset and start the board.
   Its startup recovery pass should claim the pending event. Avoid this
   test while another device or laptop is actively draining the pair.

The worker does one recovery drain on startup or after reconnect and wakes
again after an accepted send, including a deduplicated retry. It processes at
most three jobs per batch with a two-second pause between full batches. An
empty response ends the drain. Failed processing gets up to three retries
with 2, 5, and 15-second delays, then awaits another send or reconnect.
Each processing request uses a 15-second socket timeout. The pet worker
checks for snapshots at 10-second intervals in demo mode when idle and
refreshes after a batch that claims work. A processing retry can claim a different job. The durable queue lives
on the backend, while the device's display and send/ACK retry state are in RAM.
A restart can show the existing pet response once and can lose unsent presses.
On the 32-pixel display, a reply waits behind notifications and appears for
up to four seconds of visible time. The latest reply can supersede an older
one before it appears.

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

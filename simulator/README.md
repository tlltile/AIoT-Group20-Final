# Windows Device B

The Device B simulator uses the Python 3.12 standard library. From the repository root:

```powershell
Copy-Item simulator/config.example.py simulator/config.py
```

Fill in Device B’s ID and token, Device A’s ID as `PARTNER_ID`, and the same Cloud Run `API_URL` passed to Device A. The demo console expects a URL beginning with `https://ldrsharedpet-demo-` and ending in `.run.app/api`. Keep `config.py` private.

```powershell
.\.venv\Scripts\python.exe simulator/windows_peer.py
```

The startup checks an intentional invalid-token HTTP 401 and then a successful authenticated poll. Windows uses Python’s default certificate validation and rejects redirects. The console commands are:

| Command | Action |
| --- | --- |
| `mood happy`, `mood calm`, `mood tired`, `mood busy`, `mood sad` | Send a mood to A |
| `hug` | Send a hug to A |
| `poll` | Show pending `oneboard-` events from the configured partner |
| `ack` | Acknowledge the IDs in the last displayed poll |
| `space-off` | Clear B’s Space Mode flag |
| `quit` | Exit |

When live Vertex AI inference is enabled on Cloud Run, the console labels genuine companion replies with `PASS live companion`. Incoming check-ins appear with their event IDs and types; send preset check-ins from Device A’s menu. Use a fresh pair so unrelated pending events do not fill the inbox.
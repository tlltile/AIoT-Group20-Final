# Optional PC Test Client

The Windows simulator is an optional development and validation utility that can act as the test peer for a physical keychain. It uses the Python 3.12 standard library. Use the [repository virtual environment](../docs/INTEGRATION_GUIDE.md#reproduce-the-earlier-feather-v2-integration-build) and run these commands from the repository root in PowerShell.

```powershell
Copy-Item simulator/config.example.py simulator/config.py
```

In the ignored `simulator/config.py`, set `DEVICE_ID` and `DEVICE_TOKEN` to the registered credentials for the test client. Set `PARTNER_ID` to the Feather’s ID. On the Feather, retain its own ID and token and use the test client’s registered ID as `PARTNER_ID`. Both use the same `API_URL`. This console expects a URL beginning with `https://ldrsharedpet-demo-` and ending in `.run.app/api`. Keep both configs private.

```powershell
.\.venv\Scripts\python.exe simulator/windows_peer.py
```

The startup checks an intentional invalid-token HTTP 401 and then a successful authenticated poll. Windows uses Python’s default certificate validation and rejects redirects. The console commands are:

| Command | Action |
| --- | --- |
| `mood happy`, `mood calm`, `mood tired`, `mood busy`, `mood sad` | Send a mood to the paired Feather |
| `hug` | Send a hug to the paired Feather |
| `poll` | Show pending `oneboard-` events from the configured partner |
| `ack` | Acknowledge the IDs in the last displayed poll |
| `space-off` | Clear the test client’s Space Mode flag |
| `quit` | Exit |

When live Vertex AI inference is enabled on Cloud Run, the console labels genuine companion replies with `PASS live companion`. Incoming check-ins appear with their event IDs and types; send preset check-ins from the Feather’s menu. Use a fresh pair so unrelated pending events do not fill the inbox.
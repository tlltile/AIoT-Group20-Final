"""Use the already registered B identity from a Windows Python terminal."""
import json
from pathlib import Path
import runpy
from urllib.error import HTTPError, URLError
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener
from uuid import uuid4

from ldr_cloud_console import run_console, validate_url


ROOT = Path(__file__).resolve().parent


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def main():
    config_path = ROOT / "config.py"
    if not config_path.is_file():
        raise SystemExit("Copy simulator/config.example.py to simulator/config.py first.")
    config = runpy.run_path(str(config_path))
    url = config["API_URL"]
    validate_url(url)
    opener = build_opener(NoRedirect(), ProxyHandler({}))

    def call(method, path, body=None, invalid=False):
        token = "invalid-one-board-test-token" if invalid else config["DEVICE_TOKEN"]
        headers = {"X-Device-Id": config["DEVICE_ID"], "Authorization": "Bearer " + token,
                   "Content-Type": "application/json"}
        data = json.dumps(body).encode("utf-8") if body is not None else None
        request = Request(url + path, data=data, headers=headers, method=method)
        try:
            with opener.open(request, timeout=65) as response:
                return json.load(response)
        except HTTPError as error:
            error.close()
            raise OSError(f"HTTP {error.code} {path}") from None
        except URLError as error:
            raise OSError(f"HTTPS request failed: {error.reason}") from None

    def invalid_poll():
        return call("GET", "/poll", invalid=True)

    try:
        run_console("Windows B", config["PARTNER_ID"], call, invalid_poll, lambda: uuid4().hex)
    except (OSError, ValueError, RuntimeError) as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()

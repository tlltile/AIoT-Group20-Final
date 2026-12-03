"""Small HTTP/1.0 client for the fixed Mood API. No redirects or proxies."""
import json
import socket
import ssl

HOST = "mood-api-249619932245.us-east1.run.app"
PET_SOURCES = ("rule", "generated", "fallback")


class ApiError(Exception):
    pass


def oled_line(value):
    return (isinstance(value, str) and 1 <= len(value) <= 16
            and value == value.strip() and all(" " <= c <= "~" for c in value))


def validate_pet(snapshot):
    if not isinstance(snapshot, dict):
        raise ValueError("Unexpected pet snapshot")
    revision = snapshot.get("revision")
    state = snapshot.get("state")
    lines = snapshot.get("lines")
    if (type(revision) is not int or revision < 0 or not oled_line(snapshot.get("name"))
            or not isinstance(state, dict) or not isinstance(lines, list)
            or any(type(state.get(key)) is not int or not 0 <= state[key] <= 100
                   for key in ("happiness", "energy", "bond"))):
        raise ValueError("Unexpected pet snapshot")
    source, event = snapshot["source"], snapshot["event_id"]
    if revision == 0:
        if lines or source is not None or event is not None:
            raise ValueError("Unexpected initial pet reply")
    elif (not 1 <= len(lines) <= 2 or not all(oled_line(line) for line in lines)
          or source not in PET_SOURCES or not isinstance(event, str) or not event):
        raise ValueError("Unexpected pet reply")
    return snapshot


def parse_response(raw):
    head, body = bytes(raw).split(b"\r\n\r\n", 1)
    lines = head.split(b"\r\n")
    code = int(lines[0].split()[1])
    if code not in (200, 201):
        raise ApiError(code)
    for line in lines[1:]:
        name, value = line.split(b":", 1)
        if name.lower() == b"content-length" and int(value) != len(body):
            raise ValueError("Incomplete body")
        if name.lower() == b"transfer-encoding":
            raise ValueError("Unsupported response framing")
    return json.loads(body.decode())


class Client:
    def __init__(self, token):
        alphabet = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
        if not 43 <= len(token) <= 128 or any(c not in alphabet for c in token):
            raise ValueError("Check private token configuration")
        self.token = token
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.context.verify_mode = ssl.CERT_REQUIRED
        with open("cloud_root.der", "rb") as root:
            self.context.load_verify_locations(cadata=root.read())

    def get_pet(self):
        return validate_pet(self.request("/pet"))

    def process_pet(self):
        reply = self.request("/pet/process", empty_post=True, timeout=15)
        if not isinstance(reply, dict) or type(reply.get("processed")) is not bool:
            raise ValueError("Unexpected pet processing reply")
        if reply["processed"] and (reply.get("source") not in PET_SOURCES
                                   or not isinstance(reply.get("event_id"), str)
                                   or not reply["event_id"]):
            raise ValueError("Unexpected processed event")
        return reply["processed"]

    def request(self, path, data=None, *, empty_post=False, timeout=12):
        payload = b"" if data is None else json.dumps(data).encode()
        method = "POST" if empty_post or data is not None else "GET"
        header = ("%s %s HTTP/1.0\r\nHost: %s\r\nAuthorization: Bearer %s\r\n"
                  "Connection: close\r\n" % (method, path, HOST, self.token))
        if data is not None:
            header += "Content-Type: application/json\r\nContent-Length: %d\r\n" % len(payload)
        elif empty_post:
            header += "Content-Length: 0\r\n"
        address = socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)[0][-1]
        sock = socket.socket()
        try:
            sock.settimeout(timeout)
            sock.connect(address)
            sock = self.context.wrap_socket(sock, server_hostname=HOST)
            remaining = memoryview((header + "\r\n").encode() + payload)
            while len(remaining):
                wrote = sock.write(remaining)
                if not wrote:
                    raise OSError("Write stopped")
                remaining = remaining[wrote:]
            raw = bytearray()
            while len(raw) <= 8192:
                part = sock.read(512)
                if part == b"":
                    return parse_response(raw)
                if not part:
                    raise OSError("Read stalled")
                raw.extend(part)
            raise ValueError("Oversized response")
        finally:
            sock.close()

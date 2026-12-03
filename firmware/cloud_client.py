"""Small HTTP/1.0 client for the fixed Mood API. No redirects or proxies."""
import json
import socket
import ssl

HOST = "mood-api-249619932245.us-east1.run.app"


class ApiError(Exception):
    pass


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

    def request(self, path, data=None):
        payload = b"" if data is None else json.dumps(data).encode()
        method = "GET" if data is None else "POST"
        header = ("%s %s HTTP/1.0\r\nHost: %s\r\nAuthorization: Bearer %s\r\n"
                  "Connection: close\r\n" % (method, path, HOST, self.token))
        if data is not None:
            header += "Content-Type: application/json\r\nContent-Length: %d\r\n" % len(payload)
        address = socket.getaddrinfo(HOST, 443, socket.AF_INET, socket.SOCK_STREAM)[0][-1]
        sock = socket.socket()
        try:
            sock.settimeout(12)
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

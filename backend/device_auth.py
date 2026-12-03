import os
import re
from hmac import compare_digest


def configured_pair(tokens=None):
    """Snapshot exactly two device credentials. Invalid configuration disables access."""
    if tokens is None:
        # A verification revision can isolate its writes from the demo devices.
        prefix = os.getenv("VERIFY_PAIR_PREFIX", "device")
        tokens = {f"{prefix}_{slot}": os.getenv(f"DEVICE_{slot}_TOKEN") for slot in ("A", "B")}
    if len(tokens) != 2:
        return ()
    devices = tuple(tokens.items())
    for device, token in devices:
        if not isinstance(device, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", device):
            return ()
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", token):
            return ()
    if compare_digest(devices[0][1], devices[1][1]):
        return ()
    return devices


def authenticate(header, devices):
    scheme, _, supplied = header.partition(" ")
    if scheme.lower() != "bearer" or not supplied.isascii() or len(supplied) > 128:
        return None
    identity = None
    for index, (device, expected) in enumerate(devices):
        if compare_digest(supplied, expected):
            identity = device, devices[1 - index][0]
    return identity

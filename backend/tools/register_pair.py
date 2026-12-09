"""Register (or re-key) the two keychains as a pair in Firestore.

Writes users/{deviceId} with the token's SHA-256, pair and partner ids, and
prints the plain tokens once: copy each into that keychain's config.py
(DEVICE_TOKEN) and into the phone app's settings.

Emulator:   FIRESTORE_EMULATOR_HOST=localhost:8080 GOOGLE_CLOUD_PROJECT=demo-ldr \
            python register_pair.py
Production: gcloud auth application-default login, then
            GOOGLE_CLOUD_PROJECT=<project-id> python register_pair.py
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets

import firebase_admin
from firebase_admin import firestore


def device_record(partner, pair, name, city, token):
    return {
        "token_sha256": hashlib.sha256(token.encode()).hexdigest(),
        "pair_id": pair,
        "partner_id": partner,
        "nickname": name,
        "weather_city": city,
    }


def create_demo_pair(path, project, database):
    if not project or not database or database == "(default)":
        raise SystemExit("A project and a named Firestore database are required for the demo pair.")
    if os.environ.get("FIRESTORE_EMULATOR_HOST"):
        raise SystemExit("Clear FIRESTORE_EMULATOR_HOST before registering a cloud demo pair.")
    manifest = json.loads(path.read_text(encoding="utf-8"))
    if (manifest["project"], manifest["database"]) != (project, database):
        raise SystemExit("The manifest project or database differs from the explicit target.")
    pair, a, b = manifest["pair"], manifest["a"], manifest["b"]
    if (a["id"] == b["id"] or not all(re.fullmatch(r"ldr-demo-[a-z0-9-]+", ident)
                                      for ident in (pair, a["id"], b["id"]))):
        raise SystemExit("Use distinct, demo-prefixed device IDs and a demo-prefixed pair ID.")
    if any(len(device["token"]) < 24 for device in (a, b)) or a["token"] == b["token"]:
        raise SystemExit("Use different randomly generated tokens for both devices.")

    firebase_admin.initialize_app(options={"projectId": project})
    db = firestore.client(database_id=database)
    batch = db.batch()
    for device, partner in ((a, b), (b, a)):
        record = device_record(partner["id"], pair, device["name"], "New York", device["token"])
        batch.create(db.collection("users").document(device["id"]), record)
    batch.create(db.collection("pairs").document(pair), {"members": [a["id"], b["id"]]})
    batch.commit()
    print(f"Created demo pair {pair} in {project}/{database}.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pair", default="pair-1")
    ap.add_argument("--a", default="keychain-a")
    ap.add_argument("--b", default="keychain-b")
    ap.add_argument("--a-name", default="A")
    ap.add_argument("--b-name", default="B")
    ap.add_argument("--city-a", default="New York")
    ap.add_argument("--city-b", default="New York")
    ap.add_argument("--token-a", help="reuse a token instead of generating one")
    ap.add_argument("--token-b")
    ap.add_argument("--create-demo-from", type=Path, help="create a demo pair from a private manifest")
    ap.add_argument("--project", help="explicit GCP project for --create-demo-from")
    ap.add_argument("--database", help="explicit named Firestore database for --create-demo-from")
    args = ap.parse_args()
    if args.create_demo_from:
        create_demo_pair(args.create_demo_from, args.project, args.database)
        return
    if args.project or args.database:
        ap.error("--project and --database require --create-demo-from")

    firebase_admin.initialize_app()
    db = firestore.client()
    tokens = {}
    for me, partner, name, city, tok in (
        (args.a, args.b, args.a_name, args.city_a, args.token_a),
        (args.b, args.a, args.b_name, args.city_b, args.token_b),
    ):
        token = tok or secrets.token_urlsafe(24)
        tokens[me] = token
        record = device_record(partner, args.pair, name, city, token)
        db.collection("users").document(me).set(record, merge=True)
    db.collection("pairs").document(args.pair).set({"members": [args.a, args.b]}, merge=True)

    for device, token in tokens.items():
        print(f"{device}: DEVICE_TOKEN = \"{token}\"")


if __name__ == "__main__":
    main()

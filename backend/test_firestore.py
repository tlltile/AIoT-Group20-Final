"""Live read smoke test. Run from the repository root with -m."""


def main():
    from backend.firestore_service import get_event

    if get_event("test_heart_001") is None:
        raise SystemExit("Smoke test document missing")
    print("Read events/test_heart_001 successfully")


if __name__ == "__main__":
    main()

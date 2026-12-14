"""User-approved System Settings automation scope; historical case IDs stay stable."""
ACTIVE_CASES = tuple(f"SETTINGS-{n:03}" for n in range(1, 9))

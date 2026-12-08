"""Approved automated Messages scope; external groups are manual only."""
MANUAL_CASES = tuple(f"MESSAGE-{n:03}" for n in range(49,54))
ACTIVE_CASES = tuple(f"MESSAGE-{n:03}" for n in range(1,55) if n not in range(49,54))

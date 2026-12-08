"""Current user-approved login scope; historical IDs stay stable."""
ACTIVE_CASES = tuple(f"AUTH-{n:03}" for n in (*range(1, 9), *range(19, 25)))
EXCLUDED_CASES = tuple(f"AUTH-{n:03}" for n in range(9, 19))

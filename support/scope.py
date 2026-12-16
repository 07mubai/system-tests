"""Current user-approved login scope; historical IDs stay stable.

AUTH-009~012 were restored when the redesigned login screen and verification-code
sending returned to scope (sending only, configured contacts, one send each).
Verification-code login itself (AUTH-013~018) stays excluded.
"""
ACTIVE_CASES = tuple(f"AUTH-{n:03}" for n in (*range(1, 13), *range(19, 25)))
EXCLUDED_CASES = tuple(f"AUTH-{n:03}" for n in range(13, 19))

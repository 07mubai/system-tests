"""Current user-approved login scope; historical IDs stay stable.

All 24 login IDs are active: password login (AUTH-001~008), verification-code
sending (AUTH-009~012), verification-code login (AUTH-013~018) and sessions
(AUTH-019~024). Code-login cases need the delivered code from a readable source
(dev_code or a locally configured IMAP mailbox); otherwise a case is blocked.
"""
ACTIVE_CASES = tuple(f"AUTH-{n:03}" for n in range(1, 25))
EXCLUDED_CASES = ()

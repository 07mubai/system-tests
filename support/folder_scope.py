"""Current user-approved folder automation scope; historical evidence is unchanged."""
EXCLUDED_CASES = {
    "FOLDER-021": "Temporarily excluded by user; Agent already has access to all folders and needs no sharing grant.",
    "FOLDER-026": "Local directory selection and content reading require manual verification.",
}
MANUAL_CASES = ("FOLDER-026",)
ACTIVE_CASES = tuple(f"FOLDER-{n:03}" for n in range(1, 32) if f"FOLDER-{n:03}" not in EXCLUDED_CASES)

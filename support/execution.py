"""Classify a lost test driver separately from product assertion failures."""
from playwright.sync_api import Error as PlaywrightError


def is_closed_error(error):
    return isinstance(error, PlaywrightError) and any(text in str(error) for text in (
        "Target page, context or browser has been closed",
        "Playwright connection closed", "Connection closed while reading from the driver",
        "Event loop is closed",
    ))


def stop_reason(error, browser=None):
    if error is None:
        return None
    if browser is not None and not browser.is_connected():
        return "Shared browser disconnected; remaining cases were not executed."
    if not is_closed_error(error):
        return None
    text = str(error)
    if any(part in text for part in ("Playwright connection closed", "reading from the driver",
                                    "Event loop is closed", "APIRequestContext")):
        return "Shared Playwright request/driver connection closed; remaining cases were not executed."
    # Closing just one page/context while the shared browser remains healthy is a case failure.
    return None


def close_context(context, runtime):
    try:
        context.close()
    except PlaywrightError as error:
        missing_context = ("Target.disposeBrowserContext" in str(error)
                           and "Failed to find context with id" in str(error))
        if not is_closed_error(error) and not missing_context:
            raise
        runtime.event("context_already_closed", detail=str(error).splitlines()[0])


def execution_fields(exitstatus, reason=None):
    status = "infrastructure_stopped" if reason else "interrupted" if int(exitstatus) == 2 else "completed"
    return {"execution_status": status, "execution_stop_reason": reason,
            "run_complete": status == "completed"}

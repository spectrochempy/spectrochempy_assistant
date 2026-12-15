"""Safe user-facing operation failures and bounded private diagnostic context."""

import re
import traceback
from pathlib import Path


# These messages originate in the shared workspace services. Unexpected exception
# messages can contain arbitrary account/HTTP data, so only their type and frame
# locations are retained, without arguments, locals or source-code excerpts.
OPERATIONAL_PREFIXES = (
    "A notebook is still executing.", "An AI reply is still running.",
    "Safe restart preparation was not confirmed:", "No supported terminal was found.",
    "Workspace Python is still running.", "Could not verify workspace Python shutdown.",
    "JupyterLab has not finished shutting down.", "JupyterLab is still starting.",
    "JupyterLab stopped during startup.", "JupyterLab did not confirm",
    "JupyterLab uses password authentication.", "Save and reopen JupyterLab",
    "The confirmed browser state changed", "Extension change failed:",
    "A setup step failed.", "Restore interrupted.",
    "Software changed while the restore point was being copied",
    "The updated package no longer declares", "An updated package no longer declares",
    "Updated component is missing:", "The scientific source revision changed",
    "Expected one scientific wheel", "Invalid scientific wheel",
    "Scientific wheel has an unexpected package name",
)
GENERIC = "Workspace settings failed. See operation details and workspace-management.log in the Desktop profile."


def redact(text):
    text = re.sub(r"https?://[^\s<>\"']+", "[private URL]", text, flags=re.IGNORECASE)
    text = re.sub(r"\b(authorization|(?:set-)?cookie)['\"]?\s*[:=]\s*[^\r\n]*", r"\1: [redacted]", text, flags=re.IGNORECASE)
    text = re.sub(
        r"(['\"]?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|token|password|secret|client[_-]?secret)['\"]?\s*[:=]\s*)"
        r"(\"[^\"]*\"|'[^']*'|[^\s,;}\]]+)",
        r"\1[redacted]", text, flags=re.IGNORECASE,
    )
    text = re.sub(r"\b(?:sk-[A-Za-z0-9_-]{8,}|gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)\b", "[redacted]", text)
    return text[:5000]


def settings_error(exc):
    from scpy_installer.recovery import RecoveryRequired
    from scpy_installer.recovery_fs import FilesystemError

    original = str(exc)
    known = isinstance(exc, (ValueError, FilesystemError, RecoveryRequired)) or isinstance(exc, (RuntimeError, OSError)) and original.startswith(OPERATIONAL_PREFIXES)
    message = redact(original) if known else GENERIC
    if not message.strip():
        message = GENERIC
    detail = f"Workspace settings failed: {type(exc).__name__}: {message}"
    frames = traceback.extract_tb(exc.__traceback__)[-12:]
    for frame in frames:
        detail += f"\n  at {redact(Path(frame.filename).name)}:{frame.lineno} ({redact(frame.name)})"
    pending = [exc]
    seen = set()
    while pending and len(seen) < 12:
        error = pending.pop()
        if id(error) in seen:
            continue
        seen.add(id(error))
        if isinstance(error, FilesystemError):
            detail += "\n  " + error.diagnostic()
        elif error is not exc:
            detail += f"\n  Related failure: {type(error).__name__}"
        pending.extend(getattr(error, "recovery_errors", ()))
        if error.__cause__ is not None:
            pending.append(error.__cause__)
    return message, detail

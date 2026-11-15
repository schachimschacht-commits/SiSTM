"""Where autosaves go."""
from pathlib import Path


def autosave_directory() -> Path:
    """Directory for autosave files, created if needed.

    Uses ./tournaments when it already exists in the working directory
    (running from the project folder, as in v1.1/v1.2). Otherwise, e.g.
    when started from an installed entry point or a desktop shortcut whose
    working directory may be read-only, uses ~/Documents/SiSTM.

    Returns:
        Path to an existing directory.
    """
    local = Path("tournaments")
    if local.is_dir():
        return local
    fallback = Path.home() / "Documents" / "SiSTM"
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback

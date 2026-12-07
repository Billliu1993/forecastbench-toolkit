from __future__ import annotations

import os
import tempfile
from pathlib import Path

from ._errors import ToolkitError


def replace_atomically(content: bytes | str, destination: Path, *, action: str) -> None:
    """Write `content` to `destination` so readers see the old or new file, never part.

    `action` completes the error message, such as "install the Resolution Set".
    """
    temporary_path: Path | None = None
    try:
        if isinstance(content, str):
            content = content.encode("utf-8")
        destination.parent.mkdir(parents=True, exist_ok=True)
        descriptor, temporary_name = tempfile.mkstemp(
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
        )
        temporary_path = Path(temporary_name)
        with os.fdopen(descriptor, "wb") as temporary_file:
            temporary_file.write(content)
            temporary_file.flush()
            os.fsync(temporary_file.fileno())
        os.replace(temporary_path, destination)
        temporary_path = None
    except (OSError, UnicodeError) as error:
        raise ToolkitError(f"Could not {action} at {destination}") from error
    finally:
        if temporary_path is not None:
            try:
                temporary_path.unlink(missing_ok=True)
            except OSError:
                pass

"""Export the same redacted text shown in the dashboard, only on request."""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from ._console import mask_secrets, strip_ansi


def redact(text):
    text = mask_secrets(strip_ansi(text))
    text = re.sub(r"(?i)pypi-[a-z0-9_=-]+", "***", text)
    text = re.sub(r"(?im)(\b(?:authorization|twine_password|password|api[_-]?token)\s*[:=]\s*).*", r"\1***", text)
    return "".join(c for c in text if c.isprintable() or c in "\n\t")


def snapshot(root, history, release):
    lines = [*history, *(release.log if release else ())]
    path = root / "output" / "pyencase.log"
    try:
        if path.is_file() and not path.is_symlink():
            with path.open("rb") as stream:
                stream.seek(max(0, os.fstat(stream.fileno()).st_size - 10000))
                lines.insert(0, stream.read(10000).decode(errors="replace"))
    except OSError:
        lines.insert(0, "Не удалось прочитать output/pyencase.log.")
    return redact("\n".join(lines))


def save(root, text):
    folder = root / "output"
    folder.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder, prefix="pyencase-session-",
                                     suffix=".log", delete=False) as stream:
        stream.write(text + "\n")
    return Path(stream.name)


def copy(text):
    """Keep clipboard data off command lines. Return False for unsupported terminals."""
    if sys.platform == "win32":
        commands = [("clip.exe",)]
    elif sys.platform == "darwin":
        commands = [("pbcopy",)]
    else:
        commands = [("wl-copy",), ("xclip", "-selection", "clipboard"), ("xsel", "--clipboard", "--input")]
    for command in commands:
        if not (exe := shutil.which(command[0])):
            continue
        try:
            result = subprocess.run([exe, *command[1:]], input=text.encode("utf-16le" if sys.platform == "win32" else "utf-8"),
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
            if result.returncode == 0:
                return True
        except (OSError, subprocess.TimeoutExpired):
            continue
    if sys.platform.startswith("linux") and os.getenv("DBUS_SESSION_BUS_ADDRESS"):
        try:
            from jeepney import DBusAddress, MessageType, new_method_call
            from jeepney.io.blocking import open_dbus_connection

            klipper = DBusAddress("/klipper", "org.kde.klipper", "org.kde.klipper.klipper")
            request = new_method_call(klipper, "setClipboardContents", "s", (text,))
            with open_dbus_connection() as bus:
                return bus.send_and_get_reply(request, timeout=2).header.message_type == MessageType.method_return
        except Exception:
            # Optional KDE integration. The caller can still save a local file.
            pass
    return False

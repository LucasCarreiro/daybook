from __future__ import annotations

import os
import secrets
import sys
from collections.abc import Mapping
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

TRUE_WORDS = {"1", "true", "yes", "on"}
FALSE_WORDS = {"0", "false", "no", "off", ""}
WEEK_STARTS = {"monday": 0, "sunday": 6}
SECRET_FILE_NAME = "secret.key"
DEFAULT_HOSTS = ["localhost", "127.0.0.1", "[::1]"]


class ConfigError(ValueError):
    pass


def env_flag(env: Mapping[str, str], name: str, default: bool = False) -> bool:
    raw = env.get(name)
    if raw is None:
        return default
    value = raw.strip().lower()
    if value in TRUE_WORDS:
        return True
    if value in FALSE_WORDS:
        return False
    raise ConfigError(f"{name} must be one of 1/0, true/false, yes/no or on/off, not {raw!r}")


def env_list(env: Mapping[str, str], name: str, default: list[str]) -> list[str]:
    raw = env.get(name)
    if raw is None or not raw.strip():
        return list(default)
    return [part.strip() for part in raw.split(",") if part.strip()]


def env_int(env: Mapping[str, str], name: str, default: int, low: int, high: int) -> int:
    raw = env.get(name)
    if raw is None or not raw.strip():
        return default
    try:
        value = int(raw.strip())
    except ValueError:
        raise ConfigError(f"{name} must be a whole number, not {raw!r}") from None
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low} and {high}, not {value}")
    return value


def time_zone(env: Mapping[str, str]) -> str:
    name = env.get("DAYBOOK_TIME_ZONE", "").strip() or "UTC"
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise ConfigError(f"DAYBOOK_TIME_ZONE {name!r} is not a known time zone") from None
    return name


def first_weekday(env: Mapping[str, str]) -> int:
    raw = env.get("DAYBOOK_WEEK_STARTS", "").strip().lower() or "monday"
    if raw not in WEEK_STARTS:
        raise ConfigError(f"DAYBOOK_WEEK_STARTS must be monday or sunday, not {raw!r}")
    return WEEK_STARTS[raw]


def default_data_dir(env: Mapping[str, str], platform: str = sys.platform) -> Path:
    if platform.startswith("win"):
        base = env.get("LOCALAPPDATA") or env.get("APPDATA")
        if base:
            return Path(base) / "daybook"
        return Path.home() / "AppData" / "Local" / "daybook"
    xdg = env.get("XDG_DATA_HOME", "").strip()
    if xdg:
        return Path(xdg) / "daybook"
    return Path.home() / ".local" / "share" / "daybook"


def data_dir(env: Mapping[str, str]) -> Path:
    raw = env.get("DAYBOOK_DATA_DIR", "").strip()
    if raw:
        return Path(raw).expanduser()
    return default_data_dir(env)


def secret_key(env: Mapping[str, str], folder: Path) -> str:
    given = env.get("DAYBOOK_SECRET_KEY", "").strip()
    if given:
        if len(given) < 32:
            raise ConfigError("DAYBOOK_SECRET_KEY must be at least 32 characters long")
        return given
    path = folder / SECRET_FILE_NAME
    if path.exists():
        stored = path.read_text(encoding="utf-8").strip()
        if len(stored) >= 32:
            return stored
        raise ConfigError(f"{path} holds a key shorter than 32 characters; remove it or fix it")
    folder.mkdir(parents=True, exist_ok=True)
    key = secrets.token_urlsafe(50)
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL
    try:
        handle = os.open(path, flags, 0o600)
    except FileExistsError:
        return path.read_text(encoding="utf-8").strip()
    with os.fdopen(handle, "w", encoding="utf-8") as stream:
        stream.write(key + "\n")
    return key

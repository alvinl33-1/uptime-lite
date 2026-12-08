"""Monitors come from a TOML file instead of an admin API.

Edit monitors.toml and the scheduler applies the change within a few seconds:
new names are added, changed URLs or intervals are updated, and monitors that
are no longer in the file are deleted along with their history.
"""
import logging
import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

from sqlalchemy.orm import Session

from . import statuspage
from .models import Monitor

log = logging.getLogger("config")

DEFAULT_PATH = "monitors.toml"
MIN_INTERVAL = 30
MAX_INTERVAL = 3600


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class MonitorConfig:
    name: str
    url: str
    interval_seconds: int = 60


def config_path() -> Path:
    return Path(os.getenv("MONITORS_FILE", DEFAULT_PATH))


def parse(text: str) -> list[MonitorConfig]:
    """Parse and validate the file. Raise ConfigError with a readable message."""
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"monitors file is not valid TOML: {exc}") from exc

    entries = data.get("monitor", [])
    if not isinstance(entries, list):
        raise ConfigError("use [[monitor]] tables, one per monitor")

    monitors: list[MonitorConfig] = []
    seen: set[str] = set()
    for number, entry in enumerate(entries, start=1):
        where = f"monitor {number}"
        if not isinstance(entry, dict):
            raise ConfigError(f"{where}: expected a table")
        name = entry.get("name")
        url = entry.get("url")
        interval = entry.get("interval_seconds", 60)
        if not isinstance(name, str) or not 1 <= len(name.strip()) <= 100:
            raise ConfigError(f"{where}: name must be 1 to 100 characters")
        name = name.strip()
        if name in seen:
            raise ConfigError(f"{where}: duplicate name {name!r}")
        if not isinstance(url, str) or not url.startswith(("http://", "https://")) or len(url) > 2000:
            raise ConfigError(f"{where} ({name}): url must start with http:// or https://")
        if not isinstance(interval, int) or isinstance(interval, bool) or not MIN_INTERVAL <= interval <= MAX_INTERVAL:
            raise ConfigError(
                f"{where} ({name}): interval_seconds must be a whole number from {MIN_INTERVAL} to {MAX_INTERVAL}"
            )
        seen.add(name)
        monitors.append(MonitorConfig(name=name, url=url, interval_seconds=interval))
    return monitors


def sync(db: Session, wanted: list[MonitorConfig]) -> dict[str, int]:
    """Make the monitors table match the config. Matches monitors by name."""
    existing = {m.name: m for m in db.query(Monitor).all()}
    counts = {"added": 0, "updated": 0, "deleted": 0}

    for item in wanted:
        monitor = existing.pop(item.name, None)
        if monitor is None:
            db.add(Monitor(name=item.name, url=item.url, interval_seconds=item.interval_seconds))
            counts["added"] += 1
        elif (monitor.url, monitor.interval_seconds) != (item.url, item.interval_seconds):
            monitor.url = item.url
            monitor.interval_seconds = item.interval_seconds
            counts["updated"] += 1

    for monitor in existing.values():
        db.delete(monitor)
        counts["deleted"] += 1

    db.commit()
    if any(counts.values()):
        statuspage.invalidate()
    return counts


class ConfigWatcher:
    """Re-read the file when its modification time changes."""

    def __init__(self, path: Path):
        self.path = path
        self._last_mtime: float | None = None

    def sync_if_changed(self, db: Session) -> bool:
        try:
            mtime = self.path.stat().st_mtime
        except FileNotFoundError:
            if self._last_mtime != -1.0:
                log.warning("monitors file %s not found; keeping the current monitors", self.path)
                self._last_mtime = -1.0
            return False

        if mtime == self._last_mtime:
            return False
        self._last_mtime = mtime

        try:
            wanted = parse(self.path.read_text(encoding="utf-8"))
        except ConfigError as exc:
            log.error("%s; keeping the current monitors", exc)
            return False

        counts = sync(db, wanted)
        log.info(
            "monitors file applied: %s monitors (%s added, %s updated, %s deleted)",
            len(wanted), counts["added"], counts["updated"], counts["deleted"],
        )
        return True

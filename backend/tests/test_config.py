import os

import pytest

from app import config, statuspage
from app.models import Check, Monitor


GOOD = """
[[monitor]]
name = "Example"
url = "https://example.com"

[[monitor]]
name = "API"
url = "https://api.example.com/health"
interval_seconds = 30
"""


def test_parse_reads_monitors_with_default_interval():
    monitors = config.parse(GOOD)
    assert monitors == [
        config.MonitorConfig("Example", "https://example.com", 60),
        config.MonitorConfig("API", "https://api.example.com/health", 30),
    ]


def test_parse_empty_file_means_no_monitors():
    assert config.parse("") == []


@pytest.mark.parametrize(
    "text, message",
    [
        ("not toml [", "not valid TOML"),
        ('[[monitor]]\nurl = "https://a.example"', "name must be"),
        ('[[monitor]]\nname = "A"\nurl = "ftp://a.example"', "url must start"),
        ('[[monitor]]\nname = "A"\nurl = "https://a.example"\ninterval_seconds = 5', "interval_seconds"),
        ('[[monitor]]\nname = "A"\nurl = "https://a.example"\ninterval_seconds = true', "interval_seconds"),
        ('[[monitor]]\nname = "A"\nurl = "https://a.example"\n[[monitor]]\nname = "A"\nurl = "https://b.example"', "duplicate"),
        ('monitor = "x"', "[[monitor]]"),
    ],
)
def test_parse_rejects_bad_files(text, message):
    with pytest.raises(config.ConfigError, match=message.replace("[", r"\[").replace("]", r"\]")):
        config.parse(text)


def test_sync_adds_updates_and_deletes_by_name(db_session):
    db_session.add_all([
        Monitor(name="Example", url="https://old.example.com", interval_seconds=60),
        Monitor(name="Gone", url="https://gone.example.com", interval_seconds=60),
    ])
    db_session.commit()
    gone = db_session.query(Monitor).filter_by(name="Gone").one()
    db_session.add(Check(monitor_id=gone.id, status="up", status_code=200, response_time_ms=1))
    db_session.commit()

    counts = config.sync(db_session, config.parse(GOOD))

    assert counts == {"added": 1, "updated": 1, "deleted": 1}
    rows = {m.name: (m.url, m.interval_seconds) for m in db_session.query(Monitor).all()}
    assert rows == {
        "Example": ("https://example.com", 60),
        "API": ("https://api.example.com/health", 30),
    }
    assert db_session.query(Check).count() == 0


def test_sync_without_changes_keeps_the_cache(db_session, fake_redis):
    config.sync(db_session, config.parse(GOOD))
    fake_redis.set(statuspage.CACHE_KEY, "{}")
    assert config.sync(db_session, config.parse(GOOD)) == {"added": 0, "updated": 0, "deleted": 0}
    assert fake_redis.get(statuspage.CACHE_KEY) == "{}"


def test_watcher_applies_file_only_when_it_changes(db_session, tmp_path):
    path = tmp_path / "monitors.toml"
    path.write_text(GOOD)
    watcher = config.ConfigWatcher(path)

    assert watcher.sync_if_changed(db_session) is True
    assert watcher.sync_if_changed(db_session) is False
    assert db_session.query(Monitor).count() == 2

    path.write_text('[[monitor]]\nname = "Only"\nurl = "https://only.example"\n')
    stat = path.stat()
    os.utime(path, (stat.st_atime, stat.st_mtime + 5))
    assert watcher.sync_if_changed(db_session) is True
    assert [m.name for m in db_session.query(Monitor).all()] == ["Only"]


def test_watcher_keeps_monitors_when_file_is_broken_or_missing(db_session, tmp_path):
    path = tmp_path / "monitors.toml"
    path.write_text(GOOD)
    watcher = config.ConfigWatcher(path)
    watcher.sync_if_changed(db_session)

    path.write_text("broken [")
    stat = path.stat()
    os.utime(path, (stat.st_atime, stat.st_mtime + 5))
    assert watcher.sync_if_changed(db_session) is False
    path.unlink()
    assert watcher.sync_if_changed(db_session) is False
    assert db_session.query(Monitor).count() == 2

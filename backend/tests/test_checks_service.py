from app import checks, statuspage
from app.models import Incident, Monitor


DOWN = {"status": "down", "status_code": 500, "response_time_ms": 80, "error": "http 500"}
UP = {"status": "up", "status_code": 200, "response_time_ms": 42, "error": None}


def add_monitor(db):
    monitor = Monitor(name="Example", url="https://example.com", interval_seconds=60)
    db.add(monitor)
    db.commit()
    db.refresh(monitor)
    return monitor


def test_three_failures_open_one_incident(db_session):
    monitor = add_monitor(db_session)
    for _ in range(4):
        checks.record_check(db_session, monitor, DOWN)
    assert db_session.query(checks.Check).count() == 4
    assert db_session.query(Incident).count() == 1


def test_success_resolves_the_open_incident(db_session):
    monitor = add_monitor(db_session)
    for _ in range(3):
        checks.record_check(db_session, monitor, DOWN)
    checks.record_check(db_session, monitor, UP)
    assert db_session.query(Incident).filter(Incident.resolved_at.is_(None)).count() == 0


def test_record_check_clears_the_status_cache(db_session, fake_redis):
    monitor = add_monitor(db_session)
    fake_redis.set(statuspage.CACHE_KEY, "{}")
    checks.record_check(db_session, monitor, UP)
    assert fake_redis.get(statuspage.CACHE_KEY) is None

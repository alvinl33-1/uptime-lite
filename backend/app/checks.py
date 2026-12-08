from collections.abc import Mapping

from sqlalchemy.orm import Session

from . import incidents, statuspage
from .models import Check, Monitor


def record_check(db: Session, monitor: Monitor, result: Mapping[str, object]) -> Check:
    """Save a check, then open or resolve an incident if the streak calls for it.

    The check is committed before incident evaluation so the evaluator can use
    the new result as part of its consecutive-failure window.
    """
    check = Check(monitor_id=monitor.id, **result)
    db.add(check)
    db.commit()
    db.refresh(check)

    incidents.evaluate(db, monitor.id)

    # Checks and incident transitions both affect the public status document.
    statuspage.invalidate()
    return check

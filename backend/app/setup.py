"""One-shot job: create the database tables if they do not exist yet."""
import logging

from .db import engine
from .models import Base

log = logging.getLogger("setup")


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(message)s")
    if engine is None:
        log.error("DATABASE_URL was never set")
        raise SystemExit(1)
    Base.metadata.create_all(engine)
    log.info("database tables are ready")


if __name__ == "__main__":
    main()

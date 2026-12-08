# Third-party notices

Uptime Lite is MIT licensed (see `LICENSE`). No third-party source code is bundled. Dependencies are downloaded when you build and stay under their own licenses:

- **Python (backend/requirements.txt):** FastAPI (MIT), Uvicorn (BSD-3-Clause), SQLAlchemy (MIT), psycopg (LGPL-3.0, used as an unmodified library), httpx (BSD-3-Clause), redis-py (MIT), pytest (MIT), fakeredis (BSD-3-Clause) and their dependencies.
- **JavaScript (frontend/package-lock.json):** React and React DOM (MIT), Vite (MIT), Vitest (MIT), TypeScript (Apache-2.0), oxlint (MIT) and their dependencies.
- **Container images:** `python`, `node`, `postgres`, `redis` and `nginxinc/nginx-unprivileged` from Docker Hub under their publishers' terms.

# Uptime Lite

A small self-hosted uptime monitor and public status page, built with FastAPI, PostgreSQL, Redis workers and React. List your sites in a TOML file, run `docker compose up`, and get a status page with 24-hour uptime, response times and incidents.

**Live demo of the full kit:** <https://35-224-222-83.sslip.io> (resets every hour)

![Status page during a partial outage](docs/screenshots/01-status-page-partial-outage.png)

## Features

- **Monitors from a file.** List sites in `config/monitors.toml`. The scheduler picks up changes within a few seconds: no restart, no admin page to secure.
- **Checks you can point at user-supplied URLs.** The checker resolves the hostname itself and refuses private, loopback, link-local and cloud metadata addresses (including IPv4-mapped IPv6). It never follows redirects, never reads response bodies, and times out after 5 seconds.
- **Scales out.** A scheduler queues due checks in Redis (with `SET NX` so nothing is queued twice) and any number of worker containers run them.
- **Incidents.** Three failed checks in a row open an incident; the next success resolves it. A unique partial index guarantees one open incident per monitor even with many workers.
- **Public status page.** A cached, read-only status document (never includes monitor URLs) and a responsive React page with light and dark mode that refreshes every 30 seconds.
- **Tested.** About 100 backend tests and frontend tests, run in GitHub Actions.

## Quick start

You need Docker with the Compose plugin.

```bash
git clone https://github.com/alvinl33-1/uptime-lite.git && cd uptime-lite

cp .env.example .env
sed -i.bak "s/^POSTGRES_PASSWORD=.*/POSTGRES_PASSWORD=$(openssl rand -hex 16)/" .env && rm .env.bak

cp config/monitors.example.toml config/monitors.toml   # then add your sites
docker compose up -d --build
```

Open <http://localhost:3000>. The first checks run within a few seconds.

## Adding monitors

```toml
[[monitor]]
name = "Website"
url = "https://example.com"
interval_seconds = 60   # 30 to 3600

[[monitor]]
name = "API"
url = "https://api.example.com/health"
interval_seconds = 30
```

Monitors are matched by name. Changing a URL or interval keeps the history; removing a monitor from the file deletes it and its history. If the file has a mistake, the scheduler logs it (`docker compose logs scheduler`) and keeps the current monitors.

## Architecture

```mermaid
flowchart LR
    Browser([Browser]) -->|:3000| Frontend[React status page / Nginx]
    Frontend -->|GET /api/status| API[FastAPI]
    Setup[Setup job] -->|create tables| DB
    API --> DB[(PostgreSQL)]
    Config[[config/monitors.toml]] --> Scheduler
    Scheduler[Scheduler] -->|due checks| DB
    Scheduler -->|enqueue| Redis[(Redis)]
    Redis --> Worker[Worker x N]
    Worker -->|safe HTTP check| Sites([Monitored sites])
    Worker -->|save check, incidents| DB
```

The setup job, API, scheduler and worker share one backend image with different commands. Only the worker can reach the internet; the database and Redis sit on an internal network. Nginx exposes `GET /api/status` and nothing else under `/api/`.

Run more workers with `docker compose up -d --scale worker=3`.

## Development

```bash
cd backend && python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt && python -m pytest

cd frontend && npm ci && npm test && npm run build
```

## Want an admin page, alerts and a production setup?

Uptime Lite is complete on its own and stays MIT licensed. If you want to build a monitoring product or an internal tool on top of it, the **[Uptime Monitor starter kit](https://buy.polar.sh/polar_cl_i3H5jwp2WIFmeEQFQOtQ0YGAWXMyqRJXTzlxu0GlkEB)** adds:

- A browser admin page and REST API for monitors, protected by an API key, with rate limiting
- Webhook alerts when incidents open and resolve (Slack, Discord or your own endpoint), retried for 24 hours
- Alembic migrations, 160+ backend tests, CI with dependency audits and container image scanning
- A step-by-step setup guide and a commercial license

## License

MIT, see [LICENSE](LICENSE).

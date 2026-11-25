# Installing Mealgrid

Mealgrid is one Python service. There is no database server, no Node build, no
container required, and nothing is fetched from the network at runtime.

## Prerequisites

- **Python 3.11 or newer** (`python3 --version`)
- **pip** for that interpreter (`python3 -m pip --version`)
- Linux, macOS or WSL. On Debian/Ubuntu `sudo apt-get install python3 python3-pip`
  if either is missing. Mealgrid itself installs no system packages.

No environment variables are required: every setting has a working default
(see `.env.example`).

## 1. Install dependencies, create the schema, seed the demo data

```bash
sh install.sh
```

This one command:

1. upgrades pip/setuptools/wheel,
2. installs the pinned dependencies from `requirements.txt`,
3. writes `.env` (copied from `.env.example`, with a freshly generated
   `SECRET_KEY`) if you do not have one,
4. creates the SQLite schema and seeds the demo household,
5. exits. It never starts the web server.

Equivalent manual steps:

```bash
python3 -m pip install -r requirements.txt
cp .env.example .env      # optional
```

## 2. Create the schema and seed the demo data

```bash
python3 -m seed
```

Safe to run any number of times: it checks for the demo household, meals,
staples and planned meals before inserting, so restarts never duplicate rows.
It exits without starting the server. (The app also does this on boot, so this
step is optional — useful when you want to prepare a database before starting.)

## 3. Run it

```bash
sh start.sh
# or explicitly:
python3 -m uvicorn main:app --host 0.0.0.0 --port 8000
```

Open <http://localhost:8000> and sign in with **cenius@cenius.ai / cenius**
(shown on the sign-in card, with a one-click fill button). You land on this
week's plan; `/dashboard` gives the at-a-glance overview of the same week.

To serve on another port: `PORT=9000 sh start.sh`.

## 4. Run the tests

```bash
python3 -m pytest
```

The suite creates its own temporary SQLite file, so it never touches your
`mealgrid.db`.

## Optional: browser smoke check

`tools/uicheck2.py` drives a real Chromium against a running instance and checks
that the dashboard, plan, shopping list and pantry render with no page errors and
no horizontal scrolling at 1280/1024/390/320 px. It needs an extra dev-only
dependency:

```bash
python3 -m pip install playwright && python3 -m playwright install chromium
MEALGRID_BASE_URL=http://localhost:8000 python3 tools/uicheck2.py
```

`MEALGRID_BASE_URL` defaults to the local dev server and can point at any host.

## Configuration

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | built-in dev key | Signs the CSRF cookie. Set a random value for any internet-facing deployment. |
| `DATABASE_URL` | `sqlite:///./mealgrid.db` | Any SQLAlchemy URL. SQLite needs no setup; Postgres needs `psycopg2-binary` installed. |
| `PORT` | `8000` | Used by `start.sh`. |
| `SECURE_COOKIES` | `false` | Set `true` behind HTTPS so cookies get `Secure`. |
| `DEBUG` | `false` | Verbose logging. |

`.env` is read at startup if present; real environment variables always win.

## Resetting the demo data

Delete the SQLite file and start again — the app recreates and reseeds it:

```bash
rm -f mealgrid.db mealgrid.db-wal mealgrid.db-shm
python3 -m seed
```

## Troubleshooting

- **`python3: command not found`** — install Python 3.11+ and re-run.
- **`ModuleNotFoundError: fastapi`** — the dependency install did not run for
  the interpreter you are launching. Re-run `sh install.sh`, or
  `python3 -m pip install -r requirements.txt` with the same `python3`.
- **Port already in use** — `PORT=8001 sh start.sh`.
- **Signed out immediately behind a proxy** — keep `SECURE_COOKIES=false` while
  testing over plain HTTP; set it to `true` once HTTPS terminates in front.

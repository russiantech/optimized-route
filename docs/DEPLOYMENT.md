# Deployment (Vercel)

Two Vercel projects from one repository, plus a Postgres database.

> **Status:** the configuration was validated (JSON/YAML parse, dependency bundle
> measured at about 247 MB against Vercel's 500 MB limit) and the application was
> run against PostgreSQL/PostGIS locally. **A real Vercel deployment and the
> GitHub Actions deploy job have not been run.** Expect to adjust something on
> the first deploy, and test with `smoke_test` and Swagger afterwards.

## 1. Database

1. In Vercel, **Storage > Create > Neon (Postgres)**, or any Postgres 14+ that
   offers PostGIS.
2. Run once: `CREATE EXTENSION IF NOT EXISTS postgis;`
   Without it the app still works using the in-memory strategy.
3. Keep both connection strings: pooled (`DATABASE_URL`, used at runtime) and
   unpooled (`DATABASE_URL_UNPOOLED`, used for migrations).

## 2. API project

Vercel > **Add New Project** > this repository > **Root Directory: `backend`**.
Vercel detects Django from `manage.py` and `config/wsgi.py`. Python 3.13 comes
from `backend/.python-version`; `backend/vercel.json` sets a 30 s limit and
excludes tests from the bundle.

| Variable | Value |
|---|---|
| `SECRET_KEY` | long random string (required) |
| `DEBUG` | `false` |
| `DATABASE_URL` | pooled connection string |
| `CORS_ALLOWED_ORIGINS` | the client's URL, e.g. `https://fuelroute-client.vercel.app` |
| `CORS_ALLOWED_ORIGIN_REGEX` | optional, for preview URLs |
| `NUM_PROXIES` | `1` |
| `REDIS_URL` | recommended: serverless instances do not share the file cache, so routes are re-fetched per instance |
| `API_KEY` | optional; if set, requests need `X-API-Key` |
| `HTTP_USER_AGENT` | `fuelroute/1.0 (your-email)` (required by OSRM/Nominatim policies) |

Load the schema and data from your machine, once and after each CSV change:

```bash
cd backend
export SECRET_KEY=anything DEBUG=false DATABASE_URL="<unpooled url>"
python manage.py migrate
python manage.py load_fuel_stations
```

Then open `https://<api>.vercel.app/api/docs/` and `/api/v1/health/`
(expect about 6,626 stations).

## 3. Client project

**Add New Project** > same repository > **Root Directory: `frontend`**. Vite is
detected. Set `VITE_API_URL=https://<api>.vercel.app` (no trailing slash), then
redeploy, because it is baked in at build time. Put the client's URL in the API's
`CORS_ALLOWED_ORIGINS`.

## 4. Automatic deploys

**Option A (simplest):** use Vercel's Git integration. Every push to `main`
deploys both projects. Run the migrate/load commands above when the schema or CSV changes.

**Option B (CI-controlled):** the `deploy` job in `.github/workflows/ci.yml` runs
only after tests pass, only on `main`, and skips quietly when secrets are missing.
It migrates and loads data, then deploys with the Vercel CLI. Secrets:
`VERCEL_TOKEN`, `VERCEL_ORG_ID`, `VERCEL_BACKEND_PROJECT_ID`,
`VERCEL_FRONTEND_PROJECT_ID`, `DATABASE_URL_UNPOOLED` (the migration step uses a throwaway `SECRET_KEY`; runtime variables stay in Vercel). If you use B,
turn off Git deployments in the Vercel projects to avoid deploying twice.

## 5. Known limits on serverless

- Cold start: loading the 6,600 stations and spatial index adds a second or so to
  the first request on an instance (`wsgi.py` warms it up at start).
- OSRM/Nominatim public servers are rate-limited and for light use. Self-host or
  use a paid provider for real traffic (`OSRM_BASE_URL`).
- The 500 MB bundle limit is why the API uses plain SQL for PostGIS and keeps
  dependencies minimal (SciPy is the largest at about 80 MB).

## Troubleshooting a Vercel deploy

| Symptom | Cause and fix |
|---|---|
| Build log says `Installing required dependencies from pyproject.toml` and then `ModuleNotFoundError: No module named 'django'` | Vercel reads `pyproject.toml` first, and one with no `[project]` dependencies installs nothing. The backend therefore keeps its tool settings in `pytest.ini`, `ruff.toml` and `.coveragerc`, and has **no** `pyproject.toml`. Do not add one unless it lists every runtime dependency. |
| The client shows "The server could not be reached" | Open the API URL in a browser. If it shows a Vercel login page, Deployment Protection is on for that URL: branch URLs such as `…-git-main-….vercel.app` are protected by default. Use the project's production domain (Project > Settings > Domains) for `VITE_API_URL`, and under Settings > Deployment Protection turn protection off for production (or choose "Only preview deployments"). Redeploy the client after changing `VITE_API_URL`. |
| Browser console shows a CORS error | Put the client's exact origin (scheme and host, no trailing slash, no path) in the API's `CORS_ALLOWED_ORIGINS`, then redeploy the API. |
| API returns 400 `DisallowedHost` | The hostname you called is not in `ALLOWED_HOSTS`. Vercel's own hostnames are added automatically; add custom domains yourself. |
| API returns 500 on startup | `SECRET_KEY` is missing (it is mandatory when `DEBUG` is false), or `DATABASE_URL` is wrong. Read the function logs. |
| Health check shows `stations: 0` | The database is empty. Run `migrate` and `load_fuel_stations` once against it (section 2). |

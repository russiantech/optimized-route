# Fuel Route API

Plan a road trip within the USA and get the route, the most cost-effective places to refuel, and the total fuel bill.

**Vehicle specifications:**
- Maximum range: 500 miles
- Fuel efficiency: 10 miles per gallon (MPG)

## Project Structure

Two separate projects, deployed separately:

| Folder | What | Stack |
|---|---|---|
| [`backend/`](backend) | JSON API and Swagger UI. No HTML, no client assets. | Django 6.1, DRF, drf-spectacular, SQLite or PostgreSQL/PostGIS |
| [`frontend/`](frontend) | Web client with map-based place picking. | React 19, TypeScript, Material UI, Leaflet, Vite |

The client only talks to the API over HTTP (`VITE_API_URL`); the API allows it through CORS. Either can be run, tested, and deployed without the other.

## Highlights

- **Pick places on the map.** Click or drag the start and finish pins, use your device location, or type.
- **Exact optimiser.** Dynamic programming that minimises fuel spend plus an optional cost per stop, checked against a linear-programming solver and exhaustive search.
- **One external call** for a typical request, none for a repeated one. Station geocoding is offline, and so are `City, ST`, ZIP, and `lat,lon` inputs.
- **Swagger UI at `/api/docs/`:** Try every endpoint from the browser.
- **SQLite or PostgreSQL + PostGIS.** SQLite needs nothing installed; with PostGIS, the corridor search runs as an indexed spatial query. Both give identical plans (tested).
- **Vercel-ready**, with CI that tests on both databases and deploys from `main`.

## Quick Start

**Requirements:**
- Python 3.12+
- Node 22.13+ (frontend only)

### Backend API

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` instead of `source …` to activate the virtual environment.

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
python manage.py migrate
python manage.py load_fuel_stations
python manage.py smoke_test          # one real New York -> Los Angeles plan
python manage.py runserver           # http://127.0.0.1:8000
```

### Frontend Client

Run this in a second terminal:

```bash
cd frontend
npm ci
npm run dev                          # http://localhost:5173, proxies /api to :8000
```

### Local URLs

| URL | What it is |
|---|---|
| <http://127.0.0.1:8000/api/docs/> | Swagger UI (also where `/` redirects) |
| <http://127.0.0.1:8000/api/schema/> | OpenAPI 3 document |
| <http://127.0.0.1:8000/api/v1/health/> | Health check |
| <http://localhost:5173/> | Web client |

## Database

| `DATABASE_URL` | Behaviour |
|---|---|
| Unset | SQLite file; stations searched with an in-memory index |
| `postgres://…` with PostGIS | Same, and the corridor search uses a GiST-indexed `geography` column |
| `postgres://…` without PostGIS | Works, using the in-memory index (a warning is logged) |

`STATION_BACKEND=auto|memory|postgis` forces a strategy.

PostGIS is used through plain SQL, so **GeoDjango and GDAL are not required** (they are unavailable on Vercel).

See [docs/DESIGN.md](docs/DESIGN.md).

### Try PostGIS Locally

Start a PostGIS container:

```bash
docker run -p 5432:5432 -e POSTGRES_PASSWORD=pw postgis/postgis:16-3.4
```

Then set the database URL before running migrations:

```bash
DATABASE_URL=postgres://postgres:pw@localhost:5432/postgres
```

## API

### Available Endpoints

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/v1/fuel-plans/` | Plan a trip |
| `GET` | `/api/v1/fuel-plans/map/?t=…` | Interactive map (signed link from a plan, valid 24 h) |
| `GET` | `/api/v1/places/nearest/?lat=…&lon=…` | Name a point picked on the map (offline) |
| `GET` | `/api/v1/fuel-stations/` | List stations: `state`, `search`, `ordering=price`, `page` |
| `GET` | `/api/v1/fuel-stations/{id}/` | One station |
| `GET` | `/api/v1/health/` | Liveness and data check |

### Plan a Trip

Send a `POST` request to `/api/v1/fuel-plans/`.

**Example using cURL:**

```bash
curl -X POST http://127.0.0.1:8000/api/v1/fuel-plans/ \
  -H "Content-Type: application/json" \
  -d '{"start": "New York, NY", "finish": "Los Angeles, CA"}'
```

### Request Parameters

| Field | Default | Meaning |
|---|---|---|
| `start`, `finish` | Required | `City, ST`, ZIP, `lat,lon`, or a street address |
| `start_fuel_percent` | `0` | Fuel already in the tank. `0` prices every gallon the trip burns |
| `stop_penalty_usd` | `5` | How much a stop "costs" when choosing. `0` = lowest fuel bill |
| `corridor_miles` | `10` | Maximum distance of a station from the route |
| `reserve_miles` | `0` | Range always left in the tank; bought at departure if you start below it |

### Response Structure

The response contains:

- `origin`
- `destination`
- `route` — distance, duration, and GeoJSON line
- `vehicle`
- `fuel_stops` — station, mile post, gallons, price, cost, and fuel on arrival
- `summary` — total cost and gallons
- `meta` — external calls, timing, station backend, and assumptions
- `map_url`

### Error Response Format

Errors always look like this:

```json
{
  "error": {
    "code": "no_feasible_fuel_plan",
    "message": "…",
    "details": {}
  }
}
```

### HTTP Status Codes

| Status | Codes |
|---|---|
| `400` | `validation_error` |
| `401` | `unauthorized` |
| `404` | `not_found` |
| `422` | `location_not_found`, `outside_usa`, `no_route`, `no_feasible_fuel_plan` |
| `429` | `throttled` |
| `503` | `routing_unavailable`, `data_unavailable` (no stations loaded) |

## Assumptions and Limitations

- Prices are read as USD per gallon. The file gives no date or fuel grade.
- The CSV has no coordinates, so stations are placed at their **city**. Confirm the exit before relying on a stop, and use `reserve_miles` for slack.
- Fuel used on the detour to a station is not added.
- Rows sharing an OPIS ID are one station; the median price is used.
- 620 Canadian rows are excluded.
- With `start_fuel_percent: 0`, the first fill is made at the cheapest station within 25 miles of the start. If there is none, the first station on the route supplies an estimated price and the stop is flagged `price_is_estimate`.
- The US border check for coordinates is approximate (within 30 miles of a US ZIP code).
- The default OSRM and Nominatim servers are free public services with usage policies and no uptime guarantee. Point `OSRM_BASE_URL` and `NOMINATIM_BASE_URL` at your own instances for production.
- OSRM uses a car profile, not a truck profile.

## Development

### Run Backend Checks

```bash
cd backend && ruff check . && pytest --cov
```

The tests run offline. Add `DATABASE_URL` to test PostGIS.

### Run Frontend Checks

```bash
cd frontend && npm test && npm run build
```

### Environment Configuration

Configuration is by environment variable:

- [backend/.env.example](backend/.env.example)
- [frontend/.env.example](frontend/.env.example)

## Documentation

| Document | For |
|---|---|
| [docs/UNDERSTANDING.md](docs/UNDERSTANDING.md) | The project at its core, each integration and why, and how to explain it to non-technical people |
| [docs/AI_WORKFLOW.md](docs/AI_WORKFLOW.md) | How AI was used and kept under control |
| [docs/DEMO.md](docs/DEMO.md) | Presentation guide: architecture, tools, requirement mapping, Loom script |
| [docs/DESIGN.md](docs/DESIGN.md) | Architecture decisions |
| [docs/TESTING.md](docs/TESTING.md) | Automated tests, Swagger and Postman demo, manual checks |
| [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) | Vercel, Postgres, environment variables, CI |
| [postman/](postman/fuelroute.postman_collection.json) | Postman collection |

## Data Credits

Place coordinates are derived from [GeoNames](https://www.geonames.org/) (CC BY 4.0) and the [`zipcodes`](https://pypi.org/project/zipcodes/) package.

Maps © OpenStreetMap contributors; routing by [OSRM](https://project-osrm.org/).
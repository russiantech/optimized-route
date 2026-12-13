# Demo and presentation guide

Audience: the Spotter AI reviewers. Goal: show in about four and a half minutes
that the project meets every requirement, that you understand how the pieces fit,
and that you build like a senior engineer.

Swagger UI is the technical demo (it does what Postman would, and it ships with
the project). The React client is the product demo. The two views show the same
API from the developer's side and the user's side. Postman is optional; skip it.

## 1. What to say about the architecture (the 30-second map)

```
 React + TypeScript + MUI            Django REST API                    Free services
 (Vercel, static)  ── HTTPS/JSON ──▶ (Vercel serverless)  ── 1 call ──▶ OSRM   route + distance
   map picking, results, Leaflet      validate, geocode,   ─ fallback ─▶ Nominatim  street addresses
   OpenStreetMap tiles (display)      plan, optimise                      
                                              │
                                              ▼
                                   Postgres/PostGIS or SQLite
                                   6,626 stations from the supplied CSV
```

Say it in one breath: "The client talks only to the API. The API turns two US
places into a route with one routing call, finds fuel stations along it from the
database, and an exact optimiser chooses where to stop and how much to buy."

## 2. How it meets or beats each requirement

| Requirement (from the brief) | How it is met | Where to show it |
|---|---|---|
| Latest stable Django | Django 6.1 with Django REST Framework | `backend/requirements.txt` |
| API takes start and finish locations in the USA | `POST /api/v1/fuel-plans/` accepts `City, ST`, ZIP, `lat,lon` or a street address; non-US places are refused (422 `outside_usa`) | Swagger |
| Returns a route map | GeoJSON route in the response, a shareable interactive map link (`map_url`), and the map in the client | Swagger response, client |
| Optimal, cost-effective fuel stops | Exact dynamic-programming optimiser, verified against a linear-programming solver and exhaustive search | `optimizer.py`, `test_optimizer.py` |
| Max range 500 miles | Enforced by the optimiser; infeasible routes get a clear 422 | `meta`, error example |
| 10 miles per gallon, total money spent | Gallons = distance / 10; `summary.total_fuel_cost` | Response summary |
| Use the supplied fuel-price file | Ingested, cleaned (Canadian rows out, duplicates merged), 6,626 stations placed on the map | `load_fuel_stations`, `/health/` |
| Use a free map/routing API | OSRM for routes, OpenStreetMap tiles for display, Nominatim as a fallback | Section 3 |
| Fast, with few external calls (1 ideal, 2-3 acceptable) | **1 call** per new route; **0** for a repeat (cached); station geocoding is done offline | `meta.external_calls` |
| GitHub repository and short demo video | Repo with tests, CI and docs; this video | |

Beyond the brief (say it briefly): map-based picking, interactive API docs,
separate API and client, automated tests and CI, a consistent error format, and a
stop-penalty so the plan is practical as well as cheap.

## 3. External tools: what each does and why it was chosen

| Tool | Role | Why this one | Calls per request |
|---|---|---|---|
| **OSRM** | Road route, distance and duration | Free, fast, open source; one call returns the whole geometry, which is what the "few external calls" rule asks for. Self-hostable | 1 (0 when cached) |
| **OpenStreetMap tiles + Leaflet** | Map background in the client and the shared map page | Free map display; Leaflet is light and well supported | Browser only, not the API |
| **Nominatim** | Street-address lookup | Only a fallback. City, ZIP and coordinates are resolved offline | 0 normally |
| **GeoNames + ZIP data** (built into the repo) | Coordinates for every city in the fuel file, and naming a map click | The CSV has no coordinates, and geocoding 6,600 rows through a public service would break its usage policy and the speed goal | 0 |
| **PostgreSQL / PostGIS (SQLite locally)** | Stores stations, finds those near the route | Production-grade for geographic data; SQLite keeps local setup trivial | 0 external |
| **Django REST Framework + drf-spectacular** | The API and its OpenAPI/Swagger docs | Standard, readable; docs are generated from the code and a test checks they match real responses | n/a |
| **React + TypeScript + Material UI** | The client | Requested stack; typed, accessible components | n/a |
| **Vercel** | Hosts the API and the client | Requested; Git-driven deploys | n/a |
| **GitHub Actions** | Lint, tests on both databases, build, deploy | Nothing reaches `main` untested | n/a |

## 4. Loom script (target 4:30)

Rehearse once. Before recording: open the **deployed** client and Swagger, plan a
different trip first so your demo trip is not already cached, close notifications,
zoom the browser to 110-125%, and have `optimizer.py` open in your editor.

| Time | Screen | Say |
|---|---|---|
| 0:00 | Client home | "This is a fuel route planner for trucks in the USA. You give it a start and a finish; it returns the route, where to refuel, and the total fuel cost, for a 500-mile range at 10 miles per gallon." |
| 0:20 | Architecture diagram (this file, section 1) | "A React and TypeScript client with Material UI calls a Django REST API. The API makes one call to OSRM for the route, reads fuel stations from the supplied CSV, held in PostgreSQL, and an optimiser picks the stops. The two apps are separate projects and deploy separately." |
| 0:50 | Client: click two points on the map | "People don't have to type: click the map, or drag the pins, or use your location. The API names the place offline." |
| 1:10 | Press Plan; show results | "Route on the map, each stop with its price and gallons, and the total spend. Note the stop numbers and the cost." |
| 1:40 | Client link to Swagger | "Here is the same API from a developer's point of view: Swagger UI, generated from the code." |
| 1:50 | Swagger: POST fuel-plans, Try it out, Execute | "I send start and finish. Response 200. `external_calls` is one: the routing call. Everything else, geocoding and station search, is offline or in the database." |
| 2:20 | Execute again | "Same request again: `external_calls` is zero, because the route is cached. That is how it stays fast and within the call budget." |
| 2:35 | Swagger: an error example (start `Paris, France`) | "Errors share one format with stable codes, here `outside_usa`." |
| 2:50 | `optimizer.py` | "The core is an exact optimiser. Picking the cheapest station in range can strand you or overspend, so it solves the whole trip. The insight: at each stop you either buy just enough to arrive empty at the next stop, or fill the tank. That makes dynamic programming exact." |
| 3:30 | `test_optimizer.py`, then CI run | "I don't trust it on my say-so: it is checked against a linear-programming solver and exhaustive search. CI runs lint, tests on SQLite and PostGIS, and builds the client before anything deploys." |
| 3:55 | `docs/` folder or README limitations | "Honest limits: the CSV has no coordinates, so stations are placed at city level; detour fuel isn't counted; routing is a car profile. Next steps: exact exits, live prices, a truck routing profile." |
| 4:15 | Back to the client result | "Requirements: Django API, route, optimal stops, total cost, free routing, one external call. Thanks for watching." |

Tips: speak slower than feels natural; narrate what you click before you click
it; do not read the code line by line; if something fails live, say what you
expect and move on (the deployed demo is backed by tests). Quote only numbers on
your own screen.

## 5. Questions to be ready for

| Question | Short answer |
|---|---|
| Why not just choose the cheapest station? | It may be out of reach, or force a worse purchase later. The optimiser considers the whole trip. |
| Why a stop penalty? | Pure cost minimisation adds stops to save cents. Default $5 when choosing; never added to the bill. Set 0 for the lowest fuel cost. |
| How many external calls? | One per new route. None for repeats; geocoding is offline. |
| How does it scale? | The API is stateless; the cache can be Redis; OSRM can be self-hosted; stations are an indexed table. |
| Why separate API and client? | Independent deploys and scaling; OpenAPI is the only contract between them. |
| Did you use AI? | Yes. See `docs/AI_WORKFLOW.md`: output treated as untrusted, verified by independent oracles and by running it on real machines. |
| Biggest weakness? | City-level station positions, because the file has no coordinates. |

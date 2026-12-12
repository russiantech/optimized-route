# Design decisions

## Request flow

```
POST /api/v1/fuel-plans/
  -> serializer          validate input
  -> geocoding           offline first, Nominatim only for free-form text
  -> routing             one OSRM call, cached 24 h
  -> RouteIndex          mile post and offset of every nearby station
  -> optimiser           which stops, how many gallons
  -> JSON + signed map link
```

| Layer | Location | Knows about |
|---|---|---|
| Domain (optimiser, geometry) | `planner/domain/` | Nothing from Django |
| Services (orchestration, providers) | `planner/services/` | Domain, cache, models |
| HTTP | `planner/api/` | Services |

## The optimiser

Choosing the cheapest nearby station can strand the vehicle or overspend, so the
problem is solved globally. For a fixed set of stops, an optimal plan buys at
each stop either **just enough to arrive at the next one empty** or **a full
tank**. Fuel on arrival is therefore one of a small set of values, which makes
dynamic programming exact: `O(n · w · log w)` for `n` stations and `w` stations
per tank range.

The **stop penalty** exists because pure cost minimisation produces tiny top-ups
whenever the next station is a few cents cheaper. It influences the choice of
stops but is never added to the fuel bill.

Correctness is tested against SciPy's linear-programming solver (random routes,
no penalty) and exhaustive subset search (with a penalty).

## Two projects, one contract

Django serves JSON and the Swagger page only: no templates for the client, no
static files, no WhiteNoise. The React app is a separate build with its own
host. They share nothing but the HTTP contract, which is published as OpenAPI
(`/api/schema/`) and checked by a test that validates real responses against it.
Browser access is limited by CORS to the origins in `CORS_ALLOWED_ORIGINS`.

## Stations: PostGIS when available, memory otherwise

There are about 6,600 stations, read-only between imports, so an in-memory index
is fast enough and needs nothing installed. A production database is still the
right home for the data, so both are supported behind one interface
(`planner/services/stations.py`):

| Strategy | Used when | How it finds stations near the route |
|---|---|---|
| `MemoryStations` | SQLite, or Postgres without PostGIS | Loads rows once, NumPy distance to the route's points |
| `PostGISStations` | PostgreSQL with the `postgis` extension | One SQL query, `ST_DWithin` on a GiST-indexed `geography` column |

Decisions worth knowing:

- **No GeoDjango.** It needs GDAL on the host, which Vercel's Python runtime does
  not have. Migration `0002` adds a *generated* column (`location`, computed from
  latitude/longitude) with raw SQL, and the query is plain SQL. The ORM model is
  unchanged and stays portable. If PostGIS is missing, the migration logs a
  warning and the app uses the in-memory strategy.
- **Spheroid off** (`ST_DWithin(..., false)`): a sphere is faster and the error is
  far below the city-level accuracy of the station positions.
- **Determinism.** Equal prices at the same mile are tie-broken by station id in
  the optimiser, so both strategies return the same plan (found when a test
  first showed them differing; now covered by an equivalence test).
- **Scale.** The prefilter is what keeps the optimiser fast: a coast-to-coast
  corridor holds a few hundred candidates, taking milliseconds. The optimiser is
  roughly `O(n · w)`, so handing it all 6,000+ stations at once would take
  seconds; do not remove the prefilter.

## Why geocode offline

Geocoding thousands of rows through a public service breaks its usage policy and
makes imports slow and unrepeatable. A committed gazetteer matches every US city
in the file. ZIP-centroid data takes priority because it follows postal naming
and picks the right town where a state has several of the same name. The cost is
city-level precision.

## Vehicle range and MPG

Both are settings fixed to the specification (500 miles, 10 MPG), hence a
50-gallon tank.

## What a production version would add

1. Exact station coordinates and highway exit side, with real detour distances.
2. Timestamped prices from a feed, with an import history.
3. A truck routing profile (height, weight, hazmat) and per-truck consumption.
4. Hours-of-service breaks, combined with fuel stops.
5. Redis, per-client API keys, metrics and tracing.

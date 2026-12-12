# Understanding the project

Read this to own the project: what it does, why each piece exists, and how to say
it to different audiences.

## 1. The one-minute version

> You give the API a start and a finish in the USA. It asks a routing service for
> the road, finds fuel stations near that road, and works out **where to stop and
> how much to buy** so the truck never runs dry and the total fuel bill is as low
> as possible. It returns the route, the stops and the cost.

The truck holds fuel for 500 miles and does 10 miles per gallon (a 50-gallon tank).

## 2. The core idea: buy where it is cheap, only as much as needed

Fuel prices differ a lot between stations. The naive plan, "fill up every time",
wastes money by buying expensive fuel you did not need. The smart plan buys *just
enough* to reach a cheaper station, and fills up only where fuel is cheapest.

Worked example, a 1,000-mile trip starting with an empty tank:

| Mile | Price per gallon |
|---|---|
| 0 | $3.80 |
| 200 | $3.00 |
| 500 | $3.60 |
| 700 | $3.10 |

- **Fill the tank at every station:** $420.00.
- **Optimised:** buy 20 gal at mile 0 (just enough to reach mile 200), 50 gal at
  mile 200 (the cheap one, fills the tank), 30 gal at mile 700. Total **$319.00**.

That is a 24% saving on this toy route, from nothing but timing the purchases.
These figures are real optimiser output for that made-up example, not a claim
about real roads.

**Why it needs real maths.** Greedy rules ("always go to the cheapest in range")
can fail: the cheapest station may be so far that you must also stop somewhere
pricey. The optimiser considers every sensible combination using dynamic
programming and returns the genuinely cheapest plan. The key insight that makes
it tractable: in a best plan, at each stop you either buy *exactly enough to reach
the next stop empty* or *fill the tank*. That leaves a small, finite set of
possibilities to compare.

**The stop penalty.** Pure cost minimising will suggest silly stops to save two
cents. Each stop costs the driver time, so the API adds a small penalty (default
$5) when *choosing*. It is never added to the bill you see. Set it to 0 for the
absolute lowest fuel cost.

## 3. How a request flows

1. **Validate** the input (clear error messages if wrong).
2. **Geocode**: turn "Dallas, TX" or a ZIP or coordinates into a point, using a
   built-in offline list of US places. Only free-form street addresses need an
   outside service.
3. **Route**: one call to OSRM for the road geometry and distance (cached 24 h).
4. **Find stations** near the route (database or in-memory index).
5. **Position** each station by how many miles along the road it sits.
6. **Optimise** which stops and how many gallons.
7. **Respond** with JSON plus a link to an interactive map.

## 4. The integrations, and why each one matters

Use this table when someone asks "why did you choose that?".

| Piece | What it does | Why it is here | If it were absent or failed |
|---|---|---|---|
| **OSRM** (open routing) | Gives the road path and distance | The brief required a free map/routing API and few calls; one call returns the whole route | API answers 503 `routing_unavailable`; a cached route keeps working |
| **Nominatim** (OpenStreetMap search) | Finds street addresses | Only used as a fallback; most inputs resolve offline, which keeps calls minimal | Free-form addresses fail with a clear 422; city/ZIP/coordinates still work |
| **Offline place list** (GeoNames + ZIP data) | Gives coordinates for every city in the fuel file | The CSV has no coordinates, and geocoding 6,600 rows through a public service breaks its usage policy | Stations could not be placed on a map |
| **PostgreSQL + PostGIS** | Stores stations; finds those near the route with an indexed spatial query | The production-grade home for geographic data; scales past what memory holds | Falls back to the in-memory index with a logged warning, same results |
| **SQLite** | Zero-setup local database | Anyone can run the project in two minutes | n/a |
| **Django REST Framework** | Builds the JSON API | Standard, readable, well supported | n/a |
| **Swagger / OpenAPI** (drf-spectacular) | Generates interactive API docs from the code | Doubles as a live demo and a contract; a test checks the docs match real responses, so they cannot drift | Docs page unavailable; API unaffected |
| **React + MUI + Leaflet** (separate app) | The user-facing client with map picking | People prefer clicking a map to typing; kept separate so API and client deploy and scale independently | API still fully usable through Swagger/Postman |
| **CORS** | Lets only the client's address call the API from a browser | Security; the separation needs it | Browser calls blocked |
| **Redis** (optional) | Shared cache | Serverless instances do not share memory; this makes the "one external call" promise hold across instances | Each instance caches separately; more external calls |
| **Vercel** | Hosts both apps | Requested; simple Git-driven deploys | n/a |
| **GitHub Actions** | Runs lint, tests (SQLite and PostGIS), build, deploy | Nothing reaches `main` untested | n/a |

## 5. Explaining it to a non-technical person

Pick the version that suits the person.

**A friend or family member**
"You know how fuel is cheaper at some stations? I built a tool for truck drivers
that plans a long trip: you type where you start and finish, and it tells you
exactly where to fill up and how much, so the fuel bill is as low as possible."

**A manager or recruiter**
"It saves a trucking company money on its biggest recurring cost, fuel. It looks at
the route and today's station prices and returns a stop-by-stop plan with the total
cost. On my sample route that is about a quarter cheaper than just filling up
whenever. It responds in well under a second, and it only makes one outside call per
trip, so it is cheap and fast to run."

**Analogies that work**
- *The optimiser* is a good grocery shopper: buy only what you need until you
  reach the cheap store, then stock up there.
- *The route service* is a taxi dispatcher who tells you the road; we ask once
  and remember the answer.
- *The cache* is a notepad: we do not phone the dispatcher twice for the same trip.
- *The database index* is the index of a book: find the stations near the road
  without reading every page.
- *Swagger* is a restaurant menu with a "try this dish" button.
- *CORS* is the bouncer: only the client app's name is on the list.
- *Separating API and client* is like a kitchen and a dining room: either can be
  renovated without closing the other.

## 6. Honest limits (say these before they ask)

- Stations are placed at **city** level, because the CSV has no coordinates. The
  plan says which town to stop in, not which exit.
- Fuel burned on a detour to a station is not counted.
- Routing is a car profile, not a truck profile.
- Prices are whatever the CSV holds; no date or fuel grade.
- Public OSRM/Nominatim servers are for light use; production needs your own.
- The numbers I quote from my own checks used a stand-in router in an offline
  test environment, so run `python manage.py smoke_test` for real-road figures
  before the demo.

## 7. If asked "what would you do next?"

Exact station coordinates and exit side; live price feeds; a truck routing
profile; hours-of-service breaks combined with fuel stops; per-client API keys,
metrics and tracing.

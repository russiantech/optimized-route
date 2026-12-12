# Testing and demo guide

## 1. Automated tests

```bash
cd backend
pip install -r requirements-dev.txt
pytest --cov                      # SQLite, offline, no services needed
DATABASE_URL=postgres://user:pw@localhost:5432/db pytest --cov   # PostgreSQL + PostGIS

cd ../frontend
npm ci && npm test && npm run build
```

With PostGIS available nothing is skipped; on SQLite the four PostGIS-only tests
are skipped. CI runs both.

| File | Covers |
|---|---|
| `test_optimizer.py` | Hand-worked cases, 250 LP comparisons, 60 exhaustive comparisons, tie order, a dense-corridor speed check |
| `test_ingestion.py` | Cleaning, de-duplication, the supplied CSV end to end |
| `test_geocoding.py` | Offline formats, fallback, caching, non-US rejection |
| `test_api.py` | Responses, errors, auth, caching, call budget, map link, **OpenAPI contract** |
| `test_station_backends.py` | Memory and PostGIS give identical plans; 503 without data; root redirect; CORS |
| `test_portability.py` | Runs under an ASCII locale (regression for a real Windows crash) |
| `test_http.py` | Timeouts, retry, upstream errors |
| `frontend/src/test/` | Form, map pins, results, errors, API-key and base-URL handling |

CI gates: ruff, `makemigrations --check`, `spectacular --validate --fail-on-warn`,
`check --deploy`, and at least 90% coverage.

The tests replace the map services with fakes, so they do **not** prove that the
real services are reachable. Section 2 does.

## 2. Live check (needs internet)

```bash
cd backend
python manage.py smoke_test
python manage.py smoke_test --start "Dallas, TX" --finish "Denver, CO"
```

Expect a distance, `1 external call(s)`, a list of stops and a total. A repeat
run reports `0` calls. Also available in GitHub: **Actions > Live smoke test**.

## 3. Swagger UI (best for a demo)

1. Start the API and open <http://127.0.0.1:8000/api/docs/>.
2. Open **POST /api/v1/fuel-plans/**, press **Try it out**, pick an example
   (e.g. New York to Los Angeles) and **Execute**.
3. Show: status 200, `fuel_stops`, `summary.total_cost`, `meta.external_calls`.
   Then Execute again: `external_calls` is now `0`.
4. Copy `map_url` into a new tab for the interactive map.
5. Try an error: start `Paris, France` gives a 422 `outside_usa` in the standard
   error shape.
6. If `API_KEY` is set, press **Authorize** and enter it.

## 4. Postman

1. Import `postman/fuelroute.postman_collection.json`.
2. Set the collection variable `baseUrl` (and `apiKey` if the server has one).
3. Run the requests in order, or run the whole collection (22 assertions).
4. On request 2, open the **Visualize** tab for the map.

| # | Request | Expect |
|---|---|---|
| 1 | Health | 200, station count |
| 2 | New York to Los Angeles | Several stops, one external call |
| 3 | Same again | Zero external calls |
| 4 | Lowest fuel bill | More stops, lower or equal total |
| 5 | With reserve | Never below 5 gallons on arrival |
| 6 | Full tank, short trip | No stops, $0 |
| 7 | Texas stations | Cheapest first |
| 8–10 | Errors | 422, 400, 422 |

Request 10 depends on how the public router treats Hawaii to Texas; either
`no_route` or `no_feasible_fuel_plan` is a correct refusal.

## 5. Web client

1. Click the map twice: Start and Finish fill with town names.
2. Drag the **B** pin; the field updates and the old plan clears.
3. Press the target icon in Start and allow location access (needs `localhost`
   or HTTPS, and a location inside the USA).
4. Press a pin icon in a field, then click elsewhere to replace that end.
5. Click outside the USA: an error appears and no pin stays.
6. Check the browser's network tab: all calls go to the API's own address, none to
   the client's.

## 6. By hand

- Pick one stop and check `gallons × price_per_gallon = cost`.
- Check `total_gallons_purchased` equals `distance_miles / 10` (no reserve, empty
  starting tank).
- Open `map_url` in a private window; it needs no API key.
- CORS: from a page on another origin the browser must refuse the call; from the
  configured client origin it must work.

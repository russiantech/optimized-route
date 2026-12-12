# How AI was used, and how it was kept under control

Short version: AI wrote most of the code quickly. **Trust came from verification
that does not depend on the AI being right**: independent oracles, a real
machine, real data and automated gates. This page describes what actually
happened, including the mistakes.

## 1. Division of labour

| Human (Edet) | AI assistant |
|---|---|
| Chose the goal, constraints and priorities (decoupled API and client, PostGIS and SQLite, Swagger, Vercel, map picking, React + TypeScript + MUI) | Proposed the architecture and wrote code, tests and docs |
| Ran the project on his own Windows machine and reported what broke | Reproduced each failure in a test, then fixed it |
| Rejected what looked wrong (the client served from Django's port) | Restructured to match |
| Is the person who must understand and defend the result | Explained the reasoning and the trade-offs |

## 2. The process

1. **Data first.** The supplied CSV was profiled before any design: 8,151 rows,
   620 Canadian rows to exclude, 905 duplicate station IDs to merge, no
   coordinates. The design (offline geocoding, city-level placement, median price
   per station) follows from those facts, not from assumptions.
2. **Third-party facts were looked up, not recalled**: package versions, Vercel's
   Django support and bundle limit, OSRM and Nominatim usage rules.
3. **Tests before trust.** The optimiser, the one piece of real logic, was checked
   against two independent references (below) before anything was built on it.
4. **Small, readable core.** The optimiser is a single pure Python module of
   about 175 lines with no Django in it, so a person can read all of it.
5. **Assumptions are surfaced, not hidden.** The API response lists its
   assumptions (`meta`), flags estimated prices, and states the city-level
   limitation.

## 3. Controls that make the result trustworthy

| Control | What it protects against |
|---|---|
| **SciPy linear-programming oracle**: 250 random routes where the optimiser's cost must equal the LP's optimum | A wrong or sub-optimal algorithm |
| **Exhaustive search**: 60 cases with a stop penalty, trying every subset of stops | Penalty logic errors the LP cannot express |
| **Hand-worked cases** | Misunderstanding the problem itself |
| **Memory vs PostGIS equivalence test** | The two database strategies drifting apart |
| **OpenAPI contract test**: real responses validated against the generated schema | Docs that lie |
| **ASCII-locale subprocess test** | The Windows-only crash (below) |
| **CI gates**: ruff, migrations check, schema validation, deploy checks, ≥90% coverage (currently 95%) on SQLite *and* PostGIS | Regressions reaching `main` |
| **Pinned dependencies** | Surprise upgrades |
| **Real-browser checks** (Playwright) of the client, Swagger UI and CORS | Things unit tests cannot see |
| **Failing-first**: tests were shown to fail without their fix | Tests that pass for the wrong reason |

## 4. Real defects the process caught

These are worth telling; they show the verification worked.

| Defect | Found by | Fix |
|---|---|---|
| App crashed on Windows reading the place list (`charmap` codec) | **Edet running it on his machine.** Linux tests could not see it | Explicit UTF-8, plus a test that fails under an ASCII locale |
| Missing data produced a misleading 422 "planning error" | Same log | Now a 503 `data_unavailable` |
| A Toronto start passed the US border check | Review of edge cases | Border tolerance tightened (40 → 30 miles) and tested |
| Fuel reserve was not actually bought when starting empty | A replay test (follow the plan, check the tank never dips below reserve) | Top-up added to the first fill |
| Same trip chose different stations on SQLite vs PostGIS (equal prices at the same mile) | The equivalence test | Deterministic tie-break by price then id |
| Client served by Django on port 8000 | Edet's judgement | Full split into `backend/` and `frontend/` |
| PostGIS failed to load in the test environment (server/extension version mismatch) | Running the real database | Upgraded the server; confirmed the app falls back gracefully when PostGIS is missing |

One caution: a test written against a *copy* of the code compares it with itself
and proves nothing. A scale test of that kind was written and then discarded for
this reason; the independent oracles above are the real checks.

## 5. What was not verified

Say this plainly if asked; it is more credible than overclaiming.

- Real OSRM, Nominatim and map tiles were **not reachable** from the build
  sandbox. Tests use fakes, and the figures quoted from local runs (for example
  a New York to Los Angeles plan with six stops) came from a stand-in router.
  **Run `python manage.py smoke_test` for real-road results.**
- The Vercel deployment and the GitHub Actions deploy job were not run.
- No load test. An independent code review was attempted but could not complete.
- Performance: planning a coast-to-coast trip takes about 100 to 300 ms locally
  with offline routing. The optimiser handles 1,500 candidates in under a second,
  but 6,000 in one route take about 19 s, which is why the corridor prefilter
  (a few hundred stations per route) is essential.

## 6. What to say in the interview

An honest statement that holds up:

> "I used an AI assistant heavily for speed, and I treated its output as
> untrusted. The core algorithm is checked against a linear-programming solver and
> exhaustive search, so correctness doesn't depend on me or the AI being right. I
> ran it on my own Windows machine, which caught an encoding bug the Linux tests
> missed, and I turned that into a regression test. I made the architecture calls:
> a separate API and client, PostGIS as an option behind a clean interface, and no
> GDAL so it deploys on Vercel. I can walk through any file."

Be ready for: "Why dynamic programming and not greedy?", "What breaks at 10× load?",
"What does the AI get wrong?", "Why not GeoDjango?" (answers are in
[UNDERSTANDING.md](UNDERSTANDING.md) and [DESIGN.md](DESIGN.md)).

## 7. Prove you own it (do before the interview)

1. Read `backend/planner/domain/optimizer.py` top to bottom and explain the
   "buy just enough or fill the tank" insight in your own words.
2. **Break it on purpose**: change `stop_penalty` handling or the fill rule, run
   `pytest backend/tests/test_optimizer.py`, and watch tests fail. Revert.
3. Run `python manage.py smoke_test` and note the real distance, stops and total.
4. Follow one request through `planner/services/planner.py` using the flow in
   [UNDERSTANDING.md](UNDERSTANDING.md).
5. Open Swagger, run a plan, then run it again and point at `external_calls: 0`.
6. Explain, without notes, why the API and client are separate projects.

## 8. Guidelines worth copying for any AI-assisted project

- Verify with something the AI did not write or cannot fool (oracles, real
  machines, real data).
- Make the AI reproduce a bug in a test before fixing it.
- Keep the critical logic small and pure so a human can read all of it.
- Pin versions; automate the checks; record what was *not* verified.
- Never present results from fakes as real-world results.

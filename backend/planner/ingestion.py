"""Turn the raw price CSV into clean, geocoded station records.

Rules
-----
* Only US states are kept (the file also contains Canadian provinces).
* Rows sharing an OPIS ID describe one truck stop. The file has no date or fuel
  grade to choose between their prices, so the median is used and the min/max
  are kept for transparency.
* Coordinates are the city's, from the offline gazetteer; the CSV has none.
"""

import csv
from collections import defaultdict
from decimal import Decimal, InvalidOperation
from statistics import median
from typing import TextIO

from planner import gazetteer
from planner.domain.us_states import US_STATES

COLUMNS = ("OPIS Truckstop ID", "Truckstop Name", "Address", "City", "State", "Retail Price")
MAX_PLAUSIBLE_PRICE = Decimal("20")


def _clean(value: str | None) -> str:
    return " ".join((value or "").split())


def parse_rows(handle: TextIO) -> tuple[list[dict], dict[str, int]]:
    """Return station field dictionaries and a data-quality report."""
    reader = csv.DictReader(handle)
    if missing := set(COLUMNS) - set(reader.fieldnames or []):
        raise ValueError(f"CSV is missing columns: {', '.join(sorted(missing))}")

    report = dict.fromkeys(
        ["rows", "stations", "duplicate_rows", "non_us_rows", "invalid_rows",
         "unlocated_stations"], 0,
    )
    grouped: dict[int, list[tuple[dict, Decimal]]] = defaultdict(list)
    for raw in reader:
        report["rows"] += 1
        row = {key: _clean(raw[key]) for key in COLUMNS}
        row["State"] = row["State"].upper()
        if row["State"] not in US_STATES:
            report["non_us_rows"] += 1
            continue
        try:
            opis_id = int(row["OPIS Truckstop ID"])
            price = Decimal(row["Retail Price"])
            if not 0 < price < MAX_PLAUSIBLE_PRICE:
                raise ValueError
        except (ValueError, InvalidOperation):
            report["invalid_rows"] += 1
            continue
        grouped[opis_id].append((row, price))

    records = []
    for opis_id, entries in grouped.items():
        report["duplicate_rows"] += len(entries) - 1
        row = max((r for r, _ in entries), key=lambda r: len(r["Truckstop Name"]))
        point = gazetteer.find_city(row["City"], row["State"])
        if point is None:
            report["unlocated_stations"] += 1
            continue
        prices = [p for _, p in entries]
        records.append(
            {
                "opis_id": opis_id,
                "name": row["Truckstop Name"],
                "address": row["Address"],
                "city": row["City"],
                "state": row["State"],
                "price": median(prices).quantize(Decimal("0.00001")),
                "price_min": min(prices),
                "price_max": max(prices),
                "latitude": point[0],
                "longitude": point[1],
            }
        )
    report["stations"] = len(records)
    return records, report

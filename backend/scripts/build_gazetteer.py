"""Build the offline US gazetteer committed under ``data/``.

Run only when refreshing the data (``pip install geonamescache zipcodes``).
Sources: GeoNames (CC BY 4.0) and the ``zipcodes`` package (MIT).

Priority for a (city, state) pair: the median of the ZIP centroids with that
primary city name (matches how addresses are written, and picks the right town
when a state has several of the same name), then the GeoNames city point, then
ZIP "acceptable" city names.
"""

import gzip
import sys
from collections import defaultdict
from pathlib import Path
from statistics import median

import geonamescache
import zipcodes

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from planner.domain.text import normalise_place  # noqa: E402
from planner.domain.us_states import US_STATES  # noqa: E402


def write(name, header, rows):
    with gzip.GzipFile(ROOT / "data" / name, "wb", mtime=0) as raw:
        text = "\n".join(",".join(map(str, row)) for row in [header, *rows]) + "\n"
        raw.write(text.encode())


def main():
    primary, acceptable, zips = defaultdict(list), defaultdict(list), []
    for record in zipcodes.list_all():
        state = record["state"]
        if state not in US_STATES or not record["lat"]:
            continue
        point = (float(record["lat"]), float(record["long"]))
        if point == (0.0, 0.0):
            continue
        city = record["city"].replace(",", " ")
        zips.append((record["zip_code"], state, *point, city))
        primary[(normalise_place(record["city"]), state)].append(point)
        for alias in record.get("acceptable_cities", []):
            acceptable[(normalise_place(alias), state)].append(point)

    places = {}

    def add_zip_places(source):
        for key, points in source.items():
            lat = round(median(p[0] for p in points), 5)
            lon = round(median(p[1] for p in points), 5)
            places.setdefault(key, (lat, lon))

    add_zip_places(primary)

    cache = geonamescache.GeonamesCache(min_city_population=500)
    cities = [c for c in cache.get_cities().values() if c["countrycode"] == "US"]
    for city in sorted(cities, key=lambda c: -c["population"]):
        key = (normalise_place(city["name"]), city["admin1code"])
        places.setdefault(key, (city["latitude"], city["longitude"]))

    add_zip_places(acceptable)

    rows = sorted((n, s, *p) for (n, s), p in places.items() if s in US_STATES and n)
    write("us_places.csv.gz", ["name", "state", "lat", "lon"], rows)
    write("us_zips.csv.gz", ["zip", "state", "lat", "lon", "city"], sorted(zips))
    print(f"places={len(rows)} zips={len(zips)}")


if __name__ == "__main__":
    main()

import io
from decimal import Decimal

import pytest
from django.core.management import call_command

from planner.ingestion import parse_rows
from planner.models import FuelStation

HEADER = "OPIS Truckstop ID,Truckstop Name,Address,City,State,Rack ID,Retail Price\n"
ROWS = (
    '1,PILOT #1,"I-8,  EXIT 1",Gila Bend ,AZ,930,3.00\n'
    "1,PILOT TRAVEL CENTER #1,I-8 EXIT 1,Gila Bend,AZ,930,3.50\n"
    "1,PILOT #1,I-8 EXIT 1,Gila Bend,AZ,930,3.10\n"
    "2,MAPLE STOP,HWY 1,Calgary,AB,1,3.00\n"
    "3,NO SUCH TOWN,HWY 2,Qwxzville,TX,1,3.00\n"
    "4,BAD PRICE,HWY 3,Austin,TX,1,-1\n"
    "5,NOT A NUMBER,HWY 3,Austin,TX,1,abc\n"
)


def test_cleans_filters_deduplicates_and_geocodes():
    records, report = parse_rows(io.StringIO(HEADER + ROWS))
    assert len(records) == 1
    station = records[0]
    assert station["name"] == "PILOT TRAVEL CENTER #1"
    assert station["city"] == "Gila Bend"
    assert station["price"] == Decimal("3.10")  # median, robust to outliers
    assert (station["price_min"], station["price_max"]) == (Decimal("3.00"), Decimal("3.50"))
    assert report == {
        "rows": 7, "stations": 1, "duplicate_rows": 2,
        "non_us_rows": 1, "invalid_rows": 2, "unlocated_stations": 1,
    }


def test_missing_columns_are_rejected():
    with pytest.raises(ValueError, match="Retail Price"):
        parse_rows(io.StringIO("OPIS Truckstop ID,City\n1,x\n"))


@pytest.mark.django_db
def test_supplied_dataset_loads_completely_and_idempotently():
    for _ in range(2):
        call_command("load_fuel_stations", verbosity=0)
    assert FuelStation.objects.count() == 6626
    assert not FuelStation.objects.filter(state__in=["AB", "ON", "QC"]).exists()

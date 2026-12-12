from django.db import models


class FuelStation(models.Model):
    """One truck stop: a cleaned, de-duplicated and geocoded row of the price list."""

    opis_id = models.PositiveIntegerField(unique=True)
    name = models.CharField(max_length=120)
    address = models.CharField(max_length=200)
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=2, db_index=True)
    price = models.DecimalField(
        max_digits=8, decimal_places=5, help_text="USD per gallon (median of source rows)"
    )
    price_min = models.DecimalField(max_digits=8, decimal_places=5)
    price_max = models.DecimalField(max_digits=8, decimal_places=5)
    latitude = models.FloatField(help_text="City-level precision")
    longitude = models.FloatField(help_text="City-level precision")

    class Meta:
        ordering = ["state", "city", "name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.city}, {self.state})"

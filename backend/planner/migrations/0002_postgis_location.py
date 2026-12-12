"""Add a PostGIS point and spatial index on PostgreSQL. Does nothing elsewhere.

The column is a *generated* column, so it can never disagree with latitude and
longitude, and the importer needs no PostGIS-specific code. It is not part of the
Django model, which keeps the app free of GeoDjango and GDAL.

If the extension cannot be created (not installed, or no privilege), the
migration succeeds and the app falls back to the in-memory lookup.
"""

import logging

from django.db import DatabaseError, migrations, transaction

logger = logging.getLogger(__name__)

ADD = [
    "CREATE EXTENSION IF NOT EXISTS postgis",
    """
    ALTER TABLE planner_fuelstation ADD COLUMN IF NOT EXISTS location geography(Point, 4326)
    GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography) STORED
    """,
    "CREATE INDEX IF NOT EXISTS planner_fuelstation_location_gist "
    "ON planner_fuelstation USING GIST (location)",
]


def add_location(apps, schema_editor):
    connection = schema_editor.connection
    if connection.vendor != "postgresql":
        return
    try:
        with transaction.atomic(using=connection.alias), connection.cursor() as cursor:
            for statement in ADD:
                cursor.execute(statement)
    except DatabaseError as error:
        logger.warning("PostGIS unavailable, using the in-memory station lookup: %s", error)


def remove_location(apps, schema_editor):
    if schema_editor.connection.vendor == "postgresql":
        schema_editor.execute("DROP INDEX IF EXISTS planner_fuelstation_location_gist")
        schema_editor.execute("ALTER TABLE planner_fuelstation DROP COLUMN IF EXISTS location")


class Migration(migrations.Migration):
    dependencies = [("planner", "0001_initial")]
    operations = [migrations.RunPython(add_location, remove_location)]

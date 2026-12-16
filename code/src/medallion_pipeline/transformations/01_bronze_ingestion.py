"""Bronze layer: ingests the landing zone files into Delta tables.

Auto Loader reads each new file of the landing zone once and appends its records,
so every table keeps all the deliveries as they arrived. Auto Loader stores every
JSON field as a string; silver casts them to the types declared in `schemas.py`.
"""


###############################################################################
# Imports
###############################################################################

from pathlib import Path

import pyspark.pipelines as dp
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, current_timestamp

from settings import (
    BRONZE_CUSTOMERS_TABLE,
    BRONZE_LABELS_TABLE,
    BRONZE_TRANSACTIONS_TABLE,
)


###############################################################################
# Configuration
###############################################################################

# Set per target in the bundle (`configuration` of the pipeline resource), so the
# same code reads the landing zone of the environment it is deployed to.
# It must be a volume path: `Path` would turn the `//` of a URI such as
# `s3://bucket` into `/`.
LANDING_ZONE_PATH = Path(spark.conf.get("medallion_pipeline.landing_zone_path"))

CUSTOMERS_PATH = LANDING_ZONE_PATH / "master" / "customers"
TRANSACTIONS_PATH = LANDING_ZONE_PATH / "events" / "transactions"
LABELS_PATH = LANDING_ZONE_PATH / "events" / "labels"


###############################################################################
# Ingestion
###############################################################################


def _read_landing_zone(path: Path) -> DataFrame:
    """Reads the new JSON Lines files of a landing zone folder with Auto Loader.

    Adds the ingestion time and the source file of every record, for lineage.
    """
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        .load(str(path))
        .withColumn("ingestion_timestamp", current_timestamp())
        .withColumn("source_file", col("_metadata.file_path"))
    )


###############################################################################
# Tables
###############################################################################

CUSTOMERS_COMMENT = (
    "Bronze layer. Raw customer master data: an initial load of every customer "
    "followed by files with only the customers created or updated since the "
    "previous one. Fields are kept as strings, with `ingestion_timestamp` and "
    "`source_file` for lineage."
)


@dp.table(name=BRONZE_CUSTOMERS_TABLE, comment=CUSTOMERS_COMMENT)
def bronze_customers() -> DataFrame:
    """Appends the records of each new customer file."""
    return _read_landing_zone(CUSTOMERS_PATH)


TRANSACTIONS_COMMENT = (
    "Bronze layer. Raw credit card transactions, append-only. Fields are kept as "
    "strings, with `ingestion_timestamp` and `source_file` for lineage."
)


@dp.table(name=BRONZE_TRANSACTIONS_TABLE, comment=TRANSACTIONS_COMMENT)
def bronze_transactions() -> DataFrame:
    """Appends the records of each new transaction file."""
    return _read_landing_zone(TRANSACTIONS_PATH)


LABELS_COMMENT = (
    "Bronze layer. Raw fraud labels, which arrive after their transaction once "
    "its fraud status is confirmed, append-only. Fields are kept as strings, with "
    "`ingestion_timestamp` and `source_file` for lineage."
)


@dp.table(name=BRONZE_LABELS_TABLE, comment=LABELS_COMMENT)
def bronze_labels() -> DataFrame:
    """Appends the records of each new fraud label file."""
    return _read_landing_zone(LABELS_PATH)

"""
The purpose of this script is to establish the first layer of our data
architecture (medallion architecture) known as the bronze layer.
It handles the ingestion of raw files from the landing zone into managed
Delta tables using Databricks Lakeflow Declarative Pipelines.

It ingests customer master data and events (transactions and labels)
incrementally with Auto Loader: each file that lands is appended once.
"""


###############################################################################
# Imports
###############################################################################

# Declarative pipelines
import pyspark.pipelines as dp

# Functions for metadata
from pyspark.sql.functions import col, current_timestamp


###############################################################################
# Configuration variables and constants
###############################################################################

# Set per target in the bundle (`configuration` of the pipeline resource), so the
# same code reads the landing zone of the environment it is deployed to.
landing_zone_path = spark.conf.get("medallion_pipeline.landing_zone_path")


###############################################################################
# Customer ingestion (streaming)
###############################################################################

customers_table_name = "bronze_customers"
customers_comment = """
This managed table stores the raw customer master data within the bronze
layer. It is fed by a streaming pipeline (Auto Loader) with an initial load of
every customer and then with files holding only the customers created or
updated since the previous one. Every row keeps the original CSV fields as
strings and includes technical audit metadata (`ingestion_timestamp`,
`source_file`) for data lineage.
"""

path_context = f"{landing_zone_path}/context"


@dp.table(name=customers_table_name, comment=customers_comment)
def bronze_customers_flow():
    """
    Reads the customer files using Auto Loader (`cloudFiles`).

    Each CSV file is ingested once, as it arrives.
    """
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "csv")
        .option("header", "true")
        # Auto Loader stores every CSV field as a string; silver casts them to the
        # types declared in `schemas.py`.
        .load(path_context)
        .withColumn("ingestion_timestamp", current_timestamp())
        .withColumn("source_file", col("_metadata.file_path"))
    )


###############################################################################
# Events ingestion: transactions (streaming)
###############################################################################

tx_table_name = "bronze_transactions"
tx_comment = """
This managed table acts as the historical and real-time repository for raw
financial events within the bronze layer. It is continuously fed by
a streaming pipeline (Auto Loader), capturing every credit card transaction
in an append-only format. It preserves the original JSON schema and includes
technical audit metadata (`ingestion_timestamp`, `source_file`) to ensure data
lineage and traceability.
"""

path_events_tx = f"{landing_zone_path}/events/transactions"


# The decorator automatically infers that this is a streaming table.
# It instructs the engine to continuously append new records read by
# Auto Loader to the end of the table, without modifying or overwriting
# any existing data.
@dp.table(name=tx_table_name, comment=tx_comment)
def bronze_tx_flow():
    """
    Reads the transaction stream using Auto Loader (`cloudFiles`).

    It acts as a continuous sensor to ingest new JSON files as they
    arrive.
    """
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        # Auto Loader stores every JSON field as a string; silver casts them to the
        # types declared in `schemas.py`.
        .load(path_events_tx)
        .withColumn("ingestion_timestamp", current_timestamp())
        .withColumn("source_file", col("_metadata.file_path"))
    )


###############################################################################
# Events ingestion: fraud labels (streaming)
###############################################################################

labels_table_name = "bronze_labels"
labels_comment = """
This managed bronze layer table captures the delayed feedback (labels)
regarding the legitimacy of the operations. It is asynchronously fed by a
streaming pipeline (Auto Loader) as the fraud status of a purchase is
confirmed. It maintains the original raw format and includes lineage metadata,
setting the stage for an exact `JOIN` with `bronze_transactions` in downstream
layers.
"""

path_events_labels = f"{landing_zone_path}/events/labels"


@dp.table(name=labels_table_name, comment=labels_comment)
def bronze_labels_flow():
    """
    Reads the delayed fraud labels stream using Auto Loader (`cloudFiles`).

    Continuously ingests new feedback JSON files from the landing zone.
    """
    return (
        spark.readStream.format("cloudFiles")
        .option("cloudFiles.format", "json")
        .load(path_events_labels)
        .withColumn("ingestion_timestamp", current_timestamp())
        .withColumn("source_file", col("_metadata.file_path"))
    )

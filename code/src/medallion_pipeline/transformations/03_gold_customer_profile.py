"""Gold layer: customer profile feature table, one row per customer version.

Each row is the state of a customer from its `customer_updated_at` on, so an AS OF
join on the transaction time picks the version that was valid then, including a
closure.
"""


###############################################################################
# Imports
###############################################################################

import pyspark.pipelines as dp
from pyspark.sql import DataFrame
from pyspark.sql.functions import col, when

from schemas import CUSTOMER_SCHEMA
from settings import (
    ADULT_MIN_AGE,
    GOLD_CUSTOMER_PROFILE_TABLE,
    INCOME_BRACKETS_BY_GROUP,
    SENIOR_MIN_AGE,
    SILVER_CUSTOMERS_HISTORY_TABLE,
)


###############################################################################
# Customer profile
###############################################################################

# Every contract column is a profile column, so a new field reaches gold without
# editing this file, except the closure time, which `is_customer_closed` replaces.
PROFILE_CONTRACT_COLUMNS = [
    column for column in CUSTOMER_SCHEMA if column != "customer_closed_at"
]

# The primary key makes this a feature table in Unity Catalog, with no
# registration call. TIMESERIES marks the time column of the AS OF join: a
# transaction gets the latest version updated at or before it. `customer_updated_at`
# is the start of the version, since AUTO CDC sequences the history by it.
PROFILE_SCHEMA = """
    customer_id STRING NOT NULL,
    customer_updated_at TIMESTAMP NOT NULL
        COMMENT 'Start of this version of the customer profile',
    age INT,
    gender STRING,
    income_bracket STRING,
    country STRING,
    state_region STRING,
    city_tier INT,
    occupation STRING,
    customer_segment STRING,
    card_type STRING,
    credit_score INT,
    join_date DATE,
    num_cards_issued INT,
    two_fa_enabled BOOLEAN,
    paperless_billing BOOLEAN,
    email_verified BOOLEAN,
    phone_verified BOOLEAN,
    preferred_channel STRING,
    loyalty_points_balance INT,
    is_customer_closed BOOLEAN NOT NULL
        COMMENT 'Whether the customer was closed in this version',
    age_group STRING COMMENT 'Age group: young, adult or senior; null without age',
    income_group STRING
        COMMENT 'Income group: low, medium or high; null without income bracket',
    CONSTRAINT gold_customer_profile_pk
        PRIMARY KEY (customer_id, customer_updated_at TIMESERIES)
"""

PROFILE_COMMENT = (
    "Gold layer. Feature table with every version of each customer profile, "
    "valid from `customer_updated_at`, and the derived `is_customer_closed`, "
    "`age_group` and `income_group`. Source: `silver_customers_history`."
)


# A materialized view, because AUTO CDC updates its target in place when it
# closes a version, and a streaming read only accepts appends.
@dp.materialized_view(
    name=GOLD_CUSTOMER_PROFILE_TABLE,
    comment=PROFILE_COMMENT,
    schema=PROFILE_SCHEMA,
    cluster_by_auto=True,
    cluster_by=["customer_id", "customer_updated_at"],
)
def gold_customer_profile() -> DataFrame:
    """Projects the customer versions and derives the grouped features.

    A closure is a version with `customer_closed_at` set, so a transaction after
    it gets a closed profile. The groups have no default branch: a missing age
    or income stays null, for the training imputation, instead of becoming a
    group.
    """
    return spark.read.table(SILVER_CUSTOMERS_HISTORY_TABLE).select(
        *PROFILE_CONTRACT_COLUMNS,
        col("customer_closed_at").isNotNull().alias("is_customer_closed"),
        when(col("age") < ADULT_MIN_AGE, "young")
        .when(col("age") < SENIOR_MIN_AGE, "adult")
        .when(col("age").isNotNull(), "senior")
        .alias("age_group"),
        when(col("income_bracket").isin(INCOME_BRACKETS_BY_GROUP["low"]), "low")
        .when(col("income_bracket").isin(INCOME_BRACKETS_BY_GROUP["medium"]), "medium")
        .when(col("income_bracket").isin(INCOME_BRACKETS_BY_GROUP["high"]), "high")
        .alias("income_group"),
    )

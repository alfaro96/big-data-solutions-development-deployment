"""Point-in-time lookups that join the gold feature tables to a transaction spine."""

from databricks.feature_engineering import FeatureLookup

from columns import TIMESTAMP_COLUMN


# Key that the spine shares with the primary key of every feature table.
LOOKUP_KEY = "customer_id"


def build_feature_lookups(feature_tables: list[str]) -> list[FeatureLookup]:
    """Returns the point-in-time lookup of each feature table, with all its columns.

    Each spine row gets, from every table, the latest record of its customer as of
    its `TIMESTAMP_COLUMN`, so no row sees information from its future. Without
    `feature_names`, a lookup adds every column but the primary key: a new gold
    feature reaches every process that builds its features with these lookups,
    and the preprocessing of the model decides which columns it reads.
    """
    return [
        FeatureLookup(
            table_name=table,
            lookup_key=LOOKUP_KEY,
            timestamp_lookup_key=TIMESTAMP_COLUMN,
        )
        for table in feature_tables
    ]

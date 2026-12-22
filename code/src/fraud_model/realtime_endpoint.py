"""State and requests of the serving endpoint of the real-time model."""

import json
from typing import TYPE_CHECKING

import pandas as pd


if TYPE_CHECKING:
    from databricks.sdk.service.serving import ServingEndpointDetailed


def serves_version(
    endpoint: "ServingEndpointDetailed", model_name: str, version: str
) -> bool:
    """Tells whether `endpoint` is ready and serves only that version of the model."""
    if endpoint.config is None or endpoint.state.ready.value != "READY":
        return False
    served = [
        (entity.entity_name, entity.entity_version)
        for entity in endpoint.config.served_entities or []
    ]
    return served == [(model_name, version)]


def build_request(transactions: pd.DataFrame) -> dict[str, list]:
    """Returns the columns and the rows of `transactions` as JSON values.

    It is the content of the `dataframe_split` field of a request, with the
    dates in ISO 8601 and the missing values as nulls.
    """
    return json.loads(
        transactions.to_json(
            orient="split", index=False, date_format="iso", double_precision=15
        )
    )

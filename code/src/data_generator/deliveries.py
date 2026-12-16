"""Deliveries of the source system to the landing zone, as the contract sets.

Records reach the landing zone some time after the source records them, in
hourly deliveries with one file per entity. As real sources do, some arrive
late, a few are delivered twice and a few break the contract, so that silver
has duplicates to drop and records to quarantine. Every such decision depends
only on the record, so a record is delivered the same way in every run.
"""

import hashlib
import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from source_system import (
    INITIAL_LOAD_AT,
    LABEL_MAX_DELAY,
    MAX_EPISODE_LENGTH,
    SimulationConfig,
    build_customers,
    build_merchants,
    generate_transactions,
)


###############################################################################
# Parameters
###############################################################################


@dataclass(frozen=True)
class DeliveryConfig:
    """When the source delivers and how faithfully."""

    # The first delivery holds the whole history up to this instant.
    initial_load_at: datetime = INITIAL_LOAD_AT
    interval: timedelta = timedelta(hours=1)
    # Share of records delivered twice and share that breaks the contract.
    redelivery_rate: float = 0.001
    invalid_rate: float = 0.0005


# Maximum time from a record to its delivery (data contract). Arrival times
# stay one delivery interval below it, because a record waits in the source
# until the next delivery.
TRANSACTIONS_MAX_LATENESS = timedelta(days=1)
LABELS_MAX_LATENESS = timedelta(days=1)
REDELIVERY_MAX_DELAY = timedelta(days=1)

# Landing zone folder of each entity (data contract).
ENTITY_FOLDERS = {
    "customers": Path("master") / "customers",
    "transactions": Path("events") / "transactions",
    "labels": Path("events") / "labels",
}

TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


@dataclass(frozen=True)
class DeliveredRecord:
    """A record, serialized as the source writes it, and its delivery."""

    delivered_at: datetime
    entity: str
    line: str


###############################################################################
# Record handling
###############################################################################


def _uniform(*key: object) -> float:
    """Returns a number in [0, 1) that depends only on `key`."""
    digest = hashlib.blake2b(":".join(map(str, key)).encode(), digest_size=8)
    return int.from_bytes(digest.digest(), "big") / 2**64


def _lateness(maximum: timedelta, interval: timedelta, *key: object) -> timedelta:
    """Draws how long a record takes to reach the landing zone.

    Most records arrive within minutes; a few are held back for hours by
    retries in the source.
    """
    limit = maximum - interval
    if _uniform("late", *key) < 0.97:
        minutes = -2.0 * math.log(1.0 - _uniform("minutes", *key))
        return min(timedelta(minutes=minutes), limit)
    return timedelta(hours=1) + (limit - timedelta(hours=1)) * _uniform("hours", *key)


def _serialize(fields: dict) -> dict:
    """Writes the values as the contract sets: ISO 8601 in UTC, JSON booleans."""
    values = {}
    for name, value in fields.items():
        if isinstance(value, datetime):
            value = value.astimezone(UTC).strftime(TIMESTAMP_FORMAT)
        elif isinstance(value, date):
            value = value.isoformat()
        values[name] = value
    return values


def _local_format(timestamp: str) -> str:
    """Rewrites a contract timestamp in a local day-first format."""
    instant = datetime.strptime(timestamp, TIMESTAMP_FORMAT)
    return instant.strftime("%d/%m/%Y %H:%M:%S")


# Ways in which a record can break the contract, as seen in real sources:
# values out of range or domain, wrong formats and missing required fields.
CONTRACT_BREACHES = {
    "customers": [
        lambda values: values | {"age": 150},
        lambda values: values | {"gender": "male"},
        lambda values: values | {"credit_score": 920},
        lambda values: values | {"income_bracket": "50-75k"},
        lambda values: values | {"join_date": None},
    ],
    "transactions": [
        lambda values: values | {"amount": -abs(values["amount"])},
        lambda values: values | {"amount": str(values["amount"]).replace(".", ",")},
        lambda values: values | {"currency": values["currency"].lower()},
        lambda values: values | {"mcc_code": values["mcc_code"][:3]},
        lambda values: values | {"three_ds_result": "FAILED"},
        lambda values: {k: v for k, v in values.items() if k != "merchant_id"},
        lambda values: values | {"cross_border": True, "merchant_country": None},
        lambda values: (
            values | {"transaction_at": _local_format(values["transaction_at"])}
        ),
    ],
    "labels": [
        lambda values: values | {"is_fraud": None},
        lambda values: {k: v for k, v in values.items() if k != "label_available_at"},
    ],
}


def _deliver(
    config: DeliveryConfig, entity: str, key: str, fields: dict, arrival: datetime
) -> Iterator[tuple[datetime, str, str]]:
    """Yields the arrivals of a record: the original and, maybe, a retry."""
    values = _serialize(fields)
    if _uniform("invalid", entity, key) < config.invalid_rate:
        breaches = CONTRACT_BREACHES[entity]
        breach = breaches[int(_uniform("breach", entity, key) * len(breaches))]
        values = breach(values)
    line = json.dumps(values, ensure_ascii=False)
    yield arrival, entity, line
    if _uniform("redelivery", entity, key) < config.redelivery_rate:
        delay = (REDELIVERY_MAX_DELAY - config.interval) * _uniform("retry", key)
        yield arrival + delay, entity, line


def _delivery_time(config: DeliveryConfig, arrival: datetime) -> datetime:
    """Returns the first delivery at or after `arrival`."""
    if arrival <= config.initial_load_at:
        return config.initial_load_at
    intervals = math.ceil((arrival - config.initial_load_at) / config.interval)
    return config.initial_load_at + intervals * config.interval


###############################################################################
# Deliveries
###############################################################################


def pending_records(
    simulation: SimulationConfig,
    config: DeliveryConfig,
    delivered_until: datetime | None,
    until: datetime,
) -> Iterator[DeliveredRecord]:
    """Yields the records of the deliveries after `delivered_until` up to `until`.

    With `delivered_until` set to `None` the first delivery is the initial
    load. Labels and retries can arrive weeks after their transaction, so the
    transactions are generated again from far enough back; those delivered
    before are skipped.
    """
    if delivered_until is None:
        first_day = simulation.history_start
    else:
        lookback = (
            LABEL_MAX_DELAY
            + LABELS_MAX_LATENESS
            + MAX_EPISODE_LENGTH
            + REDELIVERY_MAX_DELAY
        )
        first_day = max(simulation.history_start, delivered_until - lookback)
        first_day = first_day.replace(hour=0, minute=0, second=0, microsecond=0)

    def in_range(arrival: datetime) -> datetime | None:
        delivered_at = _delivery_time(config, arrival)
        if delivered_until is not None and delivered_at <= delivered_until:
            return None
        return delivered_at if delivered_at <= until else None

    def records(entity, key, fields, arrival) -> Iterator[DeliveredRecord]:
        for instant, name, line in _deliver(config, entity, key, fields, arrival):
            delivered_at = in_range(instant)
            if delivered_at is not None:
                yield DeliveredRecord(delivered_at, name, line)

    # The transactions of a day depend on every customer who joins that day
    # and on the accounts closed during its fraud episodes, so the customers
    # are built beyond `until`; their versions are still delivered by time.
    last_day = until.replace(hour=0, minute=0, second=0, microsecond=0)
    horizon = last_day + timedelta(days=1) + MAX_EPISODE_LENGTH
    merchants = build_merchants(simulation)
    customers = build_customers(simulation, merchants, horizon)

    # A customer version is delivered with the first delivery after it is
    # recorded, so it is never delivered after the customer's transactions.
    for customer in customers:
        for version in customer.versions:
            updated_at = version.fields["customer_updated_at"]
            if updated_at >= simulation.end:
                break
            key = f"{customer.customer_id}:{updated_at:%Y%m%d%H%M%S}"
            yield from records("customers", key, version.fields, updated_at)

    day = first_day
    while day <= last_day:
        for record in generate_transactions(simulation, customers, merchants, day):
            transaction = record.transaction
            key = transaction["transaction_id"]
            arrival = transaction["transaction_at"] + _lateness(
                TRANSACTIONS_MAX_LATENESS, config.interval, "transaction", key
            )
            yield from records("transactions", key, transaction, arrival)
            if record.label is not None:
                # A label is never delivered before its transaction.
                label_arrival = record.label["label_available_at"] + _lateness(
                    LABELS_MAX_LATENESS, config.interval, "label", key
                )
                yield from records(
                    "labels", key, record.label, max(label_arrival, arrival)
                )
        day += timedelta(days=1)


def final_delivery(simulation: SimulationConfig, config: DeliveryConfig) -> datetime:
    """Returns the last delivery: the one with the last labels and retries."""
    last_arrival = (
        simulation.end + LABEL_MAX_DELAY + LABELS_MAX_LATENESS + REDELIVERY_MAX_DELAY
    )
    return _delivery_time(config, last_arrival)


def batch_file_name(delivered_at: datetime) -> str:
    """Returns the name of a delivery file (data contract)."""
    return f"batch_{delivered_at:%Y%m%dT%H%M%SZ}.jsonl"


def batch_folder(entity: str, delivered_at: datetime) -> Path:
    """Returns the folder of a delivery file, relative to the landing zone."""
    return (
        ENTITY_FOLDERS[entity]
        / f"{delivered_at:%Y}"
        / f"{delivered_at:%m}"
        / f"{delivered_at:%d}"
    )

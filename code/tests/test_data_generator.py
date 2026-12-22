"""Tests of the data generator against the landing zone data contract."""

import json
import os
import re
from datetime import datetime, timedelta

import pytest

import settings
from deliveries import (
    ENTITY_FOLDERS,
    LABELS_MAX_LATENESS,
    REDELIVERY_MAX_DELAY,
    TRANSACTIONS_MAX_LATENESS,
    DeliveryConfig,
)
from generate_data import deliver
from quality_rules import get_rules
from schemas import CUSTOMER_SCHEMA, LABEL_SCHEMA, TRANSACTION_SCHEMA
from source_system import INITIAL_LOAD_AT, LABEL_MAX_DELAY, SimulationConfig


# A small issuer with two months of history, long enough for legitimate
# transactions to be confirmed, so that each test generates a few thousand records.
SIMULATION = SimulationConfig(
    history_start=INITIAL_LOAD_AT - timedelta(days=61),
    initial_customers=80,
    merchants_per_country=40,
    daily_compromise_probability=0.01,
)
FAITHFUL = DeliveryConfig(redelivery_rate=0.0, invalid_rate=0.0)

SCHEMAS = {
    "customers": CUSTOMER_SCHEMA,
    "transactions": TRANSACTION_SCHEMA,
    "labels": LABEL_SCHEMA,
}
TIMESTAMP_FORMAT = "%Y-%m-%dT%H:%M:%SZ"


def _read(landing_zone):
    """Returns the delivered records of each entity with their delivery."""
    records = {}
    for entity, folder in ENTITY_FOLDERS.items():
        records[entity] = [
            (datetime.strptime(path.stem[6:], "%Y%m%dT%H%M%SZ"), json.loads(line))
            for path in sorted((landing_zone / folder).rglob("batch_*.jsonl"))
            for line in path.read_text().splitlines()
        ]
    return records


def _timestamp(value):
    return datetime.strptime(value, TIMESTAMP_FORMAT)


@pytest.fixture(scope="module")
def faithful_records(tmp_path_factory):
    landing_zone = tmp_path_factory.mktemp("landing_zone")
    deliver(landing_zone, 0, SIMULATION, FAITHFUL)
    deliver(landing_zone, 48, SIMULATION, FAITHFUL)
    return _read(landing_zone)


@pytest.mark.parametrize("entity", SCHEMAS)
def test_records_have_exactly_the_contract_fields(faithful_records, entity):
    assert faithful_records[entity]
    for _, record in faithful_records[entity]:
        assert record.keys() == SCHEMAS[entity].keys()


@pytest.mark.parametrize(
    ("entity", "field"),
    [
        ("customers", "gender"),
        ("customers", "income_bracket"),
        ("customers", "city_tier"),
        ("customers", "customer_segment"),
        ("customers", "card_type"),
        ("customers", "preferred_channel"),
        ("transactions", "mcc_category"),
        ("transactions", "payment_method"),
        ("transactions", "device_type"),
        ("transactions", "three_ds_result"),
    ],
)
def test_values_belong_to_the_contract_domains(faithful_records, entity, field):
    rule = get_rules(entity)[f"valid_{field}"]
    domain = set(re.findall(r"'([^']*)'", rule)) or set(
        map(int, re.findall(r"\d+", rule.split(" IN ")[1]))
    )
    values = {record[field] for _, record in faithful_records[entity]}
    assert values - {None} <= domain


def test_transactions_arrive_within_a_day_and_after_their_customer(faithful_records):
    first_delivery = {}
    for delivered_at, customer in faithful_records["customers"]:
        customer_id = customer["customer_id"]
        first_delivery.setdefault(customer_id, delivered_at)
    initial_load_at = FAITHFUL.initial_load_at.replace(tzinfo=None)
    for delivered_at, transaction in faithful_records["transactions"]:
        assert first_delivery[transaction["customer_id"]] <= delivered_at
        if delivered_at > initial_load_at:
            lateness = delivered_at - _timestamp(transaction["transaction_at"])
            assert timedelta(0) <= lateness <= timedelta(days=1)


def test_labels_follow_their_transaction(faithful_records):
    transactions = {
        transaction["transaction_id"]: (delivered_at, transaction)
        for delivered_at, transaction in faithful_records["transactions"]
    }
    for delivered_at, label in faithful_records["labels"]:
        transaction_delivered_at, transaction = transactions[label["transaction_id"]]
        transaction_at = _timestamp(transaction["transaction_at"])
        available_at = _timestamp(label["label_available_at"])
        assert transaction_at < available_at <= transaction_at + LABEL_MAX_DELAY
        assert transaction_delivered_at <= delivered_at


def test_some_transactions_are_fraud(faithful_records):
    labels = [label["is_fraud"] for _, label in faithful_records["labels"]]
    assert True in labels and False in labels


def test_deliveries_do_not_depend_on_how_the_runs_are_split(tmp_path):
    """A run of 12 hours delivers the same files as three runs of 4."""
    config = DeliveryConfig(redelivery_rate=0.05, invalid_rate=0.05)
    in_one_run, in_three_runs = tmp_path / "one", tmp_path / "three"
    deliver(in_one_run, 12, SIMULATION, config)
    deliver(in_three_runs, 4, SIMULATION, config)
    deliver(in_three_runs, 4, SIMULATION, config)
    deliver(in_three_runs, 4, SIMULATION, config)

    def files(landing_zone):
        return {
            path.relative_to(landing_zone): path.read_bytes()
            for path in landing_zone.rglob("*")
            if path.is_file()
        }

    assert files(in_one_run) == files(in_three_runs)


@pytest.mark.parametrize("files_moved", [1, 2, 4])
def test_an_interrupted_run_is_completed_by_the_next_one(
    tmp_path, monkeypatch, files_moved
):
    # The first file of a run is of customers, so each case stops the publication
    # at a different point: within the initial load or within a later delivery.
    expected, interrupted = tmp_path / "expected", tmp_path / "interrupted"
    deliver(expected, 2, SIMULATION, FAITHFUL)
    replace = os.replace
    moves = iter(range(files_moved))

    def replace_until_interrupted(source, target):
        if next(moves, None) is None:
            raise OSError("volume not available")
        replace(source, target)

    with monkeypatch.context() as patch:
        patch.setattr("generate_data.os.replace", replace_until_interrupted)
        with pytest.raises(OSError, match="volume not available"):
            deliver(interrupted, 2, SIMULATION, FAITHFUL)
    published = {path: path.stat().st_mtime_ns for path in interrupted.rglob("*.jsonl")}
    assert len(published) == files_moved

    deliver(interrupted, 2, SIMULATION, FAITHFUL)

    assert all(path.stat().st_mtime_ns == at for path, at in published.items())
    assert not list((interrupted / "_staging").iterdir())
    for path in expected.rglob("*.jsonl"):
        completed = interrupted / path.relative_to(expected)
        assert completed.read_text() == path.read_text()


def test_contract_delays_match_the_pipeline():
    assert timedelta(days=settings.LABEL_MAX_DELAY_DAYS) == LABEL_MAX_DELAY
    assert (
        timedelta(days=settings.TRANSACTIONS_MAX_LATENESS_DAYS)
        == TRANSACTIONS_MAX_LATENESS
    )
    assert timedelta(days=settings.LABELS_MAX_LATENESS_DAYS) == LABELS_MAX_LATENESS
    assert timedelta(days=settings.REDELIVERY_MAX_DELAY_DAYS) == REDELIVERY_MAX_DELAY


def test_nothing_is_delivered_after_the_simulation_ends(tmp_path):
    simulation = SimulationConfig(
        history_start=INITIAL_LOAD_AT - timedelta(days=2),
        end=INITIAL_LOAD_AT + timedelta(days=1),
        initial_customers=20,
        merchants_per_country=40,
    )
    deliver(tmp_path, 24 * 90, simulation, FAITHFUL)
    records = _read(tmp_path)
    end = simulation.end.replace(tzinfo=None)

    assert all(
        _timestamp(transaction["transaction_at"]) < end
        for _, transaction in records["transactions"]
    )
    assert not deliver(tmp_path, 24, simulation, FAITHFUL)

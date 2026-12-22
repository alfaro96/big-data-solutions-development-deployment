"""Delivers the data of the simulated source system to the landing zone.

Each run continues from the last delivery found in the landing zone. On an
empty landing zone it first writes the initial load, with the whole history;
then it writes `--hours` hourly deliveries, as the source would, so running it
again later moves the simulated time forward.

Example, from `code/src/data_generator/`:

    python generate_data.py --landing-zone-path /tmp/landing_zone --hours 24
"""

import argparse
import logging
import os
import re
import shutil
import uuid
from collections import Counter, defaultdict
from collections.abc import Iterable
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path
from typing import TextIO

from deliveries import (
    ENTITY_FOLDERS,
    DeliveredRecord,
    DeliveryConfig,
    batch_file_name,
    batch_folder,
    final_delivery,
    pending_records,
)
from source_system import SimulationConfig


logger = logging.getLogger(__name__)

# Folder of the files being written, which the pipeline does not read.
STAGING_FOLDER = "_staging"

BATCH_FILE = re.compile(r"batch_(\d{8}T\d{6}Z)\.jsonl")

# Within a delivery, customers are written first and labels last, so a reader
# never finds a record whose customer or transaction is still to come.
ENTITY_ORDER = ["customers", "transactions", "labels"]


def find_last_delivery(landing_zone: Path) -> datetime | None:
    """Returns the instant of the last complete delivery, if any.

    Only the files of the last entity count, because they are published when the
    rest of their delivery already is: a delivery that a run left half published
    is delivered again.
    """
    latest = None
    for _, _, file_names in os.walk(landing_zone / ENTITY_FOLDERS[ENTITY_ORDER[-1]]):
        for file_name in file_names:
            match = BATCH_FILE.fullmatch(file_name)
            if match:
                instant = datetime.strptime(match[1], "%Y%m%dT%H%M%SZ")
                instant = instant.replace(tzinfo=UTC)
                latest = instant if latest is None else max(latest, instant)
    return latest


class DeliveryWriter:
    """Writes the delivery files, each one complete or not at all.

    A file is written in a staging folder of this run, outside the folders the
    pipeline reads, and moved to its place once complete, so the pipeline never
    reads a delivery while it is being written. The initial load, which holds the
    whole history, is streamed to disk; later deliveries are small and are kept in
    memory until they are written. `close` must always be called, also after an
    error, to remove the staging folder.
    """

    def __init__(self, landing_zone: Path, initial_load_at: datetime) -> None:
        """Prepares the writer of the deliveries into `landing_zone`."""
        self._landing_zone = landing_zone
        self._staging = landing_zone / STAGING_FOLDER / uuid.uuid4().hex
        self._staging.mkdir(parents=True)
        self._initial_load_at = initial_load_at
        self._streams: dict[str, TextIO] = {}
        self._buffers: dict[tuple[datetime, str], list[str]] = defaultdict(list)
        self.counts: Counter[tuple[datetime, str]] = Counter()

    def _paths(self, delivered_at: datetime, entity: str) -> tuple[Path, Path]:
        name = batch_file_name(delivered_at)
        staged = self._staging / f"{entity}_{name}"
        return staged, self._landing_zone / batch_folder(entity, delivered_at) / name

    def open_delivery(self, delivered_at: datetime) -> None:
        """Registers a delivery, so its files are written even if empty."""
        for entity in ENTITY_ORDER:
            self.counts[delivered_at, entity] += 0

    def add(self, record: DeliveredRecord) -> None:
        """Adds a record to its delivery file."""
        key = (record.delivered_at, record.entity)
        self.counts[key] += 1
        if record.delivered_at != self._initial_load_at:
            self._buffers[key].append(record.line)
            return
        stream = self._streams.get(record.entity)
        if stream is None:
            staged, _ = self._paths(record.delivered_at, record.entity)
            stream = self._streams[record.entity] = staged.open("w", encoding="utf-8")
        stream.write(record.line + "\n")

    def publish(self) -> None:
        """Writes the pending files and moves every delivery to its place in order.

        A file already in its place, from a run that did not finish, is kept:
        published files never change, and this run would write the same records.
        """
        for stream in self._streams.values():
            stream.close()
        for delivered_at, entity in self.counts:
            if delivered_at == self._initial_load_at and entity in self._streams:
                continue
            staged, _ = self._paths(delivered_at, entity)
            lines = self._buffers.get((delivered_at, entity), [])
            staged.write_text("".join(f"{line}\n" for line in lines), "utf-8")
        for delivered_at, entity in sorted(
            self.counts, key=lambda key: (key[0], ENTITY_ORDER.index(key[1]))
        ):
            staged, final = self._paths(delivered_at, entity)
            if final.exists():
                continue
            final.parent.mkdir(parents=True, exist_ok=True)
            os.replace(staged, final)

    def close(self) -> None:
        """Closes the open files and removes the staging folder of this run."""
        for stream in self._streams.values():
            stream.close()
        shutil.rmtree(self._staging)


def deliver(
    landing_zone: Path,
    hours: int,
    simulation: SimulationConfig | None = None,
    config: DeliveryConfig | None = None,
) -> Counter[tuple[datetime, str]]:
    """Writes the next deliveries and returns the records of each file.

    Every delivery has one file per entity, empty when the source recorded
    nothing for it, so the landing zone always shows how far it has delivered.
    """
    simulation = simulation or SimulationConfig()
    config = config or DeliveryConfig()
    delivered_until = find_last_delivery(landing_zone)
    until = (delivered_until or config.initial_load_at) + hours * config.interval
    until = min(until, final_delivery(simulation, config))

    with closing(DeliveryWriter(landing_zone, config.initial_load_at)) as writer:
        delivered_at = delivered_until or config.initial_load_at - config.interval
        while delivered_at < until:
            delivered_at += config.interval
            writer.open_delivery(delivered_at)
        records: Iterable[DeliveredRecord] = pending_records(
            simulation, config, delivered_until, until
        )
        for record in records:
            writer.add(record)
        writer.publish()
    return writer.counts


def main() -> None:
    """Parses the command line and writes the deliveries."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--landing-zone-path",
        required=True,
        type=Path,
        help="Root folder of the landing zone, local or a Unity Catalog volume.",
    )
    parser.add_argument(
        "--hours",
        type=int,
        default=0,
        help="Hourly deliveries to write after the last one (default: 0, so "
        "an empty landing zone only gets the initial load).",
    )
    arguments = parser.parse_args()
    if arguments.hours < 0:
        parser.error("--hours must not be negative")

    logging.basicConfig(level=logging.INFO, format="%(message)s")
    counts = deliver(arguments.landing_zone_path, arguments.hours)
    if not counts:
        logger.info("No new records to deliver.")
    for (delivered_at, entity), count in sorted(counts.items()):
        logger.info(f"{delivered_at:%Y-%m-%dT%H:%M:%SZ} {entity}: {count:,} records")


if __name__ == "__main__":
    main()

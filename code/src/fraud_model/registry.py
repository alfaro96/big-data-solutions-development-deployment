"""Helpers to save, load and read the versions of the registered model."""

import os
import uuid
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from mlflow.entities.model_registry import ModelVersion

# Environment variable with the folder where MLflow copies a Spark ML model.
DFS_TMP_VARIABLE = "MLFLOW_DFS_TMP"


def read_tag(version: "ModelVersion", key: str) -> str:
    """Returns the tag `key` of a model version, which the caller needs.

    Raises `KeyError` naming the version and the tag when the version does not
    have it, so that a process never goes on with a value the version does not
    record.
    """
    if key not in version.tags:
        msg = f"Version {version.version} of {version.name} has no tag {key!r}"
        raise KeyError(msg)
    return version.tags[key]


@contextmanager
def temporary_dfs_folder(
    root: Path, remove_folder: Callable[[Path], object]
) -> Iterator[Path]:
    """Gives MLflow a folder of its own under `root` for the Spark ML copy of a model.

    The folder is removed with `remove_folder` when the block ends, also if it
    fails. On Databricks, `remove_folder` wraps `dbutils.fs.rm`, which only a
    notebook can use.
    """
    # MLflow copies a Spark ML model to a volume when it saves or loads it and
    # leaves that copy behind, and a loaded model may keep reading from it, so
    # each use gets its own folder, removed once the model is no longer needed.
    # The environment variable, unlike `dfs_tmpdir`, also reaches the reload that
    # validates the input example of a saved model.
    folder = root / str(uuid.uuid4())
    os.environ[DFS_TMP_VARIABLE] = str(folder)
    try:
        yield folder
    finally:
        del os.environ[DFS_TMP_VARIABLE]
        remove_folder(folder)

import os
import time

import pytest

from reproguard.bundle import new_bundle, prune_bundles, save_bundle
from reproguard.config import ReproGuardConfig


def create_bundle(directory, marker):
    bundle = new_bundle(
        request={"method": "GET", "path": f"/{marker}", "query": {}, "headers": {}, "body": {}},
        error={"type": "RuntimeError", "message": marker, "traceback": []},
    )
    return save_bundle(bundle, directory)


def test_prune_keeps_newest_files_and_returns_removed(tmp_path):
    older = create_bundle(tmp_path, "older")
    time.sleep(0.01)
    newer = create_bundle(tmp_path, "newer")
    os.utime(older, ns=(1_000_000, 1_000_000))

    removed = prune_bundles(tmp_path, keep=1)

    assert removed == [older]
    assert newer.exists()
    assert list(tmp_path.glob("*.json")) == [newer]


def test_prune_requires_positive_retention(tmp_path):
    with pytest.raises(ValueError, match="at least 1"):
        prune_bundles(tmp_path, keep=0)


def test_config_validates_retention_limit():
    with pytest.raises(ValueError, match="max_bundles"):
        ReproGuardConfig(max_bundles=0)

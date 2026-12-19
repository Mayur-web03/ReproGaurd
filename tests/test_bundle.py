from datetime import datetime, timezone

import pytest

from reproguard.bundle import BundleError, load_bundle, new_bundle, save_bundle


def make_bundle():
    return new_bundle(
        request={"method": "POST", "path": "/items", "query": {}, "headers": {}, "body": {}},
        error={"type": "ValueError", "message": "bad", "traceback": []},
        captured_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
    )


def test_bundle_round_trip_is_valid_json(tmp_path):
    bundle = make_bundle()
    path = save_bundle(bundle, tmp_path)

    assert path.is_file()
    assert load_bundle(path) == bundle


def test_bundle_rejects_missing_successful_redaction():
    bundle = make_bundle()
    bundle["redaction"]["applied"] = False

    with pytest.raises(BundleError, match="without successful redaction"):
        save_bundle(bundle, "unused")


def test_bundle_rejects_unsupported_schema():
    bundle = make_bundle()
    bundle["schema_version"] = 99

    with pytest.raises(BundleError, match="unsupported schema"):
        save_bundle(bundle, "unused")

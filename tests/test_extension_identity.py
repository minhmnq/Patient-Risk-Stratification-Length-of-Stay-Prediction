import hashlib
import json
from pathlib import Path
import shutil
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from delivery_analysis import resolve_extension
from patient_risk.io import digest, read_json, write_json


def extension_fixture(root, kind, snapshot):
    identity = {"config": {"seed": 42}, "source_sha256": "data", "code_sha256": {"a.py": "code"},
                "versions": {"numpy": "1"}, "python": "3.13.5"}
    run_id = hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()[:12]
    run = root / "runs" / run_id
    destination = root / "delivery" / run_id
    original = {**identity, "run_id": run_id, "git_revision": "first", "created_utc": "yesterday"}
    write_json(destination / "manifest.json", original)
    write_json(run / "manifest.json", {**original, "git_revision": "second", "created_utc": "today"})
    folder = root / "extensions" / kind
    extension = folder / "f01234567890"
    metadata = {"extension_id": extension.name, "base_run": run_id,
                "base_manifest_sha256": digest(destination / "manifest.json")}
    write_json(extension / "manifest.json", metadata)
    write_json(extension / "status.json", {"state": "complete"})
    write_json(destination / snapshot / "manifest.json", metadata)
    return run, destination, folder, extension


@pytest.mark.parametrize("kind,snapshot", [("los", "los_extension"), ("clustering", "cluster_sensitivity")])
def test_historical_extension_survives_repeated_equivalent_rebuilds(tmp_path, kind, snapshot):
    run, destination, folder, extension = extension_fixture(tmp_path, kind, snapshot)
    assert resolve_extension(folder, run, destination, snapshot, None) == extension
    # build_delivery copies the current manifest over the published one after checking extensions.
    shutil.copyfile(run / "manifest.json", destination / "manifest.json")
    write_json(run / "manifest.json", {**read_json(run / "manifest.json"), "created_utc": "tomorrow"})
    assert resolve_extension(folder, run, destination, snapshot, extension.name) == extension


@pytest.mark.parametrize("field,new_value", [
    ("config", {"seed": 43}), ("source_sha256", "new-data"), ("code_sha256", {"a.py": "new-code"}),
    ("versions", {"numpy": "2"}), ("python", "3.13.6")])
def test_rebuild_rejects_changed_experiment_inputs(tmp_path, field, new_value):
    run, destination, folder, extension = extension_fixture(tmp_path, "los", "los_extension")
    write_json(run / "manifest.json", {**read_json(run / "manifest.json"), field: new_value})
    with pytest.raises(ValueError, match="identity"):
        resolve_extension(folder, run, destination, "los_extension", extension.name)


def test_extension_requires_verified_original_manifest(tmp_path):
    run, destination, folder, extension = extension_fixture(tmp_path, "los", "los_extension")
    # Same claimed run ID, but no evidence linking these bytes to the original extension.
    write_json(destination / "manifest.json", {**read_json(run / "manifest.json"), "created_utc": "other"})
    with pytest.raises(ValueError, match="manifest"):
        resolve_extension(folder, run, destination, "los_extension", extension.name)

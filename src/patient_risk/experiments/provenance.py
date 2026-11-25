"""Verify extension parentage across reruns of the same frozen experiment."""
from pathlib import Path
import re

from patient_risk.io import digest, read_json


def verified_base_manifest(run: Path, delivery: Path, extension_id: str, metadata: dict) -> Path:
    """Return the exact historical manifest after checking the current run's identity."""
    if metadata["extension_id"] != extension_id or metadata["base_run"] != run.name:
        raise ValueError("Extension belongs to a different experiment")
    current_path = run / "manifest.json"
    expected = metadata["base_manifest_sha256"]
    if digest(current_path) == expected:
        return current_path
    if not re.fullmatch(r"[a-f0-9]{64}", expected):
        raise ValueError("Invalid base manifest checksum")
    for reference in (delivery / "provenance" / f"{expected}.json", delivery / "manifest.json"):
        if reference.is_file() and digest(reference) == expected:
            break
    else:
        raise ValueError(f"Original base manifest unavailable for extension {extension_id}")
    original, current = read_json(reference), read_json(current_path)
    identity_fields = ("run_id", "config", "source_sha256", "code_sha256", "versions", "python")
    if current["run_id"] != run.name or any(original[k] != current[k] for k in identity_fields):
        raise ValueError(f"Base experiment identity differs for extension {extension_id}")
    return reference

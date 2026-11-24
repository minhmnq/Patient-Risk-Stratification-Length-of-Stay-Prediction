"""Verify the aggregate package and optionally execute notebooks after extracting the ZIP."""
from __future__ import annotations

import argparse
import re
import sys
import tempfile
import zipfile
from pathlib import Path

import nbformat

from patient_risk.io import digest, read_json


def check_files(root: Path, run_id: str):
    destination = root / "reports" / "delivery" / run_id
    manifest = read_json(destination / "delivery_manifest.json")
    for name, expected in manifest["files"].items():
        if digest(destination / name) != expected:
            raise ValueError(f"Delivered file checksum mismatch: {name}")
    code_cells = 0
    images = 0
    for name, expected in manifest["notebooks"].items():
        path = root / "notebooks" / name
        if digest(path) != expected:
            raise ValueError(f"Notebook checksum mismatch: {name}")
        notebook = nbformat.read(path, as_version=4)
        nbformat.validate(notebook)
        if notebook.metadata.experiment_run_id != run_id:
            raise ValueError("Notebook references a different run")
        for cell in notebook.cells:
            if cell.cell_type != "code":
                continue
            code_cells += 1
            if cell.execution_count is None:
                raise ValueError(f"Unexecuted cell in {name}")
            for output in cell.outputs:
                if output.output_type == "error":
                    raise ValueError(f"Notebook contains an error: {name}")
                if "image/png" in output.get("data", {}):
                    images += 1
    # Local document and image links must work inside an extracted package.
    documents = [root / "README.md", root / "reports" / "RESULTS.md", *destination.glob("*.md")]
    for document in documents:
        for link in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
            if link.startswith(("http://", "https://", "#")):
                continue
            target = (document.parent / link.split("#")[0]).resolve()
            if not target.exists():
                raise ValueError(f"Broken relative link in {document.name}: {link}")
    print(f"Verified checksums and links; {len(manifest['notebooks'])} executed notebooks, "
          f"{code_cells} executed code cells, {images} embedded PNG outputs.", flush=True)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--portable", action="store_true", help="Extract ZIP and execute notebooks without raw data/run binaries")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-f0-9]{12}", args.run_id):
        raise ValueError("Invalid run ID")
    root = Path(__file__).resolve().parents[1]
    check_files(root, args.run_id)
    archive_path = root / "dist" / f"patient-risk-{args.run_id}.zip"
    expected = archive_path.with_suffix(".zip.sha256").read_text(encoding="ascii").split()[0]
    if digest(archive_path) != expected:
        raise ValueError("ZIP checksum mismatch")
    if args.portable:
        cache = root / ".delivery-cache"
        cache.mkdir(exist_ok=True)
        # Each extraction gets its own directory and is kept for inspection.
        extracted = Path(tempfile.mkdtemp(prefix="portable-", dir=cache)).resolve()
        with zipfile.ZipFile(archive_path) as archive:
            for name in archive.namelist():
                target = (extracted / name).resolve()
                if not target.is_relative_to(extracted):
                    raise ValueError("Unsafe ZIP member")
            archive.extractall(extracted)
        check_files(extracted, args.run_id)
        if (extracted / "data" / "raw").exists() or (extracted / "reports" / "runs").exists():
            raise ValueError("Portable review package unexpectedly includes raw/full run")
        from delivery_notebooks import build_notebooks
        status = build_notebooks(extracted, args.run_id, execute=True)
        if any(item["error_outputs"] for item in status):
            raise ValueError("Notebook failure in portable package")
        print(f"Portable notebook verification passed: {extracted}", flush=True)


if __name__ == "__main__":
    main()

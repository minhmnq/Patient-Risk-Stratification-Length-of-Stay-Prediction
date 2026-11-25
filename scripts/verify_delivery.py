"""Verify the aggregate package and optionally execute notebooks after extracting the ZIP."""
from __future__ import annotations

import argparse
import os
import re
import sys
import tempfile
import zipfile
from pathlib import Path

from patient_risk.io import digest, read_json


def check_notebook_origin(root, path, metadata, expected_run, historical):
    if path.name == "08_pretrained_model_comparison.ipynb":
        ids = metadata.get("experiment_ids")
        if metadata.get("aggregate_only") is not True or not isinstance(ids, list) or not ids:
            raise ValueError("Missing pretrained experiment IDs")
        if any(not isinstance(item, str) or not re.fullmatch(r"[a-f0-9]{12}", item) for item in ids) or len(set(ids)) != len(ids):
            raise ValueError("Invalid pretrained experiment IDs")
        recorded = False
        for item in ids:
            folder = root / "reports/extensions/pretrained" / item
            experiment = read_json(folder / "manifest.json")
            if experiment["experiment_id"] != item or read_json(folder / "status.json")["state"] != "complete":
                raise ValueError(f"Unverified pretrained experiment: {item}")
            base = experiment["base_run"]
            fingerprint = experiment["base_manifest_sha256"]
            if not re.fullmatch(r"[a-f0-9]{12}", base) or not re.fullmatch(r"[a-f0-9]{64}", fingerprint):
                raise ValueError(f"Invalid pretrained experiment provenance: {item}")
            parent = root / "reports/delivery" / base
            manifests = [parent / "manifest.json", parent / "provenance" / f"{fingerprint}.json"]
            if not any(p.is_file() and digest(p) == fingerprint and read_json(p)["run_id"] == base for p in manifests):
                raise ValueError(f"Missing base manifest for pretrained experiment: {item}")
            record = folder / "notebook_execution.json"
            if record.is_file():
                execution = read_json(record)
                recorded |= (execution["notebook"] == f"notebooks/{path.name}" and
                             execution["completed_experiments"] == ids and execution["error_outputs"] == 0)
        if not recorded:
            raise ValueError(f"Missing matching execution record: {path.name}")
        return
    origin = historical.get(path.name, expected_run)
    if not re.fullmatch(r"[a-f0-9]{12}", origin) or metadata.get("experiment_run_id") != origin:
        raise ValueError(f"Notebook references a different run: {path.name}")
    if origin != expected_run:
        original = read_json(root / "reports/delivery" / origin / "delivery_manifest.json")
        if original["notebooks"].get(path.name) != digest(path):
            raise ValueError(f"Historical notebook checksum mismatch: {path.name}")


def check_files(root: Path, run_id: str):
    import nbformat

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
        check_notebook_origin(root, path, notebook.metadata, run_id, manifest.get("historical_notebooks", {}))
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
    documents = [root / "README.md", *(root / "reports").glob("*.md")]
    for directory in ["docs", "tasks", "reports/delivery", "reports/extensions"]:
        documents.extend((root / directory).rglob("*.md"))
    for document in documents:
        for link in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
            link = link.removeprefix("<").removesuffix(">")
            if link.startswith(("http://", "https://", "#")):
                continue
            target = (document.parent / link.split("#")[0]).resolve()
            if not target.exists():
                raise ValueError(f"Broken relative link in {document.name}: {link}")
    print(f"Verified checksums and links; {len(manifest['notebooks'])} executed notebooks, "
          f"{code_cells} executed code cells, {images} embedded PNG outputs.", flush=True)
    return list(manifest["notebooks"])


def execute_delivered_notebooks(root: Path, names):
    import nbformat
    from jupyter_client import KernelManager
    from jupyter_client.kernelspec import KernelSpecManager
    from nbclient import NotebookClient

    # The native spec runs the same Python environment as this verifier.
    folder = root / "notebooks"
    cache = root / ".delivery-cache"
    cache.mkdir(exist_ok=True)
    env = dict(os.environ, MPLCONFIGDIR=str(cache / "matplotlib"), IPYTHONDIR=str(cache / "ipython"))
    for name in names:
        print(f"Executing delivered notebook: {name}", flush=True)
        book = nbformat.read(folder / name, as_version=4)
        manager = KernelManager(kernel_name="python3", ip="127.0.0.1",
                                kernel_spec_manager=KernelSpecManager(kernel_dirs=[]))
        NotebookClient(book, km=manager, timeout=180, allow_errors=False).execute(
            cwd=str(folder), env=env, cleanup_kc=True)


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
        notebooks = check_files(extracted, args.run_id)
        if (extracted / "data" / "raw").exists() or (extracted / "reports" / "runs").exists():
            raise ValueError("Portable review package unexpectedly includes raw/full run")
        execute_delivered_notebooks(extracted, notebooks)
        print(f"Portable notebook verification passed: {extracted}", flush=True)


if __name__ == "__main__":
    main()

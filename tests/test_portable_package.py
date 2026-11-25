from pathlib import Path
import sys
import zipfile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build_delivery import package
from patient_risk.io import digest, write_json


BASE = "123456789abc"
PRETRAINED = "abcdef123456"


def test_zip_includes_historical_evidence_and_notebook_inputs(tmp_path):
    current = tmp_path / "reports/delivery/aaaaaaaaaaaa"
    current.mkdir(parents=True)
    sources = ["README.md", "đặc tả.md", "pyproject.toml", ".gitignore", "requirements-lock.txt",
               "requirements-notebooks-lock.txt", "reports/RESULTS.md", "requirements-pretrained-lock.txt",
               "reports/extensions/pretrained/abcdef123456/cv_summary.csv",
               f"reports/delivery/{BASE}/REPORT.md", "deploy/shared/deployment.json", "tasks/plan.md"]
    for name in [*sources, "reports/runs/private/predictions.csv", "artifacts/fitted.joblib"]:
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("file", encoding="utf-8")
    with zipfile.ZipFile(package(tmp_path, current, current.name)) as archive:
        assert set(sources) <= set(archive.namelist())
        assert "reports/runs/private/predictions.csv" not in archive.namelist()
        assert "artifacts/fitted.joblib" not in archive.namelist()


def test_pretrained_notebook_requires_matching_completed_experiments(tmp_path):
    nbf = pytest.importorskip("nbformat")
    from verify_delivery import check_files
    folder = tmp_path / "reports/delivery" / BASE
    write_json(folder / "manifest.json", {"run_id": BASE})
    extension = tmp_path / "reports/extensions/pretrained" / PRETRAINED
    write_json(extension / "manifest.json", {"experiment_id": PRETRAINED, "base_run": BASE,
                                             "base_manifest_sha256": digest(folder / "manifest.json")})
    write_json(extension / "status.json", {"state": "complete"})
    book = tmp_path / "notebooks/08_pretrained_model_comparison.ipynb"
    book.parent.mkdir()
    write_json(extension / "notebook_execution.json", {"notebook": f"notebooks/{book.name}",
               "completed_experiments": [PRETRAINED], "code_cells": 0, "error_outputs": 0})
    nbf.write(nbf.v4.new_notebook(metadata={"aggregate_only": True, "experiment_ids": [PRETRAINED]}), book)
    write_json(folder / "delivery_manifest.json", {"files": {}, "notebooks": {book.name: digest(book)}})
    for document in [tmp_path / "README.md", tmp_path / "reports/RESULTS.md"]:
        document.write_text("", encoding="utf-8")
    check_files(tmp_path, BASE)
    write_json(extension / "status.json", {"state": "running"})
    with pytest.raises(ValueError, match="experiment"):
        check_files(tmp_path, BASE)
    write_json(extension / "status.json", {"state": "complete"})
    write_json(extension / "notebook_execution.json", {"notebook": f"notebooks/{book.name}",
               "completed_experiments": [], "code_cells": 0, "error_outputs": 0})
    with pytest.raises(ValueError, match="execution record"):
        check_files(tmp_path, BASE)


def test_historical_notebook_must_match_original_fingerprint(tmp_path):
    from verify_delivery import check_notebook_origin
    current = "aaaaaaaaaaaa"
    path = tmp_path / "06_los_refinement_and_prediction.ipynb"
    path.write_text("original")
    write_json(tmp_path / "reports/delivery" / BASE / "delivery_manifest.json",
               {"notebooks": {path.name: digest(path)}})
    metadata = {"experiment_run_id": BASE}
    check_notebook_origin(tmp_path, path, metadata, current, {path.name: BASE})
    with pytest.raises(ValueError, match="different run"):
        check_notebook_origin(tmp_path, path, metadata, current, {})
    path.write_text("changed")
    with pytest.raises(ValueError, match="checksum"):
        check_notebook_origin(tmp_path, path, metadata, current, {path.name: BASE})


def test_portable_verification_executes_delivered_cell_verbatim(tmp_path):
    nbf = pytest.importorskip("nbformat")
    pytest.importorskip("ipykernel")
    from verify_delivery import execute_delivered_notebooks
    book = tmp_path / "notebooks/sample.ipynb"
    book.parent.mkdir()
    marker = tmp_path / "executed.txt"
    cell = nbf.v4.new_code_cell("from pathlib import Path\nPath('../executed.txt').write_text('from archive')")
    nbf.write(nbf.v4.new_notebook(cells=[cell]), book)
    before = digest(book)
    execute_delivered_notebooks(tmp_path, [book.name])
    assert marker.read_text() == "from archive"
    assert digest(book) == before

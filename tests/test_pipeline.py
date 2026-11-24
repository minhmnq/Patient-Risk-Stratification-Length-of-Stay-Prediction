import json
import sys

from patient_risk.cli import main
from test_methodology import synthetic_frame


def test_complete_pipeline_and_restart_on_synthetic_data(tmp_path, monkeypatch):
    """Exercise development, frozen selection, test, reports and checkpoint reuse."""
    raw = tmp_path / "data" / "raw"
    raw.mkdir(parents=True)
    synthetic_frame(180).to_csv(raw / "diabetic_data.csv", index=False)
    (raw / "IDS_mapping.csv").write_text(
        "admission_type_id,description\n1,Emergency\n,\n"
        "discharge_disposition_id,description\n1,Home\n,\n"
        "admission_source_id,description\n1,Referral\n", encoding="utf-8")
    config = {
        "seed": 42, "test_size": .2, "folds": 3, "n_jobs": 1,
        "classification": {"tree_depth": 2, "tree_leaf": 2, "forest_trees": 2,
                           "forest_depth": 2, "forest_leaf": 2},
        "regression": {"ridge_alphas": [1.], "forest_trees": 2, "forest_depth": 2, "forest_leaf": 2},
        "clustering": {"sample_size": 50, "evaluation_size": 50, "seeds": [42, 43, 44],
                       "k_values": [2, 3], "max_iter": 10, "batch_size": 32,
                       "variants": ["raw", "log1p"], "minimum_cluster_fraction": .02, "minimum_mean_ari": .5},
        "association": {"min_support": .02, "min_confidence": .6, "min_lift": 1.2, "levels": ["group", "icd3"]},
        "bootstrap_repeats": 4,
    }
    path = tmp_path / "config.json"
    path.write_text(json.dumps(config), encoding="utf-8")
    monkeypatch.setenv("MPLCONFIGDIR", str(tmp_path / "matplotlib"))
    monkeypatch.setattr(sys, "argv", ["patient-risk", "all", "--root", str(tmp_path), "--config", str(path)])
    main()
    run_id = (tmp_path / "reports" / "LATEST.txt").read_text().strip()
    output = tmp_path / "reports" / "runs" / run_id
    assert (output / "REPORT.md").exists()
    assert len(list((output / "figures").glob("*.png"))) == 6
    assert json.loads((output / "status.json").read_text())["state"] == "complete"
    checkpoint = output / "classification" / "cv_dummy_0.json"
    original_mtime = checkpoint.stat().st_mtime_ns
    main()
    assert checkpoint.stat().st_mtime_ns == original_mtime

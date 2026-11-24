from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from analyze_pretrained import collect_oof, deployed_reference, promotion_gate, verify_frozen_promotion
from patient_risk.experiments.pretrained import checkpoint_write
from patient_risk.io import digest, write_json

RULES = {"minimum_winning_folds": 3, "los_minimum_relative_mae_gain": .005,
         "readmission_minimum_macro_f1_gain": .005, "readmission_minimum_early_ap_difference": -.005}


def rows(task, values, ap=.22):
    metric = "mae" if task == "los" else "macro_f1"
    return pd.DataFrame({"fold": np.arange(5), "n_validation": [100]*5, metric: values, "early_ap": ap})


def test_promoting_los_requires_material_gain_and_consistency():
    baseline = rows("los", [2.2]*5)
    assert promotion_gate("los", rows("los", [2.15]*5), baseline, RULES)["approved"]
    assert not promotion_gate("los", rows("los", [2.199]*5), baseline, RULES)["approved"]
    assert not promotion_gate("los", rows("los", [1., 1., 2.21, 2.21, 2.21]), baseline, RULES)["approved"]
    assert not promotion_gate("los", rows("los", [2.15]*5).iloc[:4], baseline, RULES)["approved"]


def test_promoting_classifier_checks_early_ap_and_exact_validation_sizes():
    baseline = rows("readmission", [.43]*5)
    better = rows("readmission", [.44]*5)
    assert promotion_gate("readmission", better, baseline, RULES)["approved"]
    assert not promotion_gate("readmission", rows("readmission", [.44]*5, .20), baseline, RULES)["approved"]
    better.loc[0, "n_validation"] = 99
    assert not promotion_gate("readmission", better, baseline, RULES)["approved"]


def test_oof_assembly_requires_every_row_once_and_preserves_multiclass_scores(tmp_path):
    frame = pd.DataFrame({"patient_nbr": np.arange(10)})
    folds = np.arange(10) % 5
    for fold in range(5):
        folder = tmp_path / str(fold)
        folder.mkdir()
        indices = np.flatnonzero(folds == fold)
        checkpoint_write(folder / "oof.npz", indices,
                         {"prediction": np.array(["NO"]*2), "probabilities": np.tile([.1, .2, .7], (2, 1))})
    result = collect_oof(lambda fold: tmp_path / str(fold), frame, folds)
    assert result["probabilities"].shape == (10, 3)
    assert result["prediction"].tolist() == ["NO"]*10
    corrupt = folds.copy()
    corrupt[-1] = -1
    with pytest.raises(ValueError):
        collect_oof(lambda fold: tmp_path / str(fold), frame, corrupt)


def test_promotion_compares_the_current_deployed_benchmark_and_rejects_other_folds(tmp_path):
    current, candidate = 'a'*12, 'b'*12
    manifest = {'base_run': 'initial', 'folds_sha256': {'classification': 'frozen'}}
    write_json(tmp_path / 'deploy/shared/deployment.json', {'model_experiment': current})
    folder = tmp_path / f'reports/extensions/pretrained/{current}'
    write_json(folder / 'manifest.json', manifest)
    write_json(folder / 'status.json', {'state': 'complete'})
    write_json(folder / 'promotion.json', {'tasks': {'readmission': {'model': 'better_current'}}})
    pd.DataFrame({'task': ['readmission'], 'model': ['better_current'], 'macro_f1': [.45]}).to_csv(folder / 'cv_results.csv', index=False)
    result = deployed_reference(tmp_path, candidate, manifest)
    assert result['tasks']['readmission']['model'] == 'better_current'
    assert deployed_reference(tmp_path, current, manifest) is None
    with pytest.raises(ValueError, match='different data'):
        deployed_reference(tmp_path, candidate, {**manifest, 'folds_sha256': {'classification': 'changed'}})


def test_deployed_artifacts_are_immutable_on_repeat_analysis(tmp_path):
    experiment = 'd'*12
    path = tmp_path / f'artifacts/pretrained/{experiment}/los_selected_model.joblib'
    path.parent.mkdir(parents=True)
    path.write_bytes(b'fitted model')
    record = {'deployment': {'site_version': 2}, 'tasks': {'los': {'deployed': True,
              'model_file': path.relative_to(tmp_path).as_posix(), 'model_sha256': digest(path)}}}
    assert verify_frozen_promotion(tmp_path, experiment, record)
    path.write_bytes(b'changed')
    with pytest.raises(ValueError, match='Frozen deployed artifact'):
        verify_frozen_promotion(tmp_path, experiment, record)
    assert not verify_frozen_promotion(tmp_path, experiment, {'tasks': {'los': {'deployed': False}}})

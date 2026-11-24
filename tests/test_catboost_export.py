from pathlib import Path
import json
import subprocess
import sys

import numpy as np
import pandas as pd
import pytest
from sklearn.pipeline import Pipeline

catboost = pytest.importorskip("catboost")
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_shared_web import export_model
from patient_risk.models import preprocessing


@pytest.mark.parametrize("task", ["los", "readmission"])
def test_catboost_port_matches_python_with_missing_unseen_and_large_counts(tmp_path, task):
    generator = np.random.default_rng(73)
    frame = pd.DataFrame({"age": generator.integers(0, 10, 120).astype(float),
        "gender": generator.choice(["Male", "Female"], 120),
        "race": generator.choice(["Asian", "Other", None], 120),
        "number_inpatient": generator.integers(0, 10, 120).astype(float)})
    options = {"iterations": 12, "depth": 3, "verbose": False, "allow_writing_files": False, "thread_count": 1, "random_seed": 42}
    if task == "los":
        model = catboost.CatBoostRegressor(loss_function="MAE", **options)
        target = 1+frame.age+generator.normal(0, .1, len(frame))
    else:
        model = catboost.CatBoostClassifier(loss_function="MultiClass", **options)
        target = np.array(["<30", ">30", "NO"])[generator.integers(0, 3, len(frame))]
    fitted = Pipeline([("preprocess", preprocessing(frame)), ("model", model)]).fit(frame, target)
    query = frame.iloc[:12].copy()
    query.loc[query.index[0], "number_inpatient"] = 2**25+1
    query.loc[query.index[1], "gender"] = "New category"
    query.loc[query.index[2], "race"] = None
    spec = export_model(fitted, tmp_path, "candidate")
    result = subprocess.run(["node", str(ROOT / "scripts/check_exported_model.mjs"), str(tmp_path),
        str(ROOT / "src/patient_risk/serving/shared/engine.mjs")],
        input=json.dumps({"model": spec, "records": json.loads(query.to_json(orient="records"))}),
        text=True, capture_output=True, check=True, encoding="utf-8")
    actual = np.array(json.loads(result.stdout))
    expected = np.clip(fitted.predict(query), 1, 14) if task == "los" else fitted.predict_proba(query)
    assert np.allclose(actual, expected, atol=1e-12, rtol=0)

import joblib
import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier

from patient_risk.serving.adjusted import PriorAdjustedClassifier


def test_prior_adapter_retains_rule_after_serialization_without_double_adjustment(tmp_path):
    features = pd.DataFrame({"age": [1., 2., 3., 4., 5., 6.]})
    fitted = DummyClassifier(strategy="prior").fit(features, ["NO", "NO", "NO", "NO", "<30", ">30"])
    adjusted = PriorAdjustedClassifier(fitted, {"<30": 10., ">30": 1., "NO": 1.})
    expected = adjusted.predict_proba(features.iloc[:2])
    assert adjusted.predict(features.iloc[:2]).tolist() == ["<30", "<30"]
    assert np.allclose(expected.sum(axis=1), 1)
    assert np.array_equal(adjusted.predict_proba(features.iloc[:2]), expected)
    path = tmp_path / "model.joblib"
    joblib.dump(adjusted, path)
    restored = joblib.load(path)
    assert np.array_equal(restored.predict_proba(features.iloc[:2]), expected)

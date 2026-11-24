import numpy as np
import pandas as pd
from sklearn.base import clone

from patient_risk.experiments.los import extension_candidates
from patient_risk.serving.predict import validate_input
from test_methodology import synthetic_frame


def test_absolute_error_training_has_no_internal_random_validation():
    frame = synthetic_frame(40)
    x = validate_input(frame, "los")
    config = {"seed": 42, "candidates": [
        {"name": "tiny_absolute", "max_iter": 3, "max_leaf_nodes": 3, "min_samples_leaf": 2}]}
    model = extension_candidates(config, x)["tiny_absolute"]
    assert model.named_steps["model"].loss == "absolute_error"
    assert model.named_steps["model"].early_stopping is False
    fitted = clone(model).fit(x, frame.time_in_hospital)
    validation = x.iloc[:3].copy()
    validation["race"] = "UnseenCategory"
    assert np.isfinite(fitted.predict(validation)).all()

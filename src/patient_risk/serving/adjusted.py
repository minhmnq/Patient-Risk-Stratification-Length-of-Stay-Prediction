"""Inference adapter retaining the class-prior rule used during validation."""
from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin


class PriorAdjustedClassifier(ClassifierMixin, BaseEstimator):
    def __init__(self, model, class_weights):
        self.model = model
        self.class_weights = class_weights

    @property
    def classes_(self):
        return self.model.classes_

    @property
    def feature_names_in_(self):
        return self.model.feature_names_in_

    def predict_proba(self, features):
        scores = np.array(self.model.predict_proba(features), dtype=float, copy=True)
        weights = np.asarray([self.class_weights[str(label)] for label in self.classes_])
        if not np.isfinite(weights).all() or (weights <= 0).any():
            raise ValueError("Invalid stored class-prior weights")
        scores *= weights
        scores /= scores.sum(axis=1, keepdims=True)
        return scores

    def predict(self, features):
        return self.classes_[self.predict_proba(features).argmax(axis=1)]

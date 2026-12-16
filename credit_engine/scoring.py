"""Score one application with the saved model."""
import json
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from .labels import MODEL_INPUTS
from .reasons import pick_reasons
from .schema import LoanApplication

ARTIFACTS = Path(__file__).resolve().parents[1] / "Model_Training/d7_outputs"


def source_field(encoded_name: str) -> str:
    """'cat__housing_rented' -> 'housing'; 'num__loan_amount_inr' -> 'loan_amount_inr'."""
    rest = encoded_name.split("__", 1)[1]
    return next(f for f in MODEL_INPUTS if rest == f or rest.startswith(f + "_"))


def baseline(pipeline, X_train: pd.DataFrame) -> dict:
    """Average past applicant, saved with the model so reasons can be rebuilt later."""
    prep = pipeline.named_steps["prep"]
    encoded = np.asarray(prep.transform(X_train[MODEL_INPUTS]).mean(axis=0)).ravel()
    return {"encoded_mean": dict(zip(prep.get_feature_names_out().tolist(),
                                     encoded.tolist())),
            "number_mean": {c: float(X_train[c].mean())
                            for c in ("loan_duration_months", "loan_amount_inr")}}


@dataclass(frozen=True)
class Assessment:
    p_bad: float
    limit: float
    decision: str               # "approve" or "reject"
    reasons: tuple[str, ...]    # wording for the customer
    officer_only: tuple[str, ...]  # fields that raised the risk but are not quoted
    needs_review: bool          # rejected, but no reason we can honestly give
    model_version: str
    dataset_version: str


class CreditModel:
    def __init__(self, pipeline, metadata: dict):
        self.pipeline, self.metadata = pipeline, metadata
        self.limit = metadata["threshold_p_bad"]
        self._prep = pipeline.named_steps["prep"]
        self._names = self._prep.get_feature_names_out()
        mean = metadata["baseline"]["encoded_mean"]
        self._mean = np.array([mean[n] for n in self._names])

    @classmethod
    def load(cls, folder: Path = ARTIFACTS):
        metadata = json.loads((folder / "model_metadata.json").read_text())
        pipeline = joblib.load(folder / "models" / metadata["model_file"])
        return cls(pipeline, metadata)

    def assess(self, application: LoanApplication) -> Assessment:
        return self.assess_many([application])[0]

    def assess_many(self, applications: list[LoanApplication]) -> list[Assessment]:
        answers = [a.model_dump() for a in applications]
        rows = pd.DataFrame(answers)[MODEL_INPUTS]
        risks = self.pipeline.predict_proba(rows)[:, 1]

        encoded = self._prep.transform(rows)
        encoded = encoded.toarray() if hasattr(encoded, "toarray") else np.asarray(encoded)
        effects = self.pipeline.named_steps["model"].coef_[0] * (encoded - self._mean)
        fields = np.array([source_field(n) for n in self._names])
        by_field = {f: effects[:, fields == f].sum(axis=1) for f in MODEL_INPUTS}

        results = []
        for i, (answer, p_bad) in enumerate(zip(answers, risks)):
            rejected = bool(p_bad >= self.limit)
            reasons, officer_only = pick_reasons(
                answer, {f: float(v[i]) for f, v in by_field.items()},
                self.metadata["baseline"]["number_mean"])
            results.append(Assessment(
                p_bad=float(p_bad), limit=self.limit,
                decision="reject" if rejected else "approve",
                reasons=tuple(reasons) if rejected else (),
                officer_only=tuple(officer_only) if rejected else (),
                needs_review=rejected and not reasons,
                model_version=self.metadata["model_version"],
                dataset_version=self.metadata["dataset_version"]))
        return results

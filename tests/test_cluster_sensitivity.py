import numpy as np
import pytest

from patient_risk.experiments.cluster_sensitivity import bootstrap_rates, rate_tables
from test_methodology import synthetic_frame


def test_rates_are_encounter_weighted_not_mean_patient_risk():
    rates, _ = bootstrap_rates([1, 1, 1, 2], [0, 0, 0, 0], [0, 0, 1, 1], k=1, repeats=30)
    assert rates.loc[0, "risk"] == pytest.approx(.5)
    assert rates.loc[0, "eligible_encounters"] == 4
    assert rates.loc[0, "patients_in_cluster"] == 2


def test_patient_resampling_uses_same_weights_across_all_clusters():
    # Both clusters have identical risk in each patient. Paired differences
    # must remain exactly zero in every bootstrap replicate.
    rates, contrasts = bootstrap_rates([1, 1, 2, 2, 3, 3], [0, 1, 0, 1, 0, 1],
                                      [0, 0, 1, 1, 1, 1], k=2, repeats=100)
    assert rates.risk.tolist() == pytest.approx([2/3, 2/3])
    assert contrasts.loc[0, "lower_95"] == 0
    assert contrasts.loc[0, "upper_95"] == 0


def test_bootstrap_deterministic_and_cluster_with_no_support_is_missing():
    a, b = bootstrap_rates([1, 2, 3], [0, 0, 0], [0, 1, 1], k=2, seed=1, repeats=50)
    aa, bb = bootstrap_rates([1, 2, 3], [0, 0, 0], [0, 1, 1], k=2, seed=1, repeats=50)
    assert a.equals(aa) and b.equals(bb)
    assert np.isnan(a.loc[1, "risk"])
    assert a.loc[1, "bootstrap_repeats_used"] == 0


def test_ineligible_discharges_do_not_enter_cluster_risk_denominator():
    frame = synthetic_frame(6)
    frame["readmitted"] = ["<30", "<30", "NO", "NO", ">30", "<30"]
    frame["discharge_disposition_id"] = ["11", "13", "1", "1", "1", "1"]
    rates, _ = rate_tables(frame, [0]*6, 1, {"seed": 42, "bootstrap_repeats": 20})
    assert rates.loc[0, "eligible_encounters"] == 4
    assert rates.loc[0, "events"] == 1
    assert rates.loc[0, "risk"] == .25


def test_invalid_bootstrap_arrays_rejected():
    with pytest.raises(ValueError, match="equally sized"):
        bootstrap_rates([1], [0, 1], [1], 2)
    with pytest.raises(ValueError, match="Invalid events"):
        bootstrap_rates([1], [0], [2], 1)
    with pytest.raises(ValueError, match="Invalid events"):
        bootstrap_rates([1], [0], [.5], 1)
    with pytest.raises(ValueError, match="positive integers"):
        bootstrap_rates([1], [0], [1], 1, repeats=0)

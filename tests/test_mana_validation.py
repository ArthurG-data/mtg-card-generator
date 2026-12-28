from copy import deepcopy

import numpy as np
import pytest

from scripts.validate_mana_blend import (
    EXPANSIONS,
    check_split,
    compare,
    frozen_blend,
)


def test_fixed_weights_at_size_boundaries():
    locked = np.tile([1.0, 0.0], (4, 1))
    result = frozen_blend(locked, 1 - locked, np.array([4, 5, 7, 8]))
    np.testing.assert_allclose(
        result[:, 0], [0.96442135, 0.53446778, 0.53446778, 0.33502597]
    )
    np.testing.assert_allclose(result.sum(axis=1), 1)


def test_reject_moved_cutoff_reopened_or_overlapping_products():
    split = {
        "development": ["OLD"],
        "holdout": [*EXPANSIONS, "ECL"],
        "legacy_overlap": list(EXPANSIONS),
        "later_other": ["MBC"],
    }
    pool = {k: {"release": "2025-09-26"} for k in (*EXPANSIONS, "MBC")}
    pool["OLD"] = {"release": "2025-06-13"}
    check_split(split, pool)
    for group, code in [
        ("development", "ECL"),
        ("legacy_overlap", "ECL"),
        ("holdout", "MBC"),
    ]:
        changed = deepcopy(split)
        changed[group].append(code)
        with pytest.raises(ValueError):
            check_split(changed, pool)
    pool["OLD"]["release"] = "2025-09-26"
    with pytest.raises(ValueError):
        check_split(split, pool)


def test_mbc_kept_out_of_expansions_and_omissions():
    rows = [{"set": k, "mv": 2, "pt": (2, 2)} for k in EXPANSIONS]
    rows += [{"set": "MBC", "mv": 3, "pt": (4, 4)}]
    locked = np.eye(20)[[1, 1, 1, 1]]
    neighbors = np.eye(20)[[2, 2, 2, 2]]
    result = compare(rows, locked, neighbors)
    assert result["expansions"]["cards"] == 3
    assert result["expansions"]["locked"]["rps"] == 0
    assert result["MBC"]["neighbors"]["rps"] == 0
    assert result["large"] == {"cards": 0}
    for k in EXPANSIONS:
        assert result["without_" + k]["cards"] == 2
        assert result["without_" + k]["blend"]["rps"] == 0.25
    assert compare(rows[:-1], locked[:-1], neighbors[:-1])["MBC"] == {"cards": 0}

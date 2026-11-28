"""Step 5 - Iterative Corrected Deduct Value (CDV) calculation.

The iteration procedure is shared by AC and PCC. The correction curve used
for each trial depends on the Inspection Unit pavement type:
- AC: existing AC anchor curves.
- PCC: PCC anchor curves from the uploaded PCC iterative-CDV workbook.
"""

import math
from decimal import Decimal, ROUND_HALF_UP
from scipy.interpolate import PchipInterpolator

from ac_anchor_values_table import AC_ANCHOR_VALUES
from pcc_anchor_values_table import PCC_ANCHOR_VALUES
from config import PCC_IGNORE_LOW_DV

AC_MAX_Q = 7
PCC_MAX_Q = 9


def _build_interpolators(anchor_values):
    result = {}
    for q, points in anchor_values.items():
        tdvs = [p[0] for p in points]
        cdvs = [p[1] for p in points]
        result[int(q)] = (PchipInterpolator(tdvs, cdvs), min(tdvs), max(tdvs))
    return result


_AC_INTERPOLATORS = _build_interpolators(AC_ANCHOR_VALUES)
_PCC_INTERPOLATORS = _build_interpolators(PCC_ANCHOR_VALUES)


def _round_tenth_excel(value):
    return float(Decimal(str(value)).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))


def lookup_cdv(tdv, q, pavement_type):
    """Return (CDV, flagged). flagged=True means q exceeded the available
    curves and was capped (AC: q>7 -> 7, PCC: q>9 -> 9)."""
    max_q = PCC_MAX_Q if pavement_type == "PCC" else AC_MAX_Q
    flagged = False
    if q > max_q:
        flagged = True
        q = max_q
    if q < 1:
        return 0.0, flagged

    if pavement_type == "PCC":
        # PCC workbook Method sheet: q=1 is an exact 1:1 line, capped at 100.
        if q == 1:
            return min(max(float(tdv), 0.0), 100.0), flagged

        interpolator, min_tdv, max_tdv = _PCC_INTERPOLATORS[q]
        tdv_clamped = max(min_tdv, min(float(tdv), max_tdv))
        cdv = float(interpolator(tdv_clamped))
        # PCC Method sheet specifies nearest-0.1 lookup values and a 100 ceiling.
        cdv = _round_tenth_excel(cdv)
        return max(0.0, min(cdv, 100.0)), flagged

    if pavement_type == "AC":
        interpolator, min_tdv, max_tdv = _AC_INTERPOLATORS[q]
        tdv_clamped = max(min_tdv, min(float(tdv), max_tdv))
        cdv = float(interpolator(tdv_clamped))
        return max(0.0, min(cdv, 100.0)), flagged

    raise ValueError(f"Unknown pavement type for CDV lookup: {pavement_type}")


def _get_unit_pavement_type(densities):
    types = {row.get("pavement_type") for row in densities if row.get("dv", 0) > 0}
    types.discard(None)
    if not types:
        return None
    if len(types) != 1:
        raise ValueError(f"Mixed AC/PCC deduct values in one Inspection Unit: {sorted(types)}")
    return next(iter(types))


def calculate_cdv(densities):
    """Returns (maximum_cdv, trials) for one Inspection Unit."""
    dvs = sorted([row["dv"] for row in densities if row["dv"] > 0], reverse=True)
    if not dvs:
        return 0.0, []

    pavement_type = _get_unit_pavement_type(densities)
    if pavement_type is None:
        raise ValueError("Cannot determine pavement type for non-empty DV set.")

    if pavement_type == "PCC" and PCC_IGNORE_LOW_DV:
        dvs = [v for v in dvs if v >= 2.0]
        if not dvs:
            return 0.0, []

    tdv_total = sum(dvs)
    num_above_2 = sum(1 for v in dvs if v > 2.0)

    # ASTM 9.5.1 / workbook behavior: no iteration when <=1 deduct exceeds 2.
    if num_above_2 <= 1:
        return tdv_total, []

    hdv = dvs[0]
    m = min(1 + (9 / 98) * (100 - hdv), 10)
    floor_m = int(math.floor(m))
    frac_m = m - floor_m

    trial_values = list(dvs[:floor_m])
    if floor_m < len(dvs):
        trial_values.append(dvs[floor_m] * frac_m)

    trials = []
    trial_num = 1

    while True:
        tdv_trial = sum(trial_values)
        q = sum(1 for v in trial_values if v > 2.0)
        cdv, flagged = lookup_cdv(tdv_trial, q, pavement_type)

        trials.append({
            "trial": trial_num,
            "m": m,
            "values": list(trial_values),
            "tdv": tdv_trial,
            "q": q,
            "cdv": cdv,
            "flagged": flagged,
            "pavement_type": pavement_type,
        })

        if q <= 1:
            break

        above_2_idx = [i for i, v in enumerate(trial_values) if v > 2.0]
        smallest_above_2_idx = min(above_2_idx, key=lambda i: trial_values[i])
        trial_values[smallest_above_2_idx] = 2.0
        trial_num += 1

    maximum_cdv = max(t["cdv"] for t in trials)
    return maximum_cdv, trials
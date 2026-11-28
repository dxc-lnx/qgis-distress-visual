"""
Step 3 - Deduct Value (DV) Determination.

Routes each distress density through the correct AC or PCC deduct-value
curve set.

AC uses log10-density polynomial coefficients from ac_dv_curves.py.
PCC uses real PAVER log10-density polynomial coefficients from
pcc_dv_curves.py.
"""

import math

from ac_dv_curves import AC_COEFFICIENTS
from pcc_dv_curves import PCC_COEFFICIENTS
from step1_ingestion import AC_DISTRESS_TYPES, PCC_DISTRESS_TYPES


def _evaluate_log_polynomial(coefficients, density):
    """Evaluate c0 + c1*log10(d) + ... + c6*log10(d)^6."""
    log_density = math.log10(density)

    return sum(
        coefficient * (log_density ** power)
        for power, coefficient in enumerate(coefficients)
    )


def calculate_ac_dv(distress_type, severity, density):
    """Calculate AC deduct value."""
    if distress_type not in AC_DISTRESS_TYPES:
        raise ValueError(f"Unknown AC DistressType: {distress_type}")

    if severity not in AC_COEFFICIENTS[distress_type]:
        raise ValueError(f"Unknown Severity: {severity}")

    if density <= 0:
        return 0.0

    dv = _evaluate_log_polynomial(
        AC_COEFFICIENTS[distress_type][severity],
        density,
    )

    return max(0.0, dv)


def _calculate_pcc_dv_raw(distress_type, severity, density):
    """Evaluate PCC PAVER polynomial directly. Density must be >= 1."""
    dv = _evaluate_log_polynomial(
        PCC_COEFFICIENTS[distress_type][severity],
        density,
    )

    return max(0.0, min(dv, 100.0))


def calculate_pcc_dv(distress_type, severity, density):
    """Calculate PCC deduct value."""
    if distress_type not in PCC_DISTRESS_TYPES:
        raise ValueError(f"Unknown PCC DistressType: {distress_type}")

    if severity not in PCC_COEFFICIENTS[distress_type]:
        raise ValueError(f"Unknown Severity: {severity}")

    if density <= 0:
        return 0.0

    # PCC formulas are log10-density polynomials and are only reliable at
    # density >= 1. Below 1, keep the existing behavior:
    # density <= 0.01 -> DV 0
    # 0.01 < density < 1 -> linear transition to the formula value at 1.
    if density < 1:
        if density <= 0.01:
            return 0.0

        dv_at_1 = _calculate_pcc_dv_raw(
            distress_type,
            severity,
            1.0,
        )

        fraction = (density - 0.01) / (1 - 0.01)

        return max(0.0, min(dv_at_1 * fraction, 100.0))

    return _calculate_pcc_dv_raw(
        distress_type,
        severity,
        density,
    )


def calculate_dv(distress_type, severity, density):
    """Route density to the correct AC or PCC DV calculation."""
    if distress_type in PCC_DISTRESS_TYPES:
        return calculate_pcc_dv(
            distress_type,
            severity,
            density,
        )

    if distress_type in AC_DISTRESS_TYPES:
        return calculate_ac_dv(
            distress_type,
            severity,
            density,
        )

    raise ValueError(f"Unknown DistressType: {distress_type}")
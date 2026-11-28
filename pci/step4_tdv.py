"""Step 4 - Total Deduct Value (TDV)."""


def calculate_tdv(densities):
    """Return the sum of all deduct values for one Inspection Unit."""
    return sum(row["dv"] for row in densities)
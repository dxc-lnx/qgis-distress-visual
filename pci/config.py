"""
Pipeline Configuration
======================

Central place for toggles/flags that control pipeline behavior.
"""

# When True, PCC DVs below 2.0 are excluded from the Step 5 CDV iteration
# deduct list. This does not change Step 4 TDV output and does not affect AC.
PCC_IGNORE_LOW_DV = True
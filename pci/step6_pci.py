"""Step 6 - Inspection Unit PCI."""


def calculate_pci(cdv):
    """Calculate PCI from CDV and clamp to [0, 100]."""
    pci = 100 - cdv
    return max(0.0, min(100.0, pci))
import os
import sys

PCI_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pci")
sys.path.insert(0, PCI_DIR)

from step3_dv import calculate_dv
from step4_tdv import calculate_tdv
from step5_cdv import calculate_cdv
from step6_pci import calculate_pci
from viz_config import DEFAULT_FRAME_WIDTH as DEFAULT_WIDTH
from viz_config import DEFAULT_FRAME_LENGTH as DEFAULT_LENGTH

# CSV column prefix -> distress type name used by the PCI code
DISTRESS_NAMES = {
    "Alligator": "Alligator Cracking",
    "Block": "Block Cracking",
    "L-T": "Long. & Trans. Cracking",
    "Patch": "Patch & Util. Cut Patch",
    "Ravel": "Raveling",
    "Weather": "Weathering",
}

SEVERITIES = ["L", "M", "H"]




def _to_float(value):
    try:
        return float(str(value).replace(",", "."))
    except (TypeError, ValueError):
        return 0.0


def calculate_frame_pci(scores):
    """Return the PCI (0 to 100) for one frame, using its distress scores."""
    width = _to_float(scores.get("Width"))
    length = _to_float(scores.get("Length"))
    if width <= 0:
        width = DEFAULT_WIDTH
    if length <= 0:
        length = DEFAULT_LENGTH
    area = width * length

    rows = []
    for prefix in DISTRESS_NAMES:
        for severity in SEVERITIES:
            size = _to_float(scores.get(prefix + "-" + severity))
            if size <= 0:
                continue
            density = size / area * 100.0
            if density > 100.0:
                density = 100.0
            distress_type = DISTRESS_NAMES[prefix]
            dv = calculate_dv(distress_type, severity, density)
            rows.append({"dv": dv, "pavement_type": "AC"})

    if len(rows) == 0:
        return 100.0

    calculate_tdv(rows)
    cdv, trials = calculate_cdv(rows)
    return calculate_pci(cdv)


def add_pci(frames):
    for frame in frames:
        pci = calculate_frame_pci(frame["scores"])
        frame["pci"] = int(pci + 0.5)

def frame_area(scores):
    width = _to_float(scores.get("Width"))
    length = _to_float(scores.get("Length"))
    if width <= 0:
        width = DEFAULT_WIDTH
    if length <= 0:
        length = DEFAULT_LENGTH
    return width * length


def average_pci(frames):
    """Sum of (Width x Length x PCI) / Sum of (Width x Length), whole number."""
    total_area = 0.0
    weighted_sum = 0.0
    for frame in frames:
        area = frame_area(frame["scores"])
        total_area = total_area + area
        weighted_sum = weighted_sum + area * frame["pci"]
    if total_area == 0:
        return 100
    return int(weighted_sum / total_area + 0.5)
"""Step 1 - Excel Ingestion: reads, validates, and groups inspection data."""

from dataclasses import dataclass, field
import openpyxl

VALID_SEVERITIES = {"L", "M", "H"}

AC_DISTRESS_TYPES = {
    "Alligator Cracking": "SS1-AligCrk",
    "Block Cracking": "SS2-BlockCrk",
    "Distortions": "SS3-Dist",
    "Long. & Trans. Cracking": "SS4-LngTrCrk",
    "Patch & Util. Cut Patch": "SS5-Patch",
    "Rutting/Depression": "SS6-Rutt",
    "Raveling": "SS7-Rav",
    "Weathering": "SS8-Weath",
}

PCC_DISTRESS_TYPES = {
    "Corner Break",
    "Divided Slab",
    "Faulting",
    "Linear Cracking",
    "Patching & Utility Cuts",
    "Scaling/Map Cracking/Crazing",
    "Spalling",
}

DISTRESS_TYPES = set(AC_DISTRESS_TYPES) | PCC_DISTRESS_TYPES

EXPECTED_COLUMNS = [
    "StreetID", "SectionID", "InspectionUnit#", "InspectionDate",
    "InspectionArea", "InspectionLength", "DistressType", "Severity",
    "DistressSize", "NoDistresses", "Special", "Comments",
]


def get_pavement_type(distress_type):
    if distress_type in PCC_DISTRESS_TYPES:
        return "PCC"
    if distress_type in AC_DISTRESS_TYPES:
        return "AC"
    raise ValueError(f"Unknown DistressType: {distress_type}")


@dataclass
class DistressRecord:
    distress_type: str
    severity: str
    size: float


@dataclass
class InspectionUnit:
    street_id: str
    section_id: str
    unit_id: str
    area: float
    length: float | None
    inspection_date: object = None
    comments: str = ""
    pavement_type: str = None
    distress_records: list = field(default_factory=list)


@dataclass
class Section:
    street_id: str
    section_id: str
    inspection_units: list = field(default_factory=list)


def _optional_float(value):
    """Return float(value), or None when the source cell is blank."""
    if value is None:
        return None
    if isinstance(value, str) and not value.strip():
        return None
    return float(value)


def ingest(filepath, sheet_name="Sheet1"):
    """Reads the input Excel file and returns (sections, warnings)."""
    warnings = []
    wb = openpyxl.load_workbook(filepath, data_only=True)
    ws = wb[sheet_name]

    rows = list(ws.iter_rows(min_row=1, values_only=True))
    header = [str(h).strip() for h in rows[0]]

    missing = [c for c in EXPECTED_COLUMNS if c not in header]
    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    col = {name: header.index(name) for name in EXPECTED_COLUMNS}
    units = {}

    for i, row in enumerate(rows[1:], start=2):
        if row is None or all(v is None for v in row):
            continue

        street_id = str(row[col["StreetID"]]).strip()
        section_id = str(row[col["SectionID"]]).strip()
        unit_id = str(row[col["InspectionUnit#"]]).strip()

        # InspectionArea is required for both AC and PCC density calculations.
        try:
            area = float(row[col["InspectionArea"]])
        except (TypeError, ValueError):
            warnings.append(f"Row {i}: invalid InspectionArea - row skipped")
            continue

        # InspectionLength is allowed to be blank. PCC rows in the source data
        # commonly omit it, and none of the current density calculations require it.
        try:
            length = _optional_float(row[col["InspectionLength"]])
        except (TypeError, ValueError):
            warnings.append(
                f"Row {i}: invalid InspectionLength '{row[col['InspectionLength']]}' - stored as blank"
            )
            length = None

        no_distresses = str(row[col["NoDistresses"]]).strip().lower() == "yes"
        distress_type = row[col["DistressType"]]
        severity = row[col["Severity"]]

        # DistressSize is only required when the row actually contains a distress.
        if no_distresses:
            size = 0.0
        else:
            try:
                size = float(row[col["DistressSize"]])
            except (TypeError, ValueError):
                warnings.append(f"Row {i}: invalid DistressSize - row skipped")
                continue

        key = (street_id, section_id, unit_id)
        if key not in units:
            units[key] = InspectionUnit(
                street_id=street_id,
                section_id=section_id,
                unit_id=unit_id,
                area=area,
                length=length,
                inspection_date=row[col["InspectionDate"]],
                comments=row[col["Comments"]] or "",
            )

        unit = units[key]

        if unit.area != area:
            warnings.append(
                f"Inspection Unit {key}: inconsistent InspectionArea ({unit.area} vs {area})"
            )

        # Preserve the first nonblank length, but do not reject units with blank length.
        if unit.length is None and length is not None:
            unit.length = length
        elif unit.length is not None and length is not None and unit.length != length:
            warnings.append(
                f"Inspection Unit {key}: inconsistent InspectionLength ({unit.length} vs {length})"
            )

        if no_distresses:
            continue

        if severity not in VALID_SEVERITIES:
            warnings.append(f"Row {i}: Severity '{severity}' is not L/M/H")
            continue

        if distress_type not in DISTRESS_TYPES:
            warnings.append(f"Row {i}: unknown DistressType '{distress_type}'")
            continue

        pavement_type = get_pavement_type(distress_type)
        if unit.pavement_type is None:
            unit.pavement_type = pavement_type
        elif unit.pavement_type != pavement_type:
            raise ValueError(
                f"Inspection Unit {key} contains both AC and PCC distress types. "
                "A single unit must use one pavement type because Step 5 uses "
                "different CDV correction curves for AC and PCC."
            )

        unit.distress_records.append(
            DistressRecord(distress_type=distress_type, severity=severity, size=size)
        )

    sections = {}
    for unit in units.values():
        skey = (unit.street_id, unit.section_id)
        sections.setdefault(
            skey,
            Section(street_id=unit.street_id, section_id=unit.section_id),
        )
        sections[skey].inspection_units.append(unit)

    return sections, warnings

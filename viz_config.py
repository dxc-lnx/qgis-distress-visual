# ---------- Folders and files (relative to the project folder) ----------
INPUTS_FOLDER = "inputs"
OUTPUT_FOLDER = "outputs"
TEMPLATE_FILE = "dist-disp-gis-map.qgz"

# ---------- Point and road style ----------
POINT_RADIUS_MM = 1.0        # radius of each point (the map draws diameter = 2 x radius)
POINT_OUTLINE_COLOR = "#333333"
POINT_OUTLINE_WIDTH_MM = 0.2
ROAD_LINE_WIDTH_MM = 1.2     # width of the route lines

# Points are only shown when zoomed in past this scale (1:5000)
POINT_MAX_SCALE_DENOMINATOR = 5000

# ---------- PCI colour classes: (lower, upper, colour, legend label) ----------
# Used for both points (PCI) and roads (average PCI)
PCI_CLASSES = [
    (0, 25, "#ff69b4", "0-25 (pink)"),
    (25.01, 50, "#ff9800", "25-50 (orange)"),
    (50.01, 70, "#ffeb3b", "50-70 (yellow)"),
    (70.01, 90, "#9ccc65", "70-90 (light green)"),
    (90.01, 100, "#1b5e20", "90-100 (deep green)"),
]

# ---------- PCI calculation ----------
# Used when a CSV has no Width/Length columns (feet)
DEFAULT_FRAME_WIDTH = 12.0
DEFAULT_FRAME_LENGTH = 12.0

# ---------- GPS cleaning ----------
LAT_MIN = 24.0
LAT_MAX = 50.0
LON_MIN = -125.0
LON_MAX = -66.0
MAX_JUMP_METERS = 500
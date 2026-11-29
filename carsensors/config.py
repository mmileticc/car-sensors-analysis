"""Constants that mirror the Android app, so offline results can be compared with the live ones.

If the app changes one of these values (see AlgorithmInfo.kt and session.json "algorithms"),
change it here too; otherwise the comparison with the phone's own numbers is not fair.
"""

# --- Vibration bands (VibrationMeter.kt) ---
ENGINE_HP_HZ = 10.0      # engine band: all axes above this
ROAD_HP_HZ = 1.0         # road band: vertical axis, between these two
ROAD_LP_HZ = 10.0
TOTAL_HP_TAU_S = 0.3     # total band: first-order high-pass (about 0.5 Hz)
WINDOW_S = 0.1           # RMS window
WARMUP_S = 2.0           # filter start-up, results are ignored

# --- Vehicle frame (GravityTracker.kt, ForwardAxisEstimator.kt) ---
GRAVITY_TAU_S = 40.0     # slow low-pass that keeps only gravity ("up")
GRAVITY_INIT_S = 3.0     # the first seconds initialise the low-pass
HORIZONTAL_TAU_S = 0.5
FWD_MIN_SPEED_MS = 2.0
FWD_MIN_ACCEL = 0.5
FWD_MAX_GPS_ACC_M = 25.0
FWD_MIN_PAIRS = 5

# --- Turns (TurnDetector.kt) ---
YAW_TAU_S = 0.15
TURN_ON_RAD_S = 0.05
TURN_OFF_RAD_S = 0.03
TURN_MIN_SPEED_MS = 2.0
TURN_MIN_ONSET_S = 0.5
TURN_END_QUIET_S = 1.0
TURN_MIN_DEG = 15.0
INTERSECTION_MIN_DEG = 60.0
INTERSECTION_MAX_S = 12.0

# --- Marker spans (SpanDetector.kt) ---
SPAN_SEARCH_BEFORE_S = 5.0
SPAN_TAP_SHOCK_S = 0.3
SPAN_BASELINE_BEFORE_S = 12.0
SPAN_BASELINE_AFTER_START_S = 1.0
SPAN_BASELINE_AFTER_END_S = 4.0
SPAN_MIN_BASELINE_POINTS = 10
SPAN_MIN_RISE = 0.4
SPAN_RELATIVE_THRESHOLD = 0.25
SPAN_MAX_GAP_S = 0.3

# --- Misc ---
STANDSTILL_MS = 0.3      # GPS speed below this counts as standing still

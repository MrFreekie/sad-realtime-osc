"""Per-element delay/gain/polarity math for common subwoofer array topologies.

Reimplements the core steering geometry behind Merlijn van Veen's S.A.D.
(Subwoofer Array Designer) spreadsheet and manual for four topologies,
without the polar/SPL prediction plots. Credit to Merlijn van Veen
(https://www.merlijnvanveen.nl/), and to Mauricio "Magu" Ramirez and Bob
"6o6" McCarthy, S.A.D.'s own credited inspiration. Sub 1 is always the
element closest to the audience ("front"); higher numbers sit further
back, except for Arc / Broadside Steering, which is symmetric about the
array's center -- see arc_steering and sub_positions_centered.

end_fire_arc_hybrid and gradient_arc_hybrid are this app's own extension,
not part of S.A.D.: End-Fire/Gradient front-rear pairs arranged as
arc-steered columns, combining Arc / Broadside Steering's horizontal
pattern control with each column's own front-to-back directivity. No
tutorial ground truth to verify these two against -- see their
docstrings and README.md.

physical_ellipse_layout and the depth_scale parameter on
_arc_column_delays_s / arc_steering / end_fire_arc_hybrid /
gradient_arc_hybrid were inspired by the Ellipse shape option in Rafael
Gomes Pereira's SubArray Vizualizer (BETA1.1d), a separate third-party
freeware calculator -- only its public interface was ever looked at
(its own calculation engine is deliberately hidden/password-protected
by its author), so the actual math here is this app's own derivation,
not a reimplementation. See README.md's Credits section.

floor_bounce is a direct port of Merlijn van Veen's floor_bounce_V1.1.xlsx
(Copyright 2014 Merlijn van Veen, All Rights Reserved,
https://www.merlijnvanveen.nl/) -- a single-source-to-single-point
ground-reflection comb filter calculation, unrelated to this file's own
multi-element array-steering math. See README.md's Credits section and
floor_bounce's own docstring.
"""
from dataclasses import dataclass
import cmath
import math

# Cramer (1993), JASA 93(5):2510-2516, "The variation of the specific heat
# ratio and the speed of sound in air with temperature, pressure, humidity,
# and CO2 concentration". Valid 0-30 degC, 75-102 kPa, xw <= 0.06, xc <= 0.01;
# accuracy <=300 ppm within that range.
_CRAMER_A0, _CRAMER_A1, _CRAMER_A2 = 331.5024, 0.603055, -0.000528
_CRAMER_A3, _CRAMER_A4, _CRAMER_A5 = 51.471935, 0.1495874, -0.000782
_CRAMER_A6, _CRAMER_A7, _CRAMER_A8 = -1.82e-7, 3.73e-8, -2.93e-10
_CRAMER_A9, _CRAMER_A10, _CRAMER_A11 = -85.20931, -0.228525, 5.91e-5
_CRAMER_A12, _CRAMER_A13 = -2.835149, -2.15e-13
_CRAMER_A14, _CRAMER_A15 = 29.179762, 0.000486

CO2_MOLE_FRACTION = 0.0004
"""Fixed standard-atmosphere default (~400 ppm) -- CO2 isn't exposed as an
app input; its effect on the result is negligible (well under 0.01 m/s)
at any realistic outdoor concentration."""


def saturation_vapor_pressure_pa(temp_c: float) -> float:
    """Davis (1992) saturation vapor pressure of water in air, Pa."""
    t_k = temp_c + 273.15
    return math.exp(1.2811805e-5 * t_k ** 2 - 1.9509874e-2 * t_k
                     + 34.04926034 - 6.3536311e3 / t_k)


def water_vapor_enhancement_factor(temp_c: float, pressure_pa: float) -> float:
    """Correction for water vapor deviating from ideal-gas behavior in
    air, per Cramer (1993)."""
    return 1.00062 + 3.14e-8 * pressure_pa + 5.6e-7 * temp_c ** 2


def water_vapor_mole_fraction(temp_c: float, pressure_pa: float, relative_humidity_pct: float) -> float:
    """Mole fraction of water vapor in air, xw, from relative humidity."""
    h = max(0.0, min(100.0, relative_humidity_pct)) / 100.0
    psv = saturation_vapor_pressure_pa(temp_c)
    f = water_vapor_enhancement_factor(temp_c, pressure_pa)
    return h * f * psv / pressure_pa


_ISA_P0, _ISA_T0, _ISA_LAPSE = 101325.0, 288.15, 0.0065
_ISA_G, _ISA_M, _ISA_R = 9.80665, 0.0289644, 8.3144598


def pressure_at_altitude_pa(altitude_m: float) -> float:
    """Atmospheric pressure at altitude_m above sea level, International
    Standard Atmosphere model. This is elevation only -- it doesn't
    account for day-to-day weather-driven pressure variation."""
    # The ISA troposphere model is only meaningful up to ~11 km, and the
    # Cramer fit far short of that; clamping the altitude itself (not just
    # the base of the power) keeps typed/loaded nonsense from producing a
    # finite-but-absurd speed of sound (e.g. 525 m/s at 30 km).
    altitude_m = max(-500.0, min(11000.0, altitude_m))
    base = 1.0 - _ISA_LAPSE * altitude_m / _ISA_T0
    return _ISA_P0 * base ** (_ISA_G * _ISA_M / (_ISA_R * _ISA_LAPSE))


def speed_of_sound(temp_c: float, relative_humidity_pct: float = 50.0, altitude_m: float = 0.0) -> float:
    """Speed of sound in air, m/s, via the Cramer (1993) equation --
    accounts for temperature, relative humidity, and altitude (through
    the resulting atmospheric pressure)."""
    p = pressure_at_altitude_pa(altitude_m)
    xw = water_vapor_mole_fraction(temp_c, p, relative_humidity_pct)
    xc = CO2_MOLE_FRACTION
    t = temp_c
    return (_CRAMER_A0 + _CRAMER_A1 * t + _CRAMER_A2 * t ** 2
            + (_CRAMER_A3 + _CRAMER_A4 * t + _CRAMER_A5 * t ** 2) * xw
            + (_CRAMER_A6 + _CRAMER_A7 * t + _CRAMER_A8 * t ** 2) * p
            + (_CRAMER_A9 + _CRAMER_A10 * t + _CRAMER_A11 * t ** 2) * xc
            + _CRAMER_A12 * xw ** 2
            + _CRAMER_A13 * p ** 2
            + _CRAMER_A14 * xc ** 2
            + _CRAMER_A15 * xw * p * xc)


@dataclass
class SubOutput:
    index: int
    delay_ms: float
    gain_db: float
    polarity_reversed: bool


def end_fire(n: int, spacing_m: float, speed_mps: float, gain_trim_db=None) -> list[SubOutput]:
    """Inline array, all facing the audience. The rearmost element is the
    time reference (0 delay); each element further forward is delayed by
    the propagation time across the elements behind it, so all elements
    arrive in phase toward the audience and cancel toward the rear."""
    trims = _trims(gain_trim_db, n)
    out = []
    for j in range(1, n + 1):
        delay_s = (n - j) * spacing_m / speed_mps
        out.append(SubOutput(j, delay_s * 1000.0, trims[j - 1], False))
    return out


def gradient_pair_delay_ms(transit_ms: float, alpha: float = 0.5) -> float:
    """Rear-element delay for a first-order differential (gradient) pair,
    generalizing the fixed cardioid case to the standard differential-
    microphone-array pattern family E(theta) = alpha + (1-alpha)*cos(theta)
    (theta measured from the front/on-axis direction):

        delay = transit_ms * alpha / (1 - alpha)

    transit_ms is the pair's own acoustic transit time (spacing_m /
    speed_mps, in ms) -- what gradient_cardioid used directly as its fixed
    delay before this generalization. Reversed polarity on the rear
    element (applied by the caller) is what turns this delay into a
    broadband null at theta_null = acos(alpha/(alpha-1)) for any alpha in
    [0, 1) -- verified by direct far-field superposition, not just the
    small-kd differential approximation the alpha formula itself is
    usually derived from (the null condition is exact at every
    frequency). alpha = 0.5 reproduces this app's original fixed cardioid
    exactly (delay = transit_ms, null at 180 deg); alpha = 0 gives a
    delay-free figure-8/dipole pair (null at 90 deg); alpha approaching 1
    approaches omni and needs impractically large delay for a fixed small
    spacing, so the UI keeps alpha below 1. Named UI presets (hypercardioid
    0.25, supercardioid 0.37, cardioid 0.5) are standard first-order
    differential-microphone-array values -- see README.md. Subcardioid
    (0.75) is a valid alpha but deliberately not a preset: unlike every
    other named value, it has no true null anywhere, so at real sub
    spacing across a real passband its pattern can fully invert rather
    than just lose depth -- see GRADIENT_PATTERN_ALPHA's comment in
    sad_realtime_osc.py."""
    if alpha >= 1.0:
        raise ValueError("alpha must be < 1.0 (1.0 is the unreachable omni limit)")
    return transit_ms * alpha / (1.0 - alpha)


def gradient_null_angle_deg(alpha: float):
    """Null angle (degrees off the front/on-axis direction) of the
    first-order pattern gradient_pair_delay_ms's alpha parameterizes --
    theta_null = acos(alpha/(alpha-1)), the inverse of
    alpha_from_null_angle_deg. Only defined for alpha in [0, 0.5]: above
    0.5 the pattern is subcardioid-and-wider, with no true null anywhere
    (see gradient_pair_delay_ms) -- returns None there. The null this
    angle describes is a full cone around the pair's own front-back axis
    (symmetric both sides, not one bearing) -- see README.md."""
    if alpha is None or alpha < 0.0 or alpha > 0.5:
        return None
    cos_null = max(-1.0, min(1.0, alpha / (alpha - 1.0)))
    return math.degrees(math.acos(cos_null))


def alpha_from_null_angle_deg(angle_deg: float):
    """Inverse of gradient_null_angle_deg: the alpha that places the
    first-order pattern's null at angle_deg (degrees off the front/
    on-axis direction), for angle_deg in [90, 180] -- the range
    reachable at all (below 90 would need a negative alpha, not a
    physically sensible differential-array weighting). Lets a broadband
    rejection null be aimed directly by angle -- e.g. at a noise-
    sensitive site's bearing off the array's own axis -- instead of via
    the less physically intuitive alpha parameter alone; this is the
    exact same broadband-exact construction as gradient_pair_delay_ms,
    just re-parameterized, not a new or different mechanism. Returns
    None outside [90, 180]."""
    if angle_deg is None or angle_deg < 90.0 or angle_deg > 180.0:
        return None
    cos_theta = math.cos(math.radians(angle_deg))
    denom = cos_theta - 1.0
    if denom == 0.0:
        return 0.0
    # Mathematically always in [0, 0.5] for angle_deg in [90, 180] -- clamp
    # away the floating-point noise that can otherwise push the 90 deg
    # case a hair below 0 (cos(90 deg) isn't exactly 0 in binary float).
    return max(0.0, min(0.5, cos_theta / denom))


def gradient_cardioid(pairs: int, spacing_m: float, speed_mps: float, gain_trim_db=None,
                       alpha: float = 0.5) -> list[SubOutput]:
    """Front/rear differential pairs. Front: 0 delay, normal polarity.
    Rear: delayed per gradient_pair_delay_ms(transit_ms, alpha), reversed
    polarity. alpha = 0.5 (default) is the original fixed cardioid,
    producing a broadband null directly behind each pair; other alpha
    values generalize the pattern to figure-8/hyper/supercardioid/
    subcardioid -- see gradient_pair_delay_ms."""
    n = pairs * 2
    trims = _trims(gain_trim_db, n)
    transit_ms = (spacing_m / speed_mps) * 1000.0
    delay_ms = gradient_pair_delay_ms(transit_ms, alpha)
    out = []
    for p in range(pairs):
        front_idx, rear_idx = p * 2 + 1, p * 2 + 2
        out.append(SubOutput(front_idx, 0.0, trims[front_idx - 1], False))
        out.append(SubOutput(rear_idx, delay_ms, trims[rear_idx - 1], True))
    return out


def _arc_radius_m(n: int, spacing_m: float, angle_deg: float) -> float:
    """Implicit arc radius of the delayed-horizontal-array model: adjacent
    elements angle_deg/(n-1) apart on the arc and spacing_m apart on the
    chord. 0.0 when there is no curvature (n <= 1 or angle_deg <= 0)."""
    if n <= 1 or angle_deg <= 0:
        return 0.0
    s = math.sin(math.radians(angle_deg) / (n - 1) / 2.0)
    return spacing_m / (2.0 * s) if abs(s) > 1e-9 else 0.0


def _fit_point_source(xs, path_m, seed):
    """Best-fit point source (lateral xp, distance behind dp > 0) for
    elements on a line at lateral positions xs whose delays, as path
    lengths path_m[i] = c*delay_i, should equal hypot(x_i - xp, dp) minus one
    common constant. Compass (pattern) search from `seed`, minimising the
    variance of that residual; returns (xp, dp, rms_residual_m)."""
    n = len(xs)

    def err(xp, dp):
        r = [math.hypot(x - xp, dp) - p for x, p in zip(xs, path_m)]
        m = sum(r) / n
        return sum((v - m) ** 2 for v in r)

    xp, dp = seed
    best = err(xp, dp)
    step = max(0.5, 0.1 * dp)
    for _ in range(400):
        if step < 1e-4:
            break
        for cx, cd in ((xp + step, dp), (xp - step, dp), (xp, dp + step), (xp, max(dp - step, 1e-3))):
            e = err(cx, cd)
            if e < best:
                best, xp, dp = e, cx, cd
                break
        else:
            step *= 0.5
    return xp, dp, math.sqrt(best / n)


def arc_virtual_source(n: int, spacing_m: float, angle_deg: float,
                        steer_deg: float = 0.0, depth_scale: float = 1.0):
    """Virtual point source of the delayed-horizontal-array model (Arc /
    Broadside Steering and the two Arc Hybrids' column-to-column
    curvature): (distance_behind_m, offset_toward_higher_m, fit_rms_m), or
    None when there's no curvature (angle 0 -- a flat line, or a steered
    plane wave, whose source is at infinity).

    It's the point P behind the line whose distances to the elements best
    match the delays actually applied (delay_i * c = |P - element_i| minus a
    constant), least-squares fitted to _arc_column_delays_s -- so Steer and
    Ellipse ratio are included exactly as they enter the delays, with no
    small-angle assumption. Independent of the speed of sound. The fit is
    not exact: the model's delays are an arc's sagitta profile, not true
    distances from a point, so fit_rms_m (rms path-length residual) says how
    good a point-source description it is -- small for gentle arcs, larger
    for wide arcs combined with heavy Steer. This app's own readout with no
    S.A.D. ground truth. Positive offset = toward the higher-numbered end,
    the side of the minimum-delay element; the beam itself aims the other
    way (see arc_steering). Measured from the array's centre line (hybrids:
    column geometry, ignoring the front/rear row offset)."""
    if not all(v is not None and math.isfinite(v) for v in (spacing_m, angle_deg, steer_deg, depth_scale)):
        return None
    radius = _arc_radius_m(n, spacing_m, angle_deg)
    if radius <= 0 or depth_scale <= 0:
        return None
    path_m = _arc_column_delays_s(n, spacing_m, angle_deg, 1.0, steer_deg, depth_scale)
    xs = [(i - (n - 1) / 2.0) * spacing_m for i in range(n)]
    rho = radius / depth_scale
    # A local search can land in a poor minimum (e.g. a heavily steered wide
    # arc that's really a near-plane-wave), so also start from a far-away
    # source and keep whichever fit is better.
    span = max((n - 1) * spacing_m, 1e-3)
    far = 20.0 * span
    far_offset = far * math.tan(math.radians(max(-89.0, min(89.0, steer_deg))))
    fits = [_fit_point_source(xs, path_m, seed)
            for seed in ((rho * math.sin(math.radians(steer_deg)), rho), (0.0, far), (far_offset, far))]
    offset, behind, rms = min(fits, key=lambda f: f[2])
    return behind, offset, rms


def physical_virtual_source_m(radius_m: float, ratio: float = 1.0):
    """Distance behind the centre element of the physical arc's centre of
    curvature, where the sound appears to come from: exactly radius_m for a
    true circle (Physical Horizontal Array -- every element is radius_m
    from it), radius_m/ratio at the vertex of an Ellipse (ratio
    scales the depth, so the curvature at the centre is 1/ratio times
    tighter). None if radius_m or ratio isn't positive."""
    if radius_m is None or radius_m <= 0 or ratio is None or ratio <= 0:
        return None
    return radius_m / ratio


def _arc_column_delays_s(n: int, spacing_m: float, angle_deg: float, speed_mps: float,
                          steer_deg: float = 0.0, depth_scale: float = 1.0) -> list[float]:
    """Per-column delay, seconds, for n columns spaced spacing_m apart in a
    straight line, delayed as if positioned on a physical arc spanning
    angle_deg (S.A.D.'s "delayed horizontal array"), optionally aimed
    off-center by steer_deg -- the shared core of arc_steering and the
    two Arc Hybrid topologies (end_fire_arc_hybrid, gradient_arc_hybrid),
    which layer this same column-to-column steering delay on top of each
    column's own internal front/rear delay. See arc_steering's docstring
    for the geometry and verification detail; this is that function's
    math extracted so the hybrids don't have to duplicate it. Always
    zero-referenced (min = 0 s), since a real delay line can't go
    negative.

    depth_scale is Ellipse mode's ratio (see physical_ellipse_layout,
    the same idea applied to a physical placement rather than a virtual
    delay curve): it scales only the curvature term (the sagitta,
    radius*(1-cos phi)), not the steer_depth term -- steering is a plain
    linear ramp across the line regardless of how deep the array's own
    virtual bow is, so it stays unscaled. depth_scale = 1.0 (default)
    reproduces the plain circle exactly."""
    if n <= 1 or (angle_deg <= 0 and steer_deg == 0):
        return [0.0] * n

    center = (n - 1) / 2.0
    radius = _arc_radius_m(n, spacing_m, angle_deg)
    d_phi = math.radians(angle_deg) / (n - 1) if angle_deg > 0 else 0.0

    steer_rad = math.radians(steer_deg)
    raw_delays_s = []
    for i in range(n):
        phi = (i - center) * d_phi
        depth = depth_scale * radius * (1.0 - math.cos(phi)) if radius else 0.0
        x = (i - center) * spacing_m
        steer_depth = -x * math.sin(steer_rad)
        raw_delays_s.append((depth + steer_depth) / speed_mps)

    zero = min(raw_delays_s)
    return [d - zero for d in raw_delays_s]


def arc_steering(n: int, spacing_m: float, angle_deg: float, speed_mps: float,
                  gain_trim_db=None, steer_deg: float = 0.0, depth_scale: float = 1.0) -> list[SubOutput]:
    """S.A.D.'s "delayed horizontal array": n elements physically in a
    straight line, delayed as if positioned on a physical arc spanning
    angle_deg. The pattern is symmetric -- minimum (0 ms) at the center
    element(s), increasing toward both edges -- not a one-directional
    ramp, matching the profile of S.A.D.'s own tutorial data (10 elements,
    0.94 m spacing, 71 deg arc -> delay 3.77/2.27/1.14/0.38/0.00 ms edge to
    center, mirrored). At c = 343 m/s this gives 3.66/2.22/1.12/0.38/0.00,
    up to ~0.11 ms (3 %) below the tutorial at the edge. The tutorial's
    inputs are rounded (which alone only reaches ~3.70 ms) and it most
    likely used c of about 340 m/s: c = 340 with 0.945 m / 71.5 deg gives
    3.73/2.27/1.15/0.38, within 0.04 ms everywhere. The tutorial's own c and
    exact inputs aren't known, so this is unverified beyond the shape.

    The angular step between adjacent elements is angle_deg/(n-1); the
    implicit arc radius is derived from that step and spacing_m via
    chord geometry (adjacent elements angle_deg/(n-1) apart, spacing_m
    apart on the chord). Each element's delay is then the sagitta
    (depth of bow relative to the center) of its own angular position on
    that arc, divided by the speed of sound.

    steer_deg optionally redirects the whole arc's aim off-center --
    e.g. for a venue that isn't symmetrical about the array's centerline
    -- without changing its coverage angle (FAR). It superimposes the
    standard linear delay-steering ramp (delay_i = -x_i*sin(steer)/c,
    x_i = (i - center)*spacing, i.e. sub 1 at NEGATIVE x -- the mirror of
    sub_positions_centered) on top of the arc's own curvature. Positive
    steer_deg makes the higher-numbered elements fire earlier, so the
    beam aims toward the LOWER-numbered end (sub 1), verified by far-field
    superposition; the minimum-delay element moves the other way, toward
    the higher-numbered end. (The Level taper's peak, arc_steered_aim_index,
    follows the beam, not the minimum-delay element.) The combined profile is
    then re-zeroed so the earliest element is still 0 ms, since a real
    delay line can't go negative.

    depth_scale is Ellipse mode's electronic equivalent of
    physical_ellipse_layout's ratio -- this topology is physically a
    straight line regardless (only the virtual curvature used for delay
    changes), so there's no placement/rotation to touch, just the delay
    curve's depth. 1.0 (default) reproduces the plain circle exactly --
    see _arc_column_delays_s."""
    trims = _trims(gain_trim_db, n)
    delays_s = _arc_column_delays_s(n, spacing_m, angle_deg, speed_mps, steer_deg, depth_scale)
    return [SubOutput(i + 1, delays_s[i] * 1000.0, trims[i], False) for i in range(n)]


def end_fire_arc_hybrid(n_columns: int, column_spacing_m: float, row_spacing_m: float,
                         angle_deg: float, speed_mps: float, gain_trim_db=None,
                         steer_deg: float = 0.0, depth_scale: float = 1.0) -> list[SubOutput]:
    """Arc / Broadside Steering, but every column is itself a front/rear
    End-Fire pair instead of a single element -- horizontal pattern
    control (arc steering across n_columns, see _arc_column_delays_s)
    combined with each column's own front-to-back directivity (End-Fire's
    forward reinforcement / rear cancellation). Kept 1:1 front:back per
    column -- this app does no polar/SPL prediction, so there's no way to
    verify an asymmetric front:back ratio against, unlike a plotting tool.

    Within a column, the rear element is the 0 ms reference and the front
    element carries an extra row_spacing_m/speed_mps on top -- same
    convention as end_fire's 2-element case -- added to that column's own
    arc-steering delay. Both elements in a column share the column's
    normal polarity (no cardioid null; see gradient_arc_hybrid for that).

    depth_scale is Ellipse mode's electronic depth ratio, same meaning
    and default as arc_steering's -- applied to the column-to-column
    curvature only, not the row_spacing_m front/rear offset.

    Returns 2*n_columns SubOutputs, ordered front/rear per column (odd =
    front, even = rear -- same pairing convention as gradient_cardioid)."""
    n = n_columns * 2
    trims = _trims(gain_trim_db, n)
    column_delays_s = _arc_column_delays_s(n_columns, column_spacing_m, angle_deg, speed_mps,
                                            steer_deg, depth_scale)
    row_delay_ms = row_spacing_m / speed_mps * 1000.0
    out = []
    for c in range(n_columns):
        front_idx, rear_idx = c * 2 + 1, c * 2 + 2
        base_ms = column_delays_s[c] * 1000.0
        out.append(SubOutput(front_idx, base_ms + row_delay_ms, trims[front_idx - 1], False))
        out.append(SubOutput(rear_idx, base_ms, trims[rear_idx - 1], False))
    return out


def gradient_arc_hybrid(n_columns: int, column_spacing_m: float, row_spacing_m: float,
                         angle_deg: float, speed_mps: float, gain_trim_db=None,
                         steer_deg: float = 0.0, depth_scale: float = 1.0,
                         alpha: float = 0.5) -> list[SubOutput]:
    """Arc / Broadside Steering, but every column is itself a front/rear
    Gradient (cardioid) pair instead of a single element -- horizontal
    pattern control (arc steering across n_columns) combined with each
    column's own broadband rear null (Gradient's front 0 ms/normal
    polarity, rear delayed/reversed). Kept 1:1 per column, same reasoning
    as end_fire_arc_hybrid.

    Within a column, front is the 0 ms/normal-polarity reference and rear
    carries an extra delay on top (gradient_pair_delay_ms(row transit
    time, alpha), reversed polarity -- same convention and same alpha
    generalization as gradient_cardioid's pair) added to that column's
    own arc-steering delay.

    depth_scale is Ellipse mode's electronic depth ratio, same meaning
    and default as arc_steering's -- applied to the column-to-column
    curvature only, not the row_spacing_m front/rear offset.

    Returns 2*n_columns SubOutputs, ordered front/rear per column, same
    convention as end_fire_arc_hybrid."""
    n = n_columns * 2
    trims = _trims(gain_trim_db, n)
    column_delays_s = _arc_column_delays_s(n_columns, column_spacing_m, angle_deg, speed_mps,
                                            steer_deg, depth_scale)
    row_transit_ms = row_spacing_m / speed_mps * 1000.0
    row_delay_ms = gradient_pair_delay_ms(row_transit_ms, alpha)
    out = []
    for c in range(n_columns):
        front_idx, rear_idx = c * 2 + 1, c * 2 + 2
        base_ms = column_delays_s[c] * 1000.0
        out.append(SubOutput(front_idx, base_ms, trims[front_idx - 1], False))
        out.append(SubOutput(rear_idx, base_ms + row_delay_ms, trims[rear_idx - 1], True))
    return out


def physical_horizontal_array(n: int, gain_trim_db=None) -> list[SubOutput]:
    """S.A.D.'s "physical horizontal array": n elements physically placed
    and rotated on a real arc. Every element is already equidistant from
    the arc's center of curvature, so no electronic delay or level
    compensation is needed -- confirmed by S.A.D.'s own tutorial (delay
    and level both exactly 0 for every element). All that's physically
    real here is where to place and aim each box; see
    physical_arc_layout for that."""
    trims = _trims(gain_trim_db, n)
    return [SubOutput(i + 1, 0.0, trims[i], False) for i in range(n)]


def _arc_point(radius_m: float, phi_deg: float, depth_scale: float = 1.0) -> tuple[float, float]:
    """(depth_m, lateral_m) for a point on a circular arc at angle phi_deg
    from center, with optional depth_scale ratio (Ellipse mode). Used by
    physical_arc_layout and physical_ellipse_layout to avoid duplicating the sagitta geometry."""
    phi = math.radians(phi_deg)
    return (-depth_scale * radius_m * (1.0 - math.cos(phi)), radius_m * math.sin(phi))


def physical_arc_layout(n: int, radius_m: float, angle_deg: float):
    """(depth_m, lateral_m, rotation_deg) for each of n elements placed on
    a real arc of radius_m spanning angle_deg, symmetric about the
    center -- element 1 at the most positive lateral position and
    rotation (same sign convention as sub_positions_centered). depth_m is
    <= 0 (set-back relative to the center element(s), which sit at the
    front of the arc). Verified exact against S.A.D.'s own tutorial (10
    elements, 70 deg arc, radius ~7.29 m derived from its lateral column
    -> element 1: depth -1.32 m, lateral 4.18 m, rotation 35.0 deg;
    element 5: -0.02 m, 0.49 m, 3.9 deg -- matches to the tutorial's
    displayed rounding)."""
    if n <= 1 or angle_deg <= 0:
        return [(0.0, 0.0, 0.0) for _ in range(n)]
    d_phi = angle_deg / (n - 1)
    center = (n - 1) / 2.0
    out = []
    for i in range(n):
        phi_deg = (center - i) * d_phi
        depth, lateral = _arc_point(radius_m, phi_deg)
        out.append((depth, lateral, phi_deg))
    return out


def physical_arc_chord_spacing(n: int, radius_m: float, angle_deg: float):
    """Straight-line (chord) distance between two physically adjacent
    elements on the arc from physical_arc_layout -- the actual physical
    gap the Sub box dimensions collision check needs for Physical
    Horizontal Array, since its elements aren't spaced by the Spacing
    field (that only applies to the straight-line topologies)."""
    if n <= 1:
        return None
    d_phi = angle_deg / (n - 1)
    return 2.0 * radius_m * math.sin(math.radians(d_phi) / 2.0)


def _trims(gain_trim_db, n: int) -> list[float]:
    """Normalize gain_trim_db list to exactly n elements, or raise ValueError."""
    if not gain_trim_db:
        return [0.0] * n
    if len(gain_trim_db) < n:
        raise ValueError(f"gain_trim_db has {len(gain_trim_db)} entries, need {n}")
    return gain_trim_db[:n]


def min_adjacent_chord(layout) -> float:
    """Smallest straight-line distance between two physically adjacent
    elements in a (depth_m, lateral_m, rotation_deg) layout list -- the
    physical-gap collision check for layouts (Ellipse)
    whose element-to-element spacing isn't constant like the plain
    circle's (physical_arc_chord_spacing), so it has to be measured
    directly from the actual placed coordinates instead of derived from
    a single angular step. None for fewer than 2 elements."""
    if len(layout) < 2:
        return None
    return min(
        math.hypot(b[0] - a[0], b[1] - a[1])
        for a, b in zip(layout, layout[1:]))


def max_adjacent_chord(layout) -> float:
    """Largest straight-line distance between two adjacent elements in a
    (depth_m, lateral_m, rotation_deg) layout list -- the widest gap, used
    by the Info panel's "spk dist" readouts for real layouts (Physical
    Horizontal Array), where Spacing isn't used. None for fewer than 2."""
    if len(layout) < 2:
        return None
    return max(
        math.hypot(b[0] - a[0], b[1] - a[1])
        for a, b in zip(layout, layout[1:]))


def layout_span_m(layout) -> float:
    """Largest distance between any two elements of a (depth_m, lateral_m,
    rotation_deg) layout list -- the Info panel's "array length" for real
    or freely placed layouts (Physical Horizontal Array, Manual). 0.0 for
    fewer than 2 elements."""
    pts = [(p[0], p[1]) for p in layout]
    return max((math.hypot(b[0] - a[0], b[1] - a[1])
                for i, a in enumerate(pts) for b in pts[i + 1:]), default=0.0)


def physical_ellipse_layout(n: int, radius_m: float, angle_deg: float, ratio: float = 1.0):
    """(depth_m, lateral_m, rotation_deg) for each of n elements placed on
    a real ELLIPTICAL arc -- physical_arc_layout generalized with a
    depth-scale ratio (b/a): lateral is unchanged (radius_m·sin phi, same
    as the circle, so the array still spans the same width for a given
    Spacing/Angle/count), and depth is scaled by `ratio` on top of the
    circle's own sagitta (radius_m·(1-cos phi)):

        depth = -ratio * radius_m * (1 - cos phi)

    ratio = 1.0 reproduces physical_arc_layout exactly (a true circle).
    ratio < 1 flattens the bow (shallower than a true circle of that
    radius); ratio > 1 exaggerates it. This app's own extension, not
    part of S.A.D. -- no tutorial ground truth to check it against,
    unlike the plain circle above.

    Rotation is always 0.0 here, unlike physical_arc_layout's phi_deg --
    a true ellipse's aim direction is the local tangent/normal, not the
    parametric angle, and by design this app doesn't compute that (subs
    are treated as omnidirectional enough at these frequencies that aim
    rotation isn't worth tracking for this shape)."""
    if n <= 1 or angle_deg <= 0:
        return [(0.0, 0.0, 0.0) for _ in range(n)]
    d_phi = angle_deg / (n - 1)
    center = (n - 1) / 2.0
    out = []
    for i in range(n):
        phi_deg = (center - i) * d_phi
        depth, lateral = _arc_point(radius_m, phi_deg, ratio)
        out.append((depth, lateral, 0.0))
    return out


def ellipse_ratio_from_far(far):
    """Depth-scale ratio (see physical_ellipse_layout) for venue-linked
    Ellipse mode: 1.0 (a full circle-equivalent bow) at FAR >= 1, where
    the plain circle already covers the venue fine -- shrinking
    proportionally to FAR itself below 1 (venue wider than it is deep),
    flattening the bow as the room gets relatively wider, approaching a
    flat line as FAR -> 0. Continuous at FAR = 1 (both branches give
    1.0) and, unlike arc_from_far, always defined for any FAR > 0 -- the
    point of Ellipse mode is exactly to cover the wide/shallow venues
    the plain circle can't (arc_from_far returns None below FAR = 1)."""
    if far is None or far <= 0:
        return None
    return min(1.0, far)


def angle_from_far_ellipse(far):
    """Arc angle for venue-linked Ellipse mode: identical to
    arc_from_far for FAR >= 1 (so Ellipse mode matches the plain circle
    exactly whenever the circle already has an answer), and pinned at
    this app's own maximum arc angle for FAR < 1, where
    arc_from_far has no solution at all -- a venue wider than it is deep
    needs (up to) the fullest spread this app allows; it's
    ellipse_ratio_from_far's shrinking ratio that actually adapts the
    bow depth to just how wide. Continuous at FAR = 1: arc_from_far(1)
    is already exactly MAX_ARC_ANGLE_DEG, matching the pinned branch below it."""
    if far is None or far <= 0:
        return None
    if far >= 1.0:
        return arc_from_far(far)
    return MAX_ARC_ANGLE_DEG


def progressive_line_positions(n: int, spacing_m: float, ratio: float = 1.0) -> list[float]:
    """Lateral position of each of n elements on a STRAIGHT line whose gaps
    widen toward both ends, in meters -- symmetric about the line's centre,
    element 1 at the most positive end (same convention as
    sub_positions_centered). Progressive Arc's placement. This app's own
    extension, not part of S.A.D. -- no tutorial ground truth.

    spacing_m is the gap at the centre of the line; `ratio` (>= 1.0) is the
    edge gap divided by the centre gap. The centre-most gap(s) are exactly
    spacing_m, the two edge gaps exactly ratio * spacing_m, linearly
    interpolated in between by distance from the centre. ratio = 1.0 gives
    sub_positions_centered exactly. The centre-most distance is 0 for an
    odd gap count (one middle gap) but 0.5 for an even one (two middle
    gaps), so the ramp runs from that nearest distance, not from 0. With 2
    or 3 elements every gap is both centre and edge: uniform spacing."""
    if n <= 1:
        return [0.0] * max(n, 0)
    ratio = max(1.0, ratio)
    gaps = n - 1
    centre_gap = (gaps - 1) / 2.0
    d_min = 0.0 if gaps % 2 else 0.5
    span = centre_gap - d_min
    if span <= 0 or ratio == 1.0:
        return sub_positions_centered(n, spacing_m)
    widths = [spacing_m * (1.0 + (ratio - 1.0) * (abs(g - centre_gap) - d_min) / span) for g in range(gaps)]
    raw = [0.0]
    for w in widths:
        raw.append(raw[-1] + w)
    mid = raw[-1] / 2.0
    # snap float residue at the centre to an exact 0 (no "-0.00" readouts)
    return [0.0 if abs(mid - p) < 1e-9 else mid - p for p in raw]


def _line_virtual_radius_m(lateral_m, angle_deg: float) -> float:
    """Radius of the virtual circle whose ends, at the line's two outermost
    elements, face +/- angle_deg/2: (half the line's length) / sin(angle/2).
    0.0 for no curvature (angle <= 0 or a line of zero length)."""
    if len(lateral_m) < 2 or angle_deg <= 0:
        return 0.0
    half = (max(lateral_m) - min(lateral_m)) / 2.0
    s = math.sin(math.radians(min(angle_deg, MAX_ARC_ANGLE_DEG)) / 2.0)
    return half / s if half > 0 and s > 1e-9 else 0.0


def _line_arc_delays_s(lateral_m, angle_deg: float, speed_mps: float,
                       steer_deg: float = 0.0, depth_scale: float = 1.0) -> list[float]:
    """Per-element delay, seconds, for elements at arbitrary lateral
    positions on a straight line, delayed as if they sat on a virtual
    circle (Progressive Arc's delay model). The circle is sized so the two
    outermost elements face +/- angle_deg/2 (_line_virtual_radius_m); each
    element's delay is the circle's bow depth at its own real position,
    R - sqrt(R^2 - u^2) with u measured from the line's centre, divided by
    c -- so delay follows the real (uneven) spacing rather than the
    element's index. Unlike _arc_column_delays_s, which places element i at
    an equal angular step on its arc, this uses the real position, so even
    at uniform spacing it differs slightly from Arc / Broadside Steering
    (identical in the small-angle limit).

    steer_deg and depth_scale mean what they do in _arc_column_delays_s:
    steering adds the linear ramp u*sin(steer) (positive steer delays the
    sub-1 end, so the beam aims toward sub 1), and depth_scale (Ellipse
    ratio) scales only the curvature term. Zero-referenced (min = 0 s)."""
    n = len(lateral_m)
    if n <= 1 or (angle_deg <= 0 and steer_deg == 0):
        return [0.0] * n
    centre = (max(lateral_m) + min(lateral_m)) / 2.0
    radius = _line_virtual_radius_m(lateral_m, angle_deg)
    steer = math.sin(math.radians(steer_deg))
    raw = []
    for y in lateral_m:
        u = y - centre
        bow = depth_scale * (radius - math.sqrt(max(radius * radius - u * u, 0.0))) if radius else 0.0
        raw.append((bow + u * steer) / speed_mps)
    zero = min(raw)
    return [d - zero for d in raw]


def progressive_arc(n: int, spacing_m: float, ratio: float, angle_deg: float, speed_mps: float,
                    gain_trim_db=None, steer_deg: float = 0.0, depth_scale: float = 1.0) -> list[SubOutput]:
    """Progressive Arc: n elements in a straight line with gaps widening
    toward both ends (progressive_line_positions: centre gap spacing_m,
    edge gap ratio * spacing_m), delayed so the line behaves like an arc
    spanning angle_deg (_line_arc_delays_s). Steer and Ellipse depth_scale
    work as in arc_steering. Physically a straight line: depth 0 and
    rotation 0 for every element. This app's own extension, not part of
    S.A.D. -- no tutorial ground truth. Up to 0.10.0 Progressive Arc was a
    physical curved arc (non-uniform angular steps, rotation, zero delay)."""
    trims = _trims(gain_trim_db, n)
    lateral = progressive_line_positions(n, spacing_m, ratio)
    delays_s = _line_arc_delays_s(lateral, angle_deg, speed_mps, steer_deg, depth_scale)
    return [SubOutput(i + 1, delays_s[i] * 1000.0, trims[i], False) for i in range(n)]


def progressive_aim_index(n: int, spacing_m: float, ratio: float, angle_deg: float, steer_deg: float) -> float:
    """Progressive Arc's version of arc_steered_aim_index: the continuous
    element index (0..n-1) where the Level taper peaks, on the side the
    beam is steered toward. Positive steer aims the beam toward sub 1 (the
    most positive lateral position), so the peak sits at lateral
    u* = +R*sin(steer) from the line's centre -- the mirror of the
    minimum-delay point -- clamped to the line's ends and turned into an
    index by linear interpolation between the real (uneven) positions.
    Same edge rules as arc_steered_aim_index when there is no curvature.
    An approximation for the taper only, like arc_steered_aim_index; not a
    derived optimum."""
    centre_index = (n - 1) / 2.0
    if n <= 1:
        return centre_index
    lateral = progressive_line_positions(n, spacing_m, ratio)
    radius = _line_virtual_radius_m(lateral, angle_deg)
    if radius <= 0:
        if steer_deg > 0:
            return 0.0
        if steer_deg < 0:
            return float(n - 1)
        return centre_index
    half = math.radians(angle_deg) / 2.0
    phi = max(-half, min(half, math.radians(steer_deg)))
    target = radius * math.sin(phi)
    # lateral runs from most positive (sub 1) down to most negative
    if target >= lateral[0]:
        return 0.0
    if target <= lateral[-1]:
        return float(n - 1)
    for i in range(n - 1):
        a, b = lateral[i], lateral[i + 1]
        if a >= target >= b:
            return i + (a - target) / (a - b) if a != b else float(i)
    return centre_index


def progressive_virtual_source(n: int, spacing_m: float, ratio: float, angle_deg: float,
                               steer_deg: float = 0.0, depth_scale: float = 1.0):
    """arc_virtual_source for Progressive Arc: (distance_behind_m,
    offset_toward_higher_m, fit_rms_m) of the point source best matching
    _line_arc_delays_s at the real (uneven) positions, or None with no
    curvature. Same fit and sign conventions as arc_virtual_source."""
    if not all(v is not None and math.isfinite(v) for v in (spacing_m, ratio, angle_deg, steer_deg, depth_scale)):
        return None
    lateral = progressive_line_positions(n, spacing_m, ratio)
    radius = _line_virtual_radius_m(lateral, angle_deg)
    if radius <= 0 or depth_scale <= 0:
        return None
    path_m = _line_arc_delays_s(lateral, angle_deg, 1.0, steer_deg, depth_scale)
    xs = [-y for y in lateral]  # arc_virtual_source's x: sub 1 at the negative end
    rho = radius / depth_scale
    span = max(max(xs) - min(xs), 1e-3)
    far = 20.0 * span
    far_offset = far * math.tan(math.radians(max(-89.0, min(89.0, steer_deg))))
    fits = [_fit_point_source(xs, path_m, seed)
            for seed in ((rho * math.sin(math.radians(steer_deg)), rho), (0.0, far), (far_offset, far))]
    offset, behind, rms = min(fits, key=lambda f: f[2])
    return behind, offset, rms


def forward_aspect_ratio(angle_deg: float):
    """FAR = 1 / sin(angle/2) -- the depth:width ratio McCarthy/S.A.D. use to
    characterize an arc's coverage angle. Undefined (returns None) at 0 deg."""
    s = math.sin(math.radians(angle_deg) / 2.0)
    return None if abs(s) <= 1e-9 else 1.0 / s


def far_from_venue(length_m: float, width_m: float):
    """FAR = venue length (throw/depth, front-to-back) / venue width
    (coverage, side-to-side) -- per S.A.D.'s own tutorial: a 25 x 50 m
    audience area (50 m deep, 25 m wide) gives FAR = 50/25 = 2.00."""
    if not width_m or width_m <= 0 or length_m is None:
        return None
    return length_m / width_m


def arc_from_far(far):
    """Inverse of forward_aspect_ratio: arc = 2*asin(1/FAR). None if FAR < 1
    (no single arc angle covers a venue wider than it is deep)."""
    if far is None or far < 1:
        return None
    return math.degrees(2.0 * math.asin(1.0 / far))


def freq_at_wavelength_fraction(distance_m: float, speed_mps: float, fraction: float):
    """Frequency at which `fraction` of a wavelength equals distance_m
    (e.g. fraction=0.5 -> the frequency where spacing = 1/2 wavelength)."""
    if distance_m <= 0:
        return None
    return fraction * speed_mps / distance_m


def spacing_at_wavelength_fraction(freq_hz: float, speed_mps: float, fraction: float):
    """Spacing at which `fraction` of a wavelength equals the period of
    freq_hz -- the S.A.D. rule of thumb: 1/2 wavelength for horizontal
    (arc) arrays, 1/4 wavelength for end-fire and gradient, evaluated at
    the top of the sub's passband."""
    if freq_hz <= 0:
        return None
    return fraction * speed_mps / freq_hz


def grating_lobe_max_spacing_m(freq_hz: float, speed_mps: float, steer_deg: float = 0.0):
    """Maximum element spacing that keeps a grating lobe out of visible
    space, per the phased-array-antenna criterion

        d < lambda / (1 + |sin(steer_deg)|)

    evaluated at freq_hz (the top of the sub passband) and the array's
    current electronic Steer angle off broadside -- the rigorous,
    steer-dependent counterpart to the fixed 1/2 wavelength rule of thumb
    spacing_at_wavelength_fraction already applies to Arc / Broadside
    Steering (this app's own Steer superimposes exactly the linear
    delay-steering ramp this criterion assumes; see _arc_column_delays_s's
    steer_depth term). At steer_deg = 0 this gives a full wavelength --
    looser than the 1/2 wavelength rule of thumb, which is a
    comb-filtering guideline, not a hard grating-lobe limit -- and
    tightens smoothly as Steer moves off-centre, down to 1/2 wavelength
    at the +/-90 deg extreme. This only accounts for the Steer offset,
    not the additional local curvature of a wide Arc angle itself (a
    curved array's own edge elements have a steeper local delay gradient
    than its center) -- deliberately scoped to Steer alone, the one
    input the existing spacing rule ignored entirely; see README.md."""
    if not freq_hz or freq_hz <= 0 or not speed_mps or speed_mps <= 0:
        return None
    wavelength = speed_mps / freq_hz
    return wavelength / (1.0 + abs(math.sin(math.radians(steer_deg))))


GAIN_OSC_SLOPE = 165.0
GAIN_OSC_MAX_DB = 18.0
GAIN_OSC_FLOOR_DB = -144.0
"""Bottom of the usable range (top is GAIN_OSC_MAX_DB, +18 dB). Rounded
from a hardware measurement: dialing in an extreme low value (tested at
-638 dB) clamped to a -143.9 dB readback, not true -inf -- close to the
~144.5 dB noise floor of 24-bit audio, and almost certainly the box's own
finite stand-in for -inf. The pure log curve never actually reaches x=0.0
for any finite dB, so below this floor we clamp directly instead of
following the curve down further than the hardware itself does. (A
0 dB entry reading back ~-0.1 dB is normal step-resolution quantization,
not something the curve needs to account for.)"""


def gain_db_to_osc(gain_db) -> float:
    """dB -> normalized 0.0-1.0 OSC fader value, calibrated to 1.0 = +18 dB,
    ~0.778 = 0 dB (unity): dB = 165*log10(x) + 18, so x = 10^((dB-18)/165).
    None, -inf, NaN, or anything at/below the -144 dB floor maps to exactly
    0.0; the result is clamped to [0, 1]."""
    if gain_db is None or math.isnan(gain_db) or gain_db <= GAIN_OSC_FLOOR_DB:
        return 0.0
    if gain_db >= GAIN_OSC_MAX_DB:
        return 1.0
    return 10.0 ** ((gain_db - GAIN_OSC_MAX_DB) / GAIN_OSC_SLOPE)


def osc_to_gain_db(x: float) -> float:
    """Inverse of gain_db_to_osc. 0.0, None, NaN, or anything <= 0 maps to
    the -144 dB floor, matching how the real box reports it -- not -inf."""
    if x is None or math.isnan(x) or x <= 0:
        return GAIN_OSC_FLOOR_DB
    return GAIN_OSC_SLOPE * math.log10(min(1.0, x)) + GAIN_OSC_MAX_DB


def manual(n: int, delays_ms, gains_db, polarities) -> list[SubOutput]:
    if min(len(delays_ms), len(gains_db), len(polarities)) < n:
        raise ValueError(f"manual() needs {n} delays, gains and polarities")
    return [SubOutput(i + 1, delays_ms[i], gains_db[i], polarities[i]) for i in range(n)]


def _focus_delays_ms(n: int, spacing_m: float, x_m: float, y_m: float, speed_mps: float) -> list[float]:
    """Delay, ms, for n elements to focus at point (x_m, y_m) via
    time-alignment -- shared core of focus_point and avoid_point."""
    if n <= 0:
        return []
    lateral = sub_positions_centered(n, spacing_m)
    distances = [math.hypot(x_m, y_m - pos_y) for pos_y in lateral]
    max_d = max(distances)
    return [delay_ms_for_distance(max_d - d, speed_mps) for d in distances]


def focus_point(n: int, spacing_m: float, focus_x_m: float, focus_y_m: float,
                 speed_mps: float, gain_trim_db=None) -> list[SubOutput]:
    """Near-field acoustic focusing ("Destruction Mode"): n elements in a
    straight line (same physical layout as Arc / Broadside Steering --
    evenly spaced, centered, sub_positions_centered's convention, all at
    depth 0), delayed so every element's contribution arrives at one
    target point (focus_x_m, focus_y_m -- focus_x_m out in front of the
    line, focus_y_m lateral offset from its center) at the same instant,
    for maximum constructive buildup there.

    delay_i = (max_j distance_j - distance_i) / speed_mps -- the element
    closest to the focus point (shortest travel time) is delayed the
    most, since it has to "wait" for the sound from farther elements to
    also arrive; the single farthest element is the 0 ms reference, same
    zero-referencing idea as delays_from_depth. This is standard
    near-field beamforming/focusing, not a S.A.D. topology -- this app's
    own extension, verifiable directly from geometry (no tutorial ground
    truth needed: it's exact by construction, not an approximation)."""
    trims = _trims(gain_trim_db, n)
    delays_ms = _focus_delays_ms(n, spacing_m, focus_x_m, focus_y_m, speed_mps)
    return [SubOutput(i + 1, delays_ms[i], trims[i], False) for i in range(n)]


def avoid_point(n: int, spacing_m: float, avoid_x_m: float, avoid_y_m: float,
                 speed_mps: float, gain_trim_db=None) -> list[SubOutput]:
    """The destructive twin of focus_point ("Protection Mode"): n elements
    in the identical physical layout (straight line, evenly spaced,
    centered, all at depth 0), delayed by focus_point's own exact
    time-alignment law -- every element's contribution still arrives at
    the target point at the same instant, frequency-independent, exact
    by construction from geometry alone -- but with alternating polarity
    (odd index normal, even index reversed, same convention as
    gradient_cardioid's front/rear pairing) instead of focus_point's
    all-normal polarity, so the aligned arrivals cancel instead of add.

    This is the same "delay-align, then invert half" trick that already
    makes gradient_cardioid's rear null exact at every frequency, not a
    new or different mechanism -- see gradient_pair_delay_ms's docstring
    for the underlying far-field superposition argument (the null
    condition here is even simpler: equal-magnitude opposite-polarity
    contributions arriving at the *same instant* cancel exactly,
    regardless of frequency, with no delay term to solve for).

    For even n this needs no gain correction: n/2 elements normal and
    n/2 reversed, equal amplitude, sum to exactly zero at the target. For
    odd n, the extra unpaired element goes to the normal (odd-index)
    group, so that group is one element larger -- it gets attenuated by
    20*log10(n_reversed/n_normal) dB so both groups' total linear
    amplitude still match exactly. gain_trim_db, if given, is added on
    top of (not instead of) this balancing correction.

    Honesty note, same standard as focus_point's own "exact by
    construction" claim: this is exact in arrival-time/phase terms, not
    an SPL/amplitude-spreading model -- this app has no polar/SPL
    prediction at all, so real cancellation depth at the target also
    depends on each element's actual level actually arriving there
    (near-field distance-spreading differences across a physically
    spread-out array aren't modeled). Treat the target as where the
    array's phase is exactly opposed, not as a guaranteed real-world SPL
    floor -- cross-check a heavy reliance on this against measurement or
    a prediction tool, same advice as the taper cost readout gives for
    heavy tapers."""
    trims = _trims(gain_trim_db, n)
    if n <= 0:
        return []
    delays_ms = _focus_delays_ms(n, spacing_m, avoid_x_m, avoid_y_m, speed_mps)

    n_normal = (n + 1) // 2
    n_reversed = n // 2
    balance_db = 20.0 * math.log10(n_reversed / n_normal) if n_reversed > 0 else 0.0

    out = []
    for i in range(n):
        idx = i + 1
        reversed_pol = (idx % 2 == 0)
        correction = 0.0 if reversed_pol else balance_db
        out.append(SubOutput(idx, delays_ms[i], trims[i] + correction, reversed_pol))
    return out


def delays_from_depth(x_values_m, speed_mps: float) -> list[float]:
    """Per-element delay, ms, for elements freely placed at the given
    depth positions (X: front-to-back, larger/less-negative = closer to
    the audience -- same sign convention as physical_arc_layout's depth).
    Aligns every element as a plane wave arriving from the front: the
    rearmost placed element (min X) is the 0 ms reference, generalizing
    End-Fire's "rearmost = reference" to arbitrary free placement instead
    of a fixed line. Lateral (Y) offset doesn't affect delay in this
    far-field model -- a plane wave arriving square-on has equal phase
    across Y at a given depth."""
    if not x_values_m:
        return []
    min_x = min(x_values_m)
    return [(x - min_x) / speed_mps * 1000.0 for x in x_values_m]


def total_delay_ms(delay_ms: float, group_delay_ms: float) -> float:
    """Per-sub delay plus a uniform group delay applied to the whole array
    -- e.g. aligning the sub array's total delay to the mains."""
    return delay_ms + group_delay_ms


def total_gain_db(gain_db: float, group_level_db: float) -> float:
    """Per-sub gain trim plus a uniform group level applied to the whole
    array -- e.g. trimming the entire sub array relative to the mains."""
    return gain_db + group_level_db


def effective_polarity(polarity_reversed: bool, group_inverted: bool) -> bool:
    """A sub's own topology-computed polarity, flipped again if the group
    polarity toggle is set to Inverted."""
    return polarity_reversed != group_inverted


def delay_ms_for_distance(distance_m: float, speed_mps: float) -> float:
    """Time for sound to travel distance_m, in ms -- lets group delay be
    entered as a physical distance (e.g. the subs sit 15 m closer to FOH
    than the mains) instead of typing milliseconds directly."""
    return distance_m / speed_mps * 1000.0


def distance_for_delay_ms(delay_ms: float, speed_mps: float) -> float:
    """Inverse of delay_ms_for_distance."""
    return delay_ms / 1000.0 * speed_mps


def delay_samples(delay_ms: float, sample_rate_hz: float) -> int:
    """Delay in samples at a given DSP clock rate, rounded to the nearest
    integer sample -- the unit many DSP delay lines are actually set in."""
    return round(delay_ms / 1000.0 * sample_rate_hz)


def required_group_delay_ms(mains_distance_m: float, mains_delay_ms: float,
                             sub_distance_m: float, speed_mps: float) -> float:
    """Group delay that makes the sub array's arrival at FOH match the
    mains array's arrival at FOH, given each array's distance to FOH (from
    its own reference point -- for subs, the front row) and whatever
    electrical delay is already applied to the mains.

    arrival time = electrical delay + distance / speed of sound, so
    solving mains_delay + mains_distance/c = group_delay + sub_distance/c
    for group_delay gives:

        group_delay = mains_delay + (mains_distance - sub_distance) / c

    A negative result means the subs are already farther from FOH than
    the mains -- there's no positive sub delay that fixes that; the mains
    would need delaying instead."""
    return mains_delay_ms + (mains_distance_m - sub_distance_m) / speed_mps * 1000.0


def spacing_clearance_m(spacing_m: float, box_dimension_m: float) -> float:
    """Physical clearance between adjacent boxes along the array axis:
    spacing minus the box's own dimension on that axis (width for a
    side-by-side arc/broadside line, depth for a front-to-back end-fire
    or gradient stack). Positive = gap between boxes, negative = they'd
    physically overlap at that spacing."""
    return spacing_m - box_dimension_m


def sub_positions(n: int, spacing_m: float) -> list[float]:
    """Depth of each of n End-Fire elements, in meters: element 1 (the
    front, most delayed) at 0 and each further element set back by
    spacing_m, so 0, -s, -2s, ... -- the same sign convention as every
    other depth here (physical_arc_layout, the Arc Hybrids, Manual's
    delays_from_depth): larger = closer to the audience. S.A.D.'s output
    sheet lists the same distances as positive values counted from element
    1; up to 0.10.0 this app did too, which made End-Fire's depth run the
    opposite way to every other topology's."""
    return [-i * spacing_m + 0.0 for i in range(n)]


def sub_positions_centered(n: int, spacing_m: float) -> list[float]:
    """Position of each of n inline elements relative to the array's own
    center, in meters -- symmetric about 0, sub 1 at the most positive
    end. This is the "delayed horizontal array" (Arc) convention: matches
    S.A.D.'s own tutorial output sheet, e.g. n=10, spacing=0.94 m gives
    +4.23, +3.29, +2.35, +1.41, +0.47, -0.47, -1.41, -2.35, -3.29, -4.23
    (evenly spaced by spacing_m throughout, symmetric about 0)."""
    center = (n - 1) / 2.0
    return [(center - i) * spacing_m for i in range(n)]


def sub_positions_gradient(pairs: int, spacing_m: float) -> list[float]:
    """Front/rear depth per pair: front=0, rear=-spacing_m (set back, same
    sign convention as sub_positions and sub_positions_arc_hybrid_depth) --
    same numbers for every pair, since pairs sit side by side at the same
    depth."""
    out = []
    for _ in range(pairs):
        out.extend([0.0, -spacing_m + 0.0])
    return out


def sub_positions_arc_hybrid_lateral(n_columns: int, column_spacing_m: float) -> list[float]:
    """Lateral (Y) position for the Arc Hybrid topologies -- each column's
    centered lateral position (sub_positions_centered), repeated twice
    since the front and rear element of a column share the same lateral
    position, differing only in depth (same reasoning as
    sub_positions_gradient's side-by-side pairing, just centered on the
    array like Arc / Broadside Steering instead of laid out end to end)."""
    out = []
    for y in sub_positions_centered(n_columns, column_spacing_m):
        out.extend([y, y])
    return out


def sub_positions_arc_hybrid_depth(n_columns: int, row_spacing_m: float) -> list[float]:
    """Depth (X) position for the Arc Hybrid topologies -- front row at 0
    (closest to the audience), rear row at -row_spacing_m, repeated per
    column -- same sign convention as End-Fire / Physical Horizontal
    Array's X (<= 0, set-back relative to the front)."""
    out = []
    for _ in range(n_columns):
        out.extend([0.0, -row_spacing_m])
    return out


def array_length(n: int, spacing_m: float) -> float:
    """Total span of a linear (n-1)-gap array, in meters -- S.A.D.'s
    "array length" info-panel value."""
    return max(n - 1, 0) * spacing_m


LEVEL_TAPER_WINDOWS = ["Uniform", "Hann", "Hamming", "Blackman", "Bartlett", "Welch",
                       "Blackman-Harris", "Nuttall", "Flat Top", "Chebyshev", "Taylor"]

PARAMETRIC_TAPER_WINDOWS = ("Chebyshev", "Taylor")
"""Windows that need an extra sidelobe-level (dB) design parameter, unlike
the other LEVEL_TAPER_WINDOWS -- computed as a whole discrete n-point array
(_chebyshev_weights / _taylor_weights) rather than sampled from a
continuous shape function of position like _window_shape's windows, and
mapped to gain trim by a literal 20*log10(w/peak) (level_taper_db) instead
of the linear 0..-max_atten_db remap the other windows use, since their
whole point is that the dB parameter *is* the actual sidelobe level, not
an arbitrary edge-attenuation target."""

_TAYLOR_NBAR = 4
"""Number of nearly-equal-level near-in sidelobes for the Taylor window --
fixed rather than exposed as a second UI parameter (matches SciPy's and
MATLAB's own default), so Taylor only needs the same one sidelobe-level
(dB) control Chebyshev does."""

_TAPER_FLOOR_LINEAR = 1e-9
"""Floor for log operations in level_taper_db: -180 dB."""

_COSINE_SUM_COEFFS = {
    "Hann": (0.5, 0.5),
    "Hamming": (0.54, 0.46),
    "Blackman": (0.42, 0.5, 0.08),
    "Blackman-Harris": (0.35875, 0.48829, 0.14128, 0.01168),
    "Nuttall": (0.355768, 0.487396, 0.144232, 0.012604),
    "Flat Top": (0.21557895, 0.41663158, 0.277263158, 0.083578947, 0.006947368),
}
"""Cosine-sum window coefficients: a[0] + a[1]*cos(pi*u) + a[2]*cos(2*pi*u) + ..."""

MAX_ARC_ANGLE_DEG = 180.0
"""Maximum arc angle, degrees -- venues wider than they are deep use Ellipse mode."""


def _dft_real(seq) -> list[float]:
    """Real part of the DFT of a complex sequence (X[k] = sum_m
    seq[m]*exp(-2j*pi*k*m/n)), by direct summation with precomputed twiddle
    factors -- O(n^2) but with reduced constant factor. No numpy/scipy
    dependency; used only by _chebyshev_weights' frequency-sampling
    construction."""
    n = len(seq)
    tw = [cmath.exp(-2j * math.pi * t / n) for t in range(n)]
    out = []
    for k in range(n):
        s = sum(seq[m] * tw[(k * m) % n] for m in range(n))
        out.append(s.real)
    return out


def _chebyshev_weights(n: int, sidelobe_db: float) -> list[float]:
    """Dolph-Chebyshev window, n points, equal-ripple sidelobes
    sidelobe_db below the main lobe -- the standard frequency-sampling
    construction (Dolph 1946): evaluate the Chebyshev polynomial of order
    n-1 on n frequency samples, inverse-DFT back to the element domain,
    normalize to peak 1.0. A pure-Python port of SciPy's
    scipy.signal.windows.chebwin (sym=True case), verified against it by
    reconstructing the array factor and confirming every sidelobe lands
    at exactly -sidelobe_db (e.g. n=16, 30 dB -> every sidelobe peak
    -30.00 dB, to 2 decimal places, across a full +/-90 deg sweep).
    Gives the narrowest possible main lobe for that sidelobe level --
    the reason this taper exists at all; see README.md."""
    if n <= 1:
        return [1.0] * n
    order = n - 1.0
    beta = math.cosh(1.0 / order * math.acosh(10.0 ** (abs(sidelobe_db) / 20.0)))
    p = []
    for k in range(n):
        x = beta * math.cos(math.pi * k / n)
        if x > 1:
            val = math.cosh(order * math.acosh(x))
        elif x < -1:
            val = (2 * (n % 2) - 1) * math.cosh(order * math.acosh(-x))
        else:
            val = math.cos(order * math.acos(x))
        p.append(val)
    if n % 2:
        full = _dft_real(p)
        n2 = (n + 1) // 2
        w_head = full[:n2]
        w = list(reversed(w_head[1:n2])) + w_head
    else:
        p_shifted = [p[k] * cmath.exp(1j * math.pi * k / n) for k in range(n)]
        full = _dft_real(p_shifted)
        n2 = n // 2 + 1
        w_tail = full[1:n2]
        w = list(reversed(w_tail)) + w_tail
    peak = max(w)
    if peak <= 0:
        return [1.0] * n
    return [wi / peak for wi in w]


def _taylor_weights(n: int, sidelobe_db: float, nbar: int = _TAYLOR_NBAR) -> list[float]:
    """Taylor window, n points: approximates Dolph-Chebyshev's constant
    sidelobe_db-down sidelobe level for the nbar near-in sidelobes, then
    lets the pattern taper off further out instead of holding dead level
    all the way to +/-90 deg (Taylor 1955) -- the SAR/radar-community
    successor to Chebyshev, standard wherever a slightly wider main lobe
    is worth trading for less total sidelobe energy. Pure-Python port of
    SciPy's scipy.signal.windows.taylor (sym=True, norm=True); see
    Carrara/Goodman/Majewski, "Spotlight Synthetic Aperture Radar", App.
    D.2 for the reference algorithm."""
    if n <= 1:
        return [1.0] * n
    b = 10.0 ** (abs(sidelobe_db) / 20.0)
    a = math.acosh(b) / math.pi
    s2 = nbar ** 2 / (a ** 2 + (nbar - 0.5) ** 2)
    ma = list(range(1, nbar))
    m2 = [m * m for m in ma]
    signs = [1.0 if i % 2 == 0 else -1.0 for i in range(len(ma))]
    f_m = []
    for mi in range(len(ma)):
        numer = signs[mi]
        for mj in range(len(ma)):
            numer *= (1.0 - m2[mi] / s2 / (a ** 2 + (ma[mj] - 0.5) ** 2))
        denom = 1.0
        for mj in range(len(ma)):
            if mj != mi:
                denom *= (1.0 - m2[mi] / m2[mj])
        f_m.append(numer / (2.0 * denom))

    def w_of(x):
        total = 1.0
        for mi, m in enumerate(ma):
            total += 2.0 * f_m[mi] * math.cos(2.0 * math.pi * m * (x - n / 2.0 + 0.5) / n)
        return total

    w = [w_of(float(k)) for k in range(n)]
    center = w_of((n - 1) / 2.0)
    if center == 0:
        return w
    return [wi / center for wi in w]


def _window_shape(u: float, window: str) -> float:
    """Classic DSP window shapes, as a function of position u in [-1, 1]
    (0 = the window's peak, +/-1 = its outer edge) rather than a discrete
    index -- algebraically identical to the textbook index-based formulas
    (window_weights uses these at u = 2k/(n-1) - 1, the array's evenly
    spaced element positions), but usable at an arbitrary, not
    necessarily evenly-spaced or centered, position -- needed to re-center
    the window off the array's physical middle for steered_window_weights."""
    if window == "Uniform":
        return 1.0
    if window == "Bartlett":
        return 1.0 - abs(u)
    if window == "Welch":
        return 1.0 - u * u
    if window in _COSINE_SUM_COEFFS:
        coeffs = _COSINE_SUM_COEFFS[window]
        return sum(a * math.cos(k * math.pi * u) for k, a in enumerate(coeffs))
    raise ValueError(f"unknown window: {window!r}")


def window_weights(n: int, window: str, sidelobe_db: float = 30.0) -> list[float]:
    """Window shape across n elements, normalized 0-1 with 1 at the
    center element(s) -- for the 9 classic DSP windows (0 at the two
    edge elements, every one but Uniform), sampled from _window_shape's
    continuous formula; for Chebyshev/Taylor (PARAMETRIC_TAPER_WINDOWS),
    computed as a whole discrete n-point array by _chebyshev_weights /
    _taylor_weights instead, using sidelobe_db as their one extra design
    parameter (ignored for every other window). Standard array-theory
    sidelobe-control windows -- same idea as S.A.D.'s "level tapering",
    generalized beyond its original unparameterized set."""
    if window in PARAMETRIC_TAPER_WINDOWS:
        if window == "Chebyshev":
            return _chebyshev_weights(n, sidelobe_db)
        return _taylor_weights(n, sidelobe_db)
    if n <= 1:
        return [1.0] * n
    denom = n - 1
    return [_window_shape(2.0 * k / denom - 1.0, window) for k in range(n)]


def _interp_shape(weights: list[float], u: float) -> float:
    """Piecewise-linear interpolation of a discrete n-point window
    (weights, implicitly sampled at u_k = 2k/(n-1) - 1, k = 0..n-1) at an
    arbitrary position u in [-1, 1] (clamped if outside) -- lets a
    discrete, whole-array-constructed window (Chebyshev/Taylor, which
    have no continuous formula of their own the way _window_shape's
    windows do) be treated as an evaluable shape function the same way
    those are, so steered_window_weights' re-centering can apply to them
    too instead of leaving them un-steered. This is the same honesty
    trade-off arc_steered_aim_index and steered_window_weights already
    make for the other 9 windows -- a reasonable, bounded approximation
    (re-sampling a Chebyshev-optimal array off-center forfeits its exact
    equal-ripple property, same as those windows' own steering was never
    claimed to be optimal either), not a derived or verified result."""
    n = len(weights)
    if n <= 1:
        return weights[0] if weights else 1.0
    u = max(-1.0, min(1.0, u))
    pos = (u + 1.0) / 2.0 * (n - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, n - 1)
    frac = pos - lo
    return weights[lo] * (1.0 - frac) + weights[hi] * frac


def steered_window_weights(n: int, window: str, center_index: float,
                            sidelobe_db: float = 30.0) -> list[float]:
    """Same window shapes as window_weights, but with the peak (u = 0)
    moved to center_index (any real value in [0, n-1], not necessarily
    the array's physical middle or even an integer element) instead of
    always (n-1)/2 -- lets the Level taper follow Arc steering's shifted
    aim point rather than staying pinned to the physical center. Falls
    back to window_weights' own symmetric shape when center_index is
    exactly (n-1)/2 (each side independently re-normalized to still
    reach the window's outer edge value there, same as window_weights).

    Chebyshev/Taylor (PARAMETRIC_TAPER_WINDOWS) use the same left/right
    asymmetric-stretch construction as every other window here, just
    evaluated against _interp_shape's linear interpolation of the plain
    centered n-point array (window_weights) instead of _window_shape's
    continuous formula, since they have no such formula of their own --
    see _interp_shape."""
    if n <= 1:
        return [1.0] * n
    center_index = max(0.0, min(float(n - 1), center_index))
    if window in PARAMETRIC_TAPER_WINDOWS:
        base = window_weights(n, window, sidelobe_db)
        def shape(u):
            return _interp_shape(base, u)
    else:
        def shape(u):
            return _window_shape(u, window)
    left_span = center_index
    right_span = (n - 1) - center_index
    out = []
    for i in range(n):
        span = left_span if i <= center_index else right_span
        out.append(shape((i - center_index) / span if span > 0 else 0.0))
    return out


def arc_steered_aim_index(n: int, angle_deg: float, steer_deg: float) -> float:
    """Continuous element index (0..n-1) of Arc steering's aim point --
    the element on the virtual arc that faces the Steer direction, on the
    side the beam is steered toward (positive steer aims toward sub 1, so
    the index moves toward 0; see arc_steering). It is the mirror of where
    the minimum per-element delay falls. Used to re-center the Level taper
    window there via steered_window_weights instead of always the array's
    physical middle. Exact at steer_deg == 0 (returns the physical center,
    (n-1)/2) and at the physical edges (|steer_deg| >= angle_deg/2, where
    it returns index n-1 or 0 exactly); linear in the angular domain in
    between, which is a close but not exact match to the true
    (sine-weighted) optimum for a coarsely spaced array -- there's no
    reference to verify an exact formula against, so this is a
    reasonable, bounded approximation rather than a derived result."""
    center = (n - 1) / 2.0
    if n <= 1:
        return center
    if angle_deg <= 0:
        if steer_deg > 0:
            return 0.0
        if steer_deg < 0:
            return float(n - 1)
        return center
    d_phi = math.radians(angle_deg) / (n - 1)
    half_angle = math.radians(angle_deg) / 2.0
    phi_star = max(-half_angle, min(half_angle, math.radians(steer_deg)))
    return center - phi_star / d_phi


def level_taper_db(n: int, window: str, max_atten_db: float, center_index: float = None,
                    sidelobe_db: float = 30.0) -> list[float]:
    """Per-element gain trim, in dB, for a level taper across n elements.

    For the 9 classic DSP windows: 0 dB at the window's peak, fading to
    -max_atten_db at its minimum, shaped by the chosen window. This
    linearly maps the window's 0-1 amplitude shape onto a
    0..-max_atten_db dB range, rather than taking a literal 20*log10 of
    the window value -- Hann/Blackman reach exactly 0 at the edges, and
    20*log10(0) is -inf, which isn't a usable gain trim. The linear
    mapping keeps the taper bounded and its depth directly set by
    max_atten_db, at the cost of not being a literal amplitude window.
    The peak sits at the array's center element(s) unless center_index is
    given (see steered_window_weights), e.g. to keep the taper following
    Arc steering's shifted aim point.

    For Chebyshev/Taylor (PARAMETRIC_TAPER_WINDOWS): max_atten_db is
    ignored and the trim is instead a literal 20*log10(w/peak) of the
    window's own amplitude weights -- unlike the other 9 windows, these
    never reach exactly 0 for a sane sidelobe_db, so there's no -inf
    problem to work around, and taking the literal dB is the whole
    point: it's what makes the edge elements land at (approximately, and
    for Chebyshev exactly, when centered) -sidelobe_db, the equal-ripple
    sidelobe level the window was designed to give. center_index still
    applies via steered_window_weights' interpolated re-centering (see
    its docstring) -- steering trades away that exact-at-center-position
    guarantee the same way it does for every other window here."""
    parametric = window in PARAMETRIC_TAPER_WINDOWS
    args = (sidelobe_db,) if parametric else ()
    w = (window_weights(n, window, *args) if center_index is None
         else steered_window_weights(n, window, center_index, *args))
    peak = max(w, default=0.0)
    if peak <= 0:
        return [0.0] * n
    if parametric:
        return [20.0 * math.log10(max(wi / peak, _TAPER_FLOOR_LINEAR)) + 0.0 for wi in w]
    return [-max_atten_db * (1.0 - wi / peak) + 0.0 for wi in w]  # + 0.0: no "-0.0"


def _mean_linear_db(gains_db: list[float], per_decade: float) -> float:
    """Mean of linear gains (per_decade=20 for amplitude, 10 for power),
    returned as dB. Shared by taper_onaxis_loss_db and taper_power_loss_db."""
    if not gains_db:
        return 0.0
    mean_lin = sum(10.0 ** (g / per_decade) for g in gains_db) / len(gains_db)
    return per_decade * math.log10(mean_lin) if mean_lin > 0 else float("-inf")


def taper_onaxis_loss_db(gain_trim_db: list[float]) -> float:
    """On-axis SPL change, in dB, from applying gain_trim_db (e.g.
    level_taper_db's output) relative to every element at 0 dB
    (untapered) -- the number that matters most for a real show: a
    correctly steered/delayed array sums its elements *in phase* on
    axis, so the coherent on-axis pressure scales with the mean of the
    LINEAR gains, not their power:

        loss_db = 20*log10( mean(10**(g/20) for g in gain_trim_db) )

    This is the practical cost side of any taper (classic window or
    Chebyshev/Taylor alike) that the pattern-control benefit doesn't
    show up in a simulator's polar plot: every dB of taper depth you
    dial in for sidelobe control is a dB you're not getting back as
    forward SPL, because the attenuated elements are still there,
    still costing you an amplifier channel and a box, contributing less
    toward the front. 0.0 for Uniform / 0 dB max atten (every element
    still at unity)."""
    return _mean_linear_db(gain_trim_db, 20.0)


def taper_power_loss_db(gain_trim_db: list[float]) -> float:
    """Total radiated acoustic power change, in dB, from applying
    gain_trim_db relative to uniform -- the incoherent sum of each
    element's own power (proportional to gain squared), not the
    coherent on-axis sum taper_onaxis_loss_db computes. This is the
    number closer to total amplifier/driver headroom spent rather than
    what a listener on axis actually hears:

        loss_db = 10*log10( mean(10**(g/10) for g in gain_trim_db) )

    Always >= taper_onaxis_loss_db for the same taper, since the mean
    of squared linear gains is never less than the square of their mean
    (variance can't be negative) -- tapering always costs more on-axis
    SPL than it costs total radiated power, because some of an
    untapered element's power would only have gone into sidelobes
    anyway."""
    return _mean_linear_db(gain_trim_db, 10.0)


@dataclass
class FloorBounceResult:
    direct_path_m: float
    bounce_path_m: float
    path_diff_m: float
    time_diff_ms: float
    peak_hz: float = None
    null_hz: float = None
    bounce_level_db: float = None


def floor_bounce(source_height_m: float, mic_distance_m: float, mic_height_m: float,
                  speed_mps: float) -> FloorBounceResult:
    """Ground/floor-bounce comb filter: a single source's direct sound to a
    listening position (e.g. a FOH mic) interferes with the same sound
    reflected once off the flat floor between them. A standalone,
    single-source-to-single-point calculation -- unrelated to this app's
    own array-steering math (End-Fire/Arc/Focus/Avoid Point etc. all
    combine multiple *elements*; this combines one element with its own
    floor reflection) -- ported from Merlijn van Veen's
    floor_bounce_V1.1.xlsx (Copyright 2014 Merlijn van Veen, All Rights
    Reserved, merlijnvanveen.nl), using the mirror-image method: the
    reflection is equivalent to a straight line from an image source at
    -source_height_m to the mic, crossing the floor at the specular
    reflection point.

    source_height_m and mic_height_m are both heights above the same flat
    floor; mic_distance_m is the horizontal distance between source and
    mic. Returns path lengths/difference always; peak_hz/null_hz/
    bounce_level_db are None when source and mic are both at floor level
    (source_height_m + mic_height_m <= 0) -- the reflection point then
    coincides with the source itself, so bounce and direct paths are
    identical (no comb filter, not a divide-by-zero to hide).

    peak_hz is where the path difference equals one whole wavelength
    (comb-filter reinforcement repeats every peak_hz above that);
    null_hz = peak_hz/2 is the lowest, deepest null -- where the path
    difference is half a wavelength and the two arrivals are fully out of
    phase -- the single frequency most engineers mean by "the floor bounce
    null". bounce_level_db is the reflected path's level relative to the
    direct path from 1/r spreading alone (not floor absorption, which
    the source spreadsheet doesn't model either) -- how deep that null
    can actually go if the two paths were perfectly out of phase; 0 dB
    would be a fully reflective floor and an ideal null."""
    if source_height_m < 0 or mic_height_m < 0 or mic_distance_m < 0:
        raise ValueError("heights and distance must be >= 0")

    height_sum = source_height_m + mic_height_m
    x1 = mic_distance_m * source_height_m / height_sum if height_sum > 0 else 0.0
    x2 = mic_distance_m - x1

    direct = math.hypot(mic_distance_m, source_height_m - mic_height_m)
    bounce = math.hypot(x1, source_height_m) + math.hypot(x2, mic_height_m)
    diff = bounce - direct

    if diff <= 1e-9:
        return FloorBounceResult(direct, bounce, diff, 0.0)

    time_diff_ms = diff / speed_mps * 1000.0
    peak_hz = 1000.0 / time_diff_ms
    null_hz = peak_hz / 2.0
    bounce_level_db = 20.0 * math.log10(direct / bounce)
    return FloorBounceResult(direct, bounce, diff, time_diff_ms, peak_hz, null_hz, bounce_level_db)

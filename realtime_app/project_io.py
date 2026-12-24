"""Save/load S.A.D. Realtime project files (.sadrt -- plain JSON).

Everything is stored in canonical SI units (metres, ms, dB, Hz, degC),
same as the app computes internally, regardless of the display unit the
user has selected. Enum-like fields (topology, DSP clock, group polarity)
are stored as stable internal keys rather than the UI's display strings,
so relabeling a combobox in a future version can't break old save files.

Every field is read with .get(..., default) so a file from an older app
version (missing newer keys) loads with today's defaults for whatever
it doesn't have, and a file from a newer app version (extra keys we
don't recognize yet) simply has those keys ignored. Unrecognized enum
values and out-of-range numbers fall back to a default rather than
raising -- apply_project_dict returns a list of warnings for anything
that didn't load cleanly instead of crashing or losing the caller's
current state.
"""
import json
import math
from datetime import datetime, timezone

SCHEMA_VERSION = 1
FILE_EXTENSION = ".sadrt"

# TOPOLOGIES / TOPO_* constants live in sad_realtime_osc.py, which imports
# this module -- importing them back here would be circular, so topology
# key mapping is built from the same literal display strings, passed in by
# the caller (build_project_dict / apply_project_dict take the app, which
# already holds these strings on its widgets/vars).
_TOPOLOGY_KEYS = {
    "End-Fire": "end_fire",
    "Gradient / Cardioid Pairs": "gradient_cardioid",
    "Physical Horizontal Array": "physical_horizontal",
    "Arc / Broadside Steering": "arc_steering",
    "End-Fire Arc Hybrid": "end_fire_arc_hybrid",
    "Gradient Arc Hybrid": "gradient_arc_hybrid",
    "Progressive Arc": "progressive_arc",
    "Focus Point": "focus_point",
    "Avoid Point": "avoid_point",
    "Manual": "manual",
}
_TOPOLOGY_FROM_KEY = {v: k for k, v in _TOPOLOGY_KEYS.items()}


def _clamp(value, lo, hi, default):
    """(value, problem): problem is None when `value` is fine, "clamped" when
    it was a number outside [lo, hi] (returned pulled into range), or
    "invalid" when it isn't a finite number at all (returns `default`)."""
    try:
        value = float(value)
    except (TypeError, ValueError, OverflowError):
        return default, "invalid"
    if not math.isfinite(value):
        return default, "invalid"
    if value < lo or value > hi:
        return max(lo, min(hi, value)), "clamped"
    return value, None


# Makeup gain is a difference of two Group levels (-40..+18 dB).
MAKEUP_RANGE_DB = 58.0


def _whole_number(value):
    """int(value) that also refuses NaN / Infinity (OverflowError) and reads
    a float like 6.0; raises TypeError/ValueError/OverflowError otherwise."""
    if isinstance(value, bool):
        raise TypeError("not a number")
    return int(round(float(value)))


def _sample_rate_warning(rate):
    """Load warning for a DSP sample rate that isn't one of the clocks."""
    try:
        finite = (isinstance(rate, (int, float)) and not isinstance(rate, bool)
                  and math.isfinite(rate))
    except OverflowError:  # an integer too big for a float
        finite = False
    if finite:
        return f"Unknown DSP sample rate {rate:g} Hz -- kept current clock."
    return "DSP sample rate isn't a valid number -- kept current clock."


def _clamp_warning(label, problem, value):
    """Human-readable warning for _clamp's `problem`, or None."""
    if problem == "clamped":
        return f"{label} out of range -- clamped to {value}."
    if problem == "invalid":
        return f"{label} isn't a valid number -- kept current value ({value})."
    return None


def build_project_dict(app) -> dict:
    from sad_realtime_osc import __version__
    n = len(app.manual_x_vars)

    return {
        "schema_version": SCHEMA_VERSION,
        "app_version": __version__,
        "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "name": app.project_name.get(),
        "array": {
            "topology": _TOPOLOGY_KEYS.get(app.topology.get(), "arc_steering"),
            "count": app.count.get(),
            "spacing_m": app.spacing.get(),
            "row_spacing_m": app.row_spacing.get(),
            "angle_deg": app.angle.get(),
            "radius_m": app.radius.get(),
            "steer_deg": app.steer.get(),
            "shape": "ellipse" if app.shape.get() == "Ellipse" else "circle",
            "ellipse_ratio": app.ellipse_ratio.get(),
            "progression_ratio": app.progression_ratio.get(),
            "focus_x_m": app.focus_x.get(),
            "focus_y_m": app.focus_y.get(),
            "avoid_x_m": app.avoid_x.get(),
            "avoid_y_m": app.avoid_y.get(),
            "gradient_pattern": app.gradient_pattern.get(),
            "gradient_alpha": app.gradient_alpha.get(),
        },
        "level_taper": {
            "window": app.taper_window.get(),
            "max_atten_db": app.taper_max_atten.get(),
            "sidelobe_db": app.taper_sidelobe_db.get(),
        },
        "units": {
            "length_unit": app.unit.get(),
            "delay_display": app.delay_unit.get(),
            "xy_convention": app.xy_convention.get(),
        },
        "dsp": {
            "sample_rate_hz": app._dsp_sample_rate(),
        },
        "environment": {
            "temp_c": app.temp_c.get(),
            "humidity_pct": app.humidity.get(),
            "altitude_m": app.altitude.get(),
        },
        "group": {
            "delay_ms": app.group_delay.get(),
            "inverted": app._group_inverted(),
            "level_db": app.group_level.get(),
            "makeup_db": app.makeup_contribution_db,
            "prealign": {
                "active": app.prealign_active,
                "contribution_ms": app.prealign_contribution_ms,
                # The preset the active delay came from (set by Use or Load),
                # not whatever the dropdowns show now -- they can be changed
                # without pressing Use, and can't show a preset that isn't in
                # the CSV any more.
                "main_system": getattr(app, "prealign_systems", ("", ""))[0] if app.prealign_active else "",
                "sub_system": getattr(app, "prealign_systems", ("", ""))[1] if app.prealign_active else "",
            },
        },
        "sub_box": {
            "profile": app.sub_profile.get(),
            "width_m": app.box_width.get(),
            "depth_m": app.box_depth.get(),
            "gap_m": app.cabinet_gap.get(),
            "acoustic_center": {
                "enabled": app.acoustic_center_enabled.get(),
                "offset_m": app.acoustic_center_offset.get(),
            },
        },
        "venue": {
            "length_m": app.venue_length.get(),
            "width_m": app.venue_width.get(),
        },
        "bandwidth": {
            "freq_high_hz": app.freq_high.get(),
        },
        "alignment_wizard": {
            "mains_distance_m": app.align_mains_distance.get(),
            "mains_delay_ms": app.align_mains_delay.get(),
            "sub_distance_m": app.align_sub_distance.get(),
        },
        "floor_bounce": {
            "source_height_m": app.bounce_source_height.get(),
            "mic_distance_m": app.bounce_mic_distance.get(),
            "mic_height_m": app.bounce_mic_height.get(),
        },
        "osc": {
            "host": app.osc_host.get(),
            "port": app.osc_port.get(),
            "prefix": app.osc_prefix.get(),
            "live_send": app.live_send.get(),
        },
        "manual": {
            "x_m": [v.get() for v in app.manual_x_vars[:n]],
            "y_m": [v.get() for v in app.manual_y_vars[:n]],
            "gain_db": [v.get() for v in app.manual_gain_vars[:n]],
            "reversed": [v.get() for v in app.manual_pol_vars[:n]],
        },
    }


def save_project(app, path) -> None:
    data = build_project_dict(app)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def load_project(path) -> dict:
    """Reads and JSON-parses the file. Raises OSError/json.JSONDecodeError
    on failure -- the caller shows those to the user without touching the
    app's current state, since a failed load shouldn't discard what's
    already on screen."""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def apply_project_dict(app, data: dict) -> list[str]:
    """Pushes `data` into the app's widgets/vars, clamping and falling back
    to current defaults for anything missing, unrecognized, or out of
    range. Returns a list of human-readable warnings (empty if everything
    matched cleanly). Never raises for a malformed-but-parseable dict --
    that's the whole point of a tolerant load path."""
    warnings = []

    # Off before anything else changes: the topology/count handlers below
    # each trigger an OSC send while live, which would stream half-loaded
    # intermediate state to the old target.
    app.live_send.set(False)

    def section(key):
        v = data.get(key)
        return v if isinstance(v, dict) else {}

    schema_version = data.get("schema_version")
    if isinstance(schema_version, int) and schema_version > SCHEMA_VERSION:
        warnings.append(
            f"File was saved with a newer project format (schema {schema_version}, "
            f"this app understands {SCHEMA_VERSION}) -- some settings may not load.")

    app.project_name.set(str(data.get("name", "")))

    array = section("array")
    topo_key = array.get("topology", "arc_steering")
    topo_label = _TOPOLOGY_FROM_KEY.get(topo_key)
    if topo_label is None:
        warnings.append(f"Unknown topology '{topo_key}' -- kept current topology.")
        topo_label = app.topology.get()
    app.topology.set(topo_label)

    file_count = None  # the file's own count, once it's known to be a valid int
    try:
        raw_count = _whole_number(array.get("count", app.count.get()))
    except (TypeError, ValueError, OverflowError):
        warnings.append("Invalid sub count -- kept current value.")
    else:
        from sad_realtime_osc import MAX_SUBS_SPATIAL
        app.count.set(max(1, min(MAX_SUBS_SPATIAL, raw_count)))
        if array.get("count") is not None:
            file_count = raw_count

    for var, key, lo, hi in (
        (app.spacing, "spacing_m", 0.001, 100000.0),
        (app.row_spacing, "row_spacing_m", 0.001, 100000.0),
        (app.angle, "angle_deg", 0.0, 180.0),
        (app.radius, "radius_m", 0.001, 100000.0),
        (app.steer, "steer_deg", -90.0, 90.0),
        (app.ellipse_ratio, "ellipse_ratio", 0.05, 2.0),
        (app.progression_ratio, "progression_ratio", 1.0, 8.0),
        (app.focus_x, "focus_x_m", -100000.0, 100000.0),
        (app.focus_y, "focus_y_m", -100000.0, 100000.0),
        (app.avoid_x, "avoid_x_m", -100000.0, 100000.0),
        (app.avoid_y, "avoid_y_m", -100000.0, 100000.0),
        (app.gradient_alpha, "gradient_alpha", 0.0, 0.9),
    ):
        if key in array:
            value, problem = _clamp(array[key], lo, hi, var.get())
            var.set(value)
            if problem:
                warnings.append(_clamp_warning(f"'{key}'", problem, value))

    from sad_realtime_osc import GRADIENT_PATTERNS, CUSTOM_PROFILE
    pattern = array.get("gradient_pattern", app.gradient_pattern.get())
    app.gradient_pattern.set(pattern if pattern in GRADIENT_PATTERNS else CUSTOM_PROFILE)
    # Null angle is derived from gradient_alpha (not its own .sadrt field) --
    # keep it in sync with whatever alpha was just restored above, same as
    # picking a Pattern or editing alpha directly would.
    app._sync_null_angle_from_alpha()

    shape = array.get("shape", "circle")
    if shape not in ("circle", "ellipse"):
        warnings.append(f"Unknown Physical Horizontal Array shape '{shape}' -- kept current shape.")
        shape = "circle" if app.shape.get() == "Circle" else "ellipse"
    app.shape.set("Ellipse" if shape == "ellipse" else "Circle")

    # Rebuild the per-sub rows for the newly-set topology/count *before*
    # restoring manual per-sub data below, since _on_topology_change wipes
    # and resizes manual_x_vars/manual_y_vars/etc. to match.
    app._on_topology_change()
    if file_count is not None and app.count.get() != file_count:
        warnings.append(
            f"Sub count {file_count} in the file isn't possible for this topology -- using {app.count.get()}.")

    taper = section("level_taper")
    from array_math import LEVEL_TAPER_WINDOWS, PARAMETRIC_TAPER_WINDOWS
    window = taper.get("window", app.taper_window.get())
    if window not in LEVEL_TAPER_WINDOWS:
        warnings.append(f"Unknown level taper window '{window}' -- kept current window.")
        window = app.taper_window.get()
    app.taper_window.set(window)
    # Keep the Max atten / Sidelobe fields' visibility in sync with the
    # loaded window -- app._on_taper_window_change() would also re-run
    # _on_change() prematurely (other sections below haven't loaded yet),
    # so just replicate its visibility toggle directly.
    is_parametric = window in PARAMETRIC_TAPER_WINDOWS
    app._set_widgets_visible((app.sidelobe_label, app.sidelobe_spin), is_parametric)
    app._set_widgets_visible((app.atten_label, app.atten_spin), not is_parametric)
    if "max_atten_db" in taper:
        value, problem = _clamp(taper["max_atten_db"], 0.0, 30.0, app.taper_max_atten.get())
        app.taper_max_atten.set(value)
        if problem:
            warnings.append(_clamp_warning("Level taper max atten", problem, value))
    if "sidelobe_db" in taper:
        value, problem = _clamp(taper["sidelobe_db"], 10.0, 100.0, app.taper_sidelobe_db.get())
        app.taper_sidelobe_db.set(value)
        if problem:
            warnings.append(_clamp_warning("Level taper sidelobe level", problem, value))

    units = section("units")
    unit = units.get("length_unit", app.unit.get())
    if unit not in ("m", "cm", "mm"):
        warnings.append(f"Unknown length unit '{unit}' -- kept current unit.")
        unit = app.unit.get()
    app.unit.set(unit)
    delay_display = units.get("delay_display", app.delay_unit.get())
    if delay_display not in ("ms", "samples"):
        warnings.append(f"Unknown delay display '{delay_display}' -- kept current.")
        delay_display = app.delay_unit.get()
    app.delay_unit.set(delay_display)
    xy_convention = units.get("xy_convention", app.xy_convention.get())
    if xy_convention not in ("d&b Mode", "L-Acoustics Mode"):
        warnings.append(f"Unknown X/Y convention '{xy_convention}' -- kept current.")
        xy_convention = app.xy_convention.get()
    app.xy_convention.set(xy_convention)

    dsp = section("dsp")
    if "sample_rate_hz" in dsp:
        from sad_realtime_osc import DSP_CLOCK_RATES
        rate = dsp["sample_rate_hz"]
        match = next((label for label, hz in DSP_CLOCK_RATES.items() if hz == rate), None)
        if match is None:
            warnings.append(_sample_rate_warning(rate))
        else:
            app.dsp_clock.set(match)

    env = section("environment")
    for var, key, lo, hi in (
        (app.temp_c, "temp_c", -50.0, 60.0),
        (app.humidity, "humidity_pct", 0.0, 100.0),
        (app.altitude, "altitude_m", 0.0, 9000.0),
    ):
        if key in env:
            value, problem = _clamp(env[key], lo, hi, var.get())
            var.set(value)
            if problem:
                warnings.append(_clamp_warning(f"'{key}'", problem, value))

    group = section("group")
    if "delay_ms" in group:
        value, problem = _clamp(group["delay_ms"], 0.0, 1000.0, app.group_delay.get())
        app.group_delay.set(value)
        if problem:
            warnings.append(_clamp_warning("Group delay", problem, value))
    app.group_polarity.set("Inverted" if group.get("inverted") else "Normal")
    if "level_db" in group:
        value, problem = _clamp(group["level_db"], -40.0, 18.0, app.group_level.get())
        app.group_level.set(value)
        if problem:
            warnings.append(_clamp_warning("Group level", problem, value))
    value, problem = _clamp(group.get("makeup_db", 0.0), -MAKEUP_RANGE_DB, MAKEUP_RANGE_DB, 0.0)
    app.makeup_contribution_db = value
    if problem:
        warnings.append(_clamp_warning("Makeup gain", problem, value))
    app._makeup_group_level = app.group_level.get()
    if hasattr(app, "makeup_note_var"):
        app._update_makeup_note()

    prealign = group.get("prealign") if isinstance(group.get("prealign"), dict) else {}
    app.prealign_active = bool(prealign.get("active", False))
    value, problem = _clamp(prealign.get("contribution_ms", 0.0), -1000.0, 1000.0, 0.0)
    app.prealign_contribution_ms = value
    if problem:
        warnings.append(_clamp_warning("Pre-alignment delay", problem, value))
    main_system = prealign.get("main_system", "")
    sub_system = prealign.get("sub_system", "")
    if not isinstance(main_system, str):
        main_system = ""
    if not isinstance(sub_system, str):
        sub_system = ""
    app.prealign_systems = (main_system, sub_system) if app.prealign_active else ("", "")
    if app.prealign_active and main_system:
        found_entry = None
        if hasattr(app, "prealign_main"):
            entries = getattr(app, "prealign_entries", [])
            if any(e[0] == main_system for e in entries):
                app.prealign_main.set(main_system)
                app._on_prealign_main_change()
                if any(e[0] == main_system and e[1] == sub_system for e in entries):
                    app.prealign_sub.set(sub_system)
            app._update_prealign_readout()
            entry = app._current_prealign_entry()
            if entry is not None and entry[0] == main_system and entry[1] == sub_system:
                found_entry = entry
        if found_entry is not None:
            _, _, main_ms, _sub_ms, _main_pol, sub_pol, *_ = found_entry
            app._set_prealign_note(main_system, sub_system, main_ms, sub_pol)
        else:
            warnings.append(
                f"Pre-align preset '{main_system}' + '{sub_system}' no longer found -- "
                "delay value kept, but the panel can't show its detail.")
            sign = "+" if app.prealign_contribution_ms >= 0 else ""
            app.prealign_note_var.set(
                f"includes {sign}{app.prealign_contribution_ms:.2f} ms pre-alignment "
                f"({main_system} + {sub_system}) [preset not found]")
    else:
        app.prealign_note_var.set("")

    sub_box = section("sub_box")
    for var, key, label in ((app.box_width, "width_m", "Sub box width"),
                            (app.box_depth, "depth_m", "Sub box depth"),
                            (app.cabinet_gap, "gap_m", "Cabinet gap")):
        if key in sub_box:
            value, problem = _clamp(sub_box[key], 0.0, 100000.0, var.get())
            var.set(value)
            if problem:
                warnings.append(_clamp_warning(label, problem, value))
    profile = sub_box.get("profile", "")
    app.sub_profile.set(profile if profile in app.sub_profiles else CUSTOM_PROFILE)
    ac = sub_box.get("acoustic_center") if isinstance(sub_box.get("acoustic_center"), dict) else {}
    if "enabled" in ac:
        app.acoustic_center_enabled.set(bool(ac["enabled"]))
    if "offset_m" in ac:
        value, problem = _clamp(ac["offset_m"], 0.0, 100000.0, app.acoustic_center_offset.get())
        app.acoustic_center_offset.set(value)
        if problem:
            warnings.append(_clamp_warning("Acoustic centre offset", problem, value))

    venue = section("venue")
    for var, key, label in ((app.venue_length, "length_m", "Venue length"),
                            (app.venue_width, "width_m", "Venue width")):
        if key in venue:
            value, problem = _clamp(venue[key], 0.0, 100000.0, var.get())
            var.set(value)
            if problem:
                warnings.append(_clamp_warning(label, problem, value))

    bandwidth = section("bandwidth")
    if "freq_high_hz" in bandwidth:
        value, problem = _clamp(bandwidth["freq_high_hz"], 1.0, 20000.0, app.freq_high.get())
        app.freq_high.set(value)
        if problem:
            warnings.append(_clamp_warning("Sub bandwidth high frequency", problem, value))

    align = section("alignment_wizard")
    for var, key, lo in (
        (app.align_mains_distance, "mains_distance_m", 0.0),
        (app.align_mains_delay, "mains_delay_ms", -100000.0),
        (app.align_sub_distance, "sub_distance_m", 0.0),
    ):
        if key in align:
            value, problem = _clamp(align[key], lo, 100000.0, var.get())
            var.set(value)
            if problem:
                warnings.append(_clamp_warning(f"Alignment wizard '{key}'", problem, value))

    bounce = section("floor_bounce")
    for var, key in (
        (app.bounce_source_height, "source_height_m"),
        (app.bounce_mic_distance, "mic_distance_m"),
        (app.bounce_mic_height, "mic_height_m"),
    ):
        if key in bounce:
            value, problem = _clamp(bounce[key], 0.0, 100000.0, var.get())
            var.set(value)
            if problem:
                warnings.append(_clamp_warning(f"Floor bounce '{key}'", problem, value))

    osc = section("osc")
    if "host" in osc:
        app.osc_host.set(str(osc["host"]))
    if "port" in osc:
        value, problem = _clamp(osc["port"], 1, 65535, app.osc_port.get())
        app.osc_port.set(int(value))
        if problem:
            warnings.append(_clamp_warning("OSC port", problem, int(value)))
    if "prefix" in osc:
        app.osc_prefix.set(str(osc["prefix"]))
    # Live send is deliberately never restored from a file -- a loaded
    # project could be from a different venue/network, and auto-streaming
    # OSC to a stale host on open is a live-show footgun. Always starts
    # off; re-enable by hand once the OSC panel is verified.
    app.live_send.set(False)

    manual = section("manual")
    n = len(app.manual_x_vars)
    # Rows now keep typed Manual values across rebuilds, so a load/New must
    # zero them itself before applying whatever the file has.
    for v in app.manual_x_vars + app.manual_y_vars + app.manual_gain_vars:
        v.set(0.0)
    for v in app.manual_pol_vars:
        v.set(False)
    from sad_realtime_osc import MANUAL_GAIN_MIN_DB, MANUAL_GAIN_MAX_DB
    gain_range = (MANUAL_GAIN_MIN_DB, MANUAL_GAIN_MAX_DB)
    clamped_gains = 0
    bad_cells = 0
    for vars_list, key, clamp_range in (
        (app.manual_x_vars, "x_m", None),
        (app.manual_y_vars, "y_m", None),
        (app.manual_gain_vars, "gain_db", gain_range),
    ):
        values = manual.get(key)
        if isinstance(values, list):
            for i in range(min(n, len(values))):
                try:
                    value = float(values[i])
                except (TypeError, ValueError, OverflowError):
                    value = math.nan
                if isinstance(values[i], bool) or not math.isfinite(value):
                    bad_cells += 1  # the row keeps the 0 set above
                    continue
                if clamp_range and not clamp_range[0] <= value <= clamp_range[1]:
                    value = max(clamp_range[0], min(clamp_range[1], value))
                    clamped_gains += 1
                vars_list[i].set(value)
    if clamped_gains:
        warnings.append(f"Manual gain trim out of range on {clamped_gains} sub(s) -- clamped to "
                        f"{MANUAL_GAIN_MIN_DB:g}..+{MANUAL_GAIN_MAX_DB:g} dB.")
    if bad_cells:
        warnings.append(f"Manual X/Y/gain isn't a valid number in {bad_cells} cell(s) -- set to 0.")
    reversed_values = manual.get("reversed")
    if isinstance(reversed_values, list):
        for i in range(min(n, len(reversed_values))):
            app.manual_pol_vars[i].set(bool(reversed_values[i]))

    app._refresh_unit_displays()
    app._update_venue_far()
    app._on_change()
    app._fit_window_height()

    return warnings

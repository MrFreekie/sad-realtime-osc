# Changelog

All notable changes to S.A.D. Realtime (desktop and web) are logged here.
Bump `__version__` in [shared/version.py](../shared/version.py) alongside
each entry.

## [0.12.2] - 2026-12-27
Web app offline fixes only. No topology gives a different delay, gain or
polarity.

Fixed (web app):
- **The short address didn't open offline.** Only the `web/` address did.
  Now https://mrfreekie.github.io/sad-realtime-osc/ also opens with no
  network, after one online visit on this version.
- **Venue Wi-Fi that stalls partway through a file** left the app stuck on
  loading. It now falls back to the saved copy after 4 seconds, as it
  already did when the network didn't answer at all.
- **Opening on Wi-Fi that's connected but dead** took about 17 seconds,
  because every loading step waited out the 4 seconds. Now only the first
  one does, and the app opens in about 6. For 30 seconds after that it uses
  the saved copy without trying the network.
- New `tests/check_offline.mjs` checks all three in Chromium on every push.

## [0.12.1] - 2026-12-25
Bug fixes only. No topology gives a different delay, gain or polarity.

Fixed (both apps):
- **Loading a `.sadrt` file** with a whole number too big to turn into a
  decimal (hundreds of digits, only possible by hand-editing) crashed the
  load. It is now handled like any other invalid number, with a load
  warning.
- **Desktop: a load that fails partway** now puts the previous settings
  back. Before, it said the settings were left unchanged when some had
  already been replaced from the file. (The web app was not affected: it
  only applies a file once the whole file has been read.)
- `check_web_model.py` adds a huge-integer file scenario. No parity case
  moved.

## [0.12.0] - 2026-12-12
**Level taper with Steer** puts the peak on the other end of the array, so
gain trims differ from 0.11.1 whenever a taper and a non-zero Steer are both
in use. Delays and polarity are unchanged.

Changed (both apps):
- **Level taper peak follows the beam.** On Arc / Broadside Steering,
  Progressive Arc and the two Arc Hybrids, the least-attenuated subs now sit
  on the side the beam is steered toward (positive Steer: toward sub 1).
  Before, the peak went to the minimum-delay end, which is the opposite side
  from the beam, while the README said "toward the steered side". The code,
  help text and README now agree.
- **Switching topology clears Makeup Gain.** The Group level drops back by
  the Makeup amount, since Makeup was worked out for the old topology's
  taper. Picking the same topology again, or loading a project, keeps it.
  "Set arc" from the venue clears it too when it switches topology.
- **Loading a `.sadrt` file:** a Manual X, Y or gain cell that isn't a valid
  number (text, NaN, Infinity, true/false) still loads as 0, but now gives a
  warning saying how many cells. A sample rate that isn't a number says so
  instead of "Unknown DSP sample rate nan Hz".
- **Parity cases:** `arc_steered_aim_index` and `progressive_aim_index`
  moved (each is now the mirror index). No other case moved; total 126.
  `check_web_model.py` adds three Makeup / topology-switch scenarios.

## [0.11.1] - 2026-12-10
Bug fixes only. No topology gives a different delay, gain or polarity.

Fixed (both apps):
- **Info panel** on Physical Horizontal Array and Manual measured the hidden
  Spacing value. It now measures the real layout: array length is the span
  end to end, and Physical's "spk dist" readouts use its widest gap between
  neighbours. Manual has no fixed gap, so it shows "-".
- **Loading a `.sadrt` file** with NaN, Infinity or out-of-range numbers in
  Group delay, Makeup gain, Pre-alignment delay, Sub box, Acoustic centre
  offset, Venue, Alignment wizard or OSC port now pulls them into range with
  a warning. Before, the desktop could stop part-way through the load and the
  web app showed a Python traceback. The sub count also reads values like 6.0.
- **Clear** on the pre-alignment delay no longer leaves a negative Group delay.
- **Floor bounce:** the "no null" message said source *and* mic had to be at
  floor level; either one is enough, and the text now says so.
- **Layout plot** stays empty instead of failing when a position isn't finite
  or is beyond 100 km.
- Help texts for Level taper, Bandwidth and Grating lobes now cover
  Progressive Arc; the README's Ellipse section lists it too.
- Table values that round to zero no longer show as "-0.00".

Fixed (desktop):
- Length fields (Spacing, Radius, Focus/Avoid X/Y and the rest): typing a
  decimal such as `2.35` gave `2.35.0`. The field no longer rewrites what you
  are typing. Values are kept in the web app's ranges: Spacing, Row spacing and
  Radius at least 1 mm, everything up to 100 km.
- A typed sub count of 0 is raised to 1, and a typed Pattern (α) is kept in
  0–0.9.
- **Save** with a blank or non-numeric field now says so instead of failing
  silently.
- On short screens the Design tab could squeeze the Layout plot; the page now
  scrolls instead.

Fixed (web):
- Editing Manual X/Y/gain cells rebuilt the table on each change, which lost
  the cursor and broke Tab between cells. Cells now update in place.
- The session autosave is batched and flushed when the page closes.
- Whole-number fields round a typed decimal instead of rejecting it.
- Button label flashes (Copied, Saved) no longer overlap or jump in width.
- Help popovers open on the side with room.
- The per-sub table scrolls inside its panel on narrow screens instead of
  widening the page.
- With reduced motion on, buttons still shrank when pressed (the override
  lost to a more specific rule). They no longer do.

Tests: 4 new parity cases for `max_adjacent_chord` and `layout_span_m`
(total 126; no existing case moved). `check_web_model.py` adds Physical
info, pre-alignment Clear and a non-finite file (92 scenarios).

## [0.11.0] - 2026-11-25
**Progressive Arc** changes its layout and delays (see below), so its outputs
differ from 0.10.0. Every other topology gives the same delay, gain and
polarity as 0.10.0. Both apps also gain a **Layout** plot.

Changed (both apps): **Progressive Arc** is now a straight line with uneven
spacing, delayed like an arc. Before, it was a physical curved arc with uneven
angular steps and zero delay.
- **Layout:** the subs stand in one straight line. **Spacing** is the centre
  gap; **Progression** is now edge gap ÷ centre gap, and the gaps in between
  widen evenly toward both ends. 1.0 is an evenly spaced line.
- **Delay:** a virtual circle is sized so the line's two ends span the Arc
  angle. Each sub is delayed by the circle's bow depth at its real position,
  so delay follows the uneven spacing.
- **Steer and Shape = Ellipse** now work for Progressive Arc, the same way as
  in Arc / Broadside Steering. The Level taper's peak follows Steer.
- **Radius** no longer applies to Progressive Arc. Depth and Rotation are 0
  for every sub.
- **Readouts:** the collision check uses Spacing (the smallest gap), the
  grating-lobe check uses the widest (edge) gap, the ½λ optimum-spacing
  readout and its Use button now work, and the virtual source is a fit to the
  new delays.
- **Old files:** `.sadrt` files keep the same key and still load, but give the
  straight-line layout, and their Progression value is read as the new gap
  ratio.
- **Parity cases:** the 3 `progressive_arc_layout_*` cases are gone (that
  function was removed). 10 new cases cover `progressive_line_positions`,
  `progressive_arc`, `progressive_aim_index` and `progressive_virtual_source`.
  No other case moved; the total is now 122 (was 115).
- `check_web_model.py` adds a steered, Ellipse, tapered Progressive scenario.

Added (both apps): a **Layout** plot under the per-sub table. It's a plan view
of the table's X and Y in metres, with X left to right and Y bottom to top.
- Each sub is drawn as the Setup tab's box size, turned by its Rotation, with
  an arrow for the way it faces.
- Subs with reversed polarity are drawn in orange.
- Subs that share a position share one label.
- It shows positions only, not a coverage prediction.

The geometry comes from the new `shared/layout_plot.py`, so the desktop canvas
and the web SVG draw the same thing. `check_web_model.py` compares it in every
scenario.

Changed (both apps): End-Fire and Gradient/Cardioid Pairs depth now uses the
same sign as every other topology, where larger means closer to the audience.
- **End-Fire:** the depth column reads 0, −spacing, −2 × spacing … from Sub 1
  (the front). Before, it read 0, +spacing, +2 × spacing.
- **Gradient pairs:** the rear sub reads −spacing instead of +spacing.
- **Why it matters:** End-Fire positions typed into Manual now give the same
  delays as End-Fire. Before, they came out reversed. The plot also faces the
  audience the same way for every topology.
- **What changed:** only the X/Y columns, Copy and Export CSV.
- **What didn't change:** delays, gains, polarities, OSC output and `.sadrt`
  files are the same as before, and no parity case moved.
  (`sub_positions` and `sub_positions_gradient` in `array_math.py` aren't in
  the snapshot.)
- **Compared with S.A.D.:** its sheet lists these distances as positive
  numbers.

Changed (web app only, no math change): interface polish.
- Buttons shrink slightly when pressed; the hover border only shows on a
  mouse, so it doesn't stick on after a tap on a touch screen.
- **Copy** briefly changes to "Copied ✓" when the table is on the clipboard.
- After a typed change or a Load, per-sub cells whose value changed get a
  short tint so you can see which subs moved. Slider drags and unit changes
  don't flash.
- Help popovers fade and grow out of their **?** button, dialogs fade in, and
  the page fades from the loading state. With reduced motion turned on in the
  system, only the fades stay.

## [0.10.0] - 2026-11-12
The **web app** is new in this release: https://mrfreekie.github.io/sad-realtime-osc/
There are no changes to the array math; every topology gives the same
delay, gain and polarity as 0.9.5.

Added: **web app** (`web/`, published on GitHub Pages).
- **Controls:** the Design, Setup and Alignment tabs have every control the
  desktop app has:
  - all ten topologies;
  - Manual mode with an editable table;
  - level taper and the spacing/arc/ellipse helpers;
  - group delay, Makeup and the pre-alignment lookup;
  - the Sub → tops wizard and floor bounce.
- **No OSC:** the results table has Copy (tab-separated) and Export CSV in
  place of the OSC tab.
- **Files:** New / Save / Load use `.sadrt` files that open in either app,
  and the last session comes back when the page reopens.
- **Same math:** it runs the same `array_math.py` in the browser via Pyodide
  (Python 3.12 in WebAssembly, pinned to 0.27.2), so there is no separate
  JavaScript math. The UI logic is Python too (`web/py/model.py`, ported
  from the desktop app), and the browser only draws what it returns.
- **Offline:** it works offline at venues after one online visit. Each
  online visit checks the server for changed files, so a new version shows
  on the next reload.
- **Self-test:** `web/selftest.html` runs every parity case in the browser.
- **Early live deploys:** fixes made after the first live deploys on the same
  day are part of this release:
  - a blank number field no longer turns into the field's minimum;
  - limited values show in the field;
  - no sideways scroll in Manual mode at 1024 px;
  - help popovers stay on screen.

Changed (both apps): Manual mode's typed Gain trim is limited to −40..+18 dB,
the same range as Group level. Before, a typo such as 999 dB went straight
into the math and, on the desktop, the OSC output.
- Typing: out-of-range values are pulled in when the cell is committed
  (Enter or clicking away). The desktop never uses an out-of-range value,
  even mid-typing.
- Loading a `.sadrt` file clamps them too, with the warning "Manual gain
  trim out of range on N sub(s)".
- Non-finite Manual values in a file (inf/nan) are skipped on load, like
  other invalid entries.

Fixed (desktop):
- The Gain Trim column now shows each sub's computed gain. With Avoid Point
  and an odd count it showed 0.00 while the math, OSC output and Gain + Group
  carried the −3.52 dB balance correction. OSC values were always right.
- Position and rotation readouts no longer show "-0.00" for a value that
  rounds to zero (e.g. the centre sub's depth in an odd-count arc).
- Save records the pre-alignment preset the active delay came from (set by
  Use or Load). Before, it saved whatever the dropdowns showed. Changing
  them after Use, or loading a file whose preset isn't in the CSV, saved the
  wrong names. Delay values were not affected.

Changed (repo and structure; the desktop app behaves as before):
- One repo holds both apps:
  - `realtime_app/` (desktop);
  - `web/` (browser);
  - `shared/`, used by both: `array_math.py`, the profile modules and their
    CSVs, moved there byte-identical.
- `sad_realtime_osc.py` adds `../shared` to the import path at startup.
- The version number lives in `shared/version.py`, one for both apps.
- A short root `README.md` points to both apps.

Added (checks):
- `tests/parity_cases.json`: 115 snapshot cases across every topology,
  layout, taper window and helper. `tests/check_parity.py` re-runs them, and
  `tests/generate_parity_cases.py` regenerates them after an intended math
  change. They are a regression snapshot, not ground truth.
- `tests/check_web_model.py` runs the desktop app without a window beside
  the web model through 86 scenarios. It checks that every readout, table
  cell and saved file is identical.
- `tests/check_pyodide.mjs` runs the parity cases in Pyodide under Node.
- `.github/workflows/pages.yml` runs all three on every push and pull
  request, and publishes the web app from master when they pass.
- New `web-checker` agent for browser-side QA of the web app.

## [0.9.5] - 2026-09-30
Added: a "Buy me a coffee" link (buymeacoffee.com/fohengineer) at the bottom of
the app window -- click opens it in the browser -- and in the README (top and a
new Support section).

## [0.9.4] - 2026-09-29
Added: **virtual source** readout in the Info panel (Arc / Broadside
Steering, both Arc Hybrids, Physical Horizontal Array, Progressive Arc) --
how far behind the array's centre the sound appears to come from, and how
far off-axis toward which end, including Steer and Ellipse ratio. Physical/
Progressive: the real arc's centre of curvature (Radius, or Radius / Ellipse
ratio). Arc and Hybrids: least-squares point-source fit to the applied delays
(`arc_virtual_source`), with a "(rough fit)" flag for wide-arc-plus-heavy-
Steer cases. Read-only, not sent over OSC or saved.

Fixed (docs only): the Steer direction was documented backwards. Positive
Steer makes the higher-numbered subs fire earlier, so the beam aims toward
the LOWER-numbered end (sub 1) -- confirmed by far-field superposition. The
delays themselves are unchanged; README, tooltip and `arc_steering`'s
docstring now say so. Note the Level taper's peak (`arc_steered_aim_index`)
follows the minimum-delay element, i.e. the opposite side from where the
beam aims.

Fixed: **Makeup Gain** went stale if Group level was edited by hand after
clicking it -- the tracked amount was still treated as included, so a later
click could do nothing and Clear could push Group level negative. It now
remembers the exact Group level it set and forgets its contribution (and
clears the orange note) as soon as Group level differs, including after a
project load.

Fixed: typing a negative **Group Distance** produced a negative Group delay
(e.g. -8.72 ms), which was then sent over OSC as a negative `delay_total_ms`
no DSP can apply. Group delay now floors at 0 from the Distance field too,
and the Distance field snaps back to match.

Fixed: typing a **Null angle** outside 90-180 left that number showing next
to an unchanged alpha (whose real null was elsewhere). The field now snaps
back to the angle the current alpha actually gives.

Fixed (smaller GUI issues from a QA pass):
- The taper cost readout is now computed from the 2-decimal trims actually
  applied, so it can no longer differ by 0.01 dB from them.
- Group level no longer shows `-0.0` after Makeup Gain / Clear.
- OSC port: a non-numeric, empty or fractional port ("abc", "5000.5") now
  reads "port must be a whole number, 1-65535" instead of a raw Tk message
  (or being silently truncated).
- Physical / Progressive with Radius 0 says "Radius is 0" in the virtual
  source line instead of blaming the Arc angle.
- Venue -> arc: when the venue is wider than deep on a circle, the label
  explains why there's no arc (try Shape = Ellipse) and "Set arc" is
  disabled instead of silently doing nothing.
- Manual topology: typed X / Y / gain / polarity values now survive a count
  change (rows that still exist keep them; new rows start at 0) and a hop to
  another topology and back. New / Load zero them first, so they never leak
  between projects.

Fixed (from a math-verifier pass over `array_math.py`):
- `speed_of_sound` gave absurd values for extreme altitudes typed by hand or
  loaded from a file (e.g. 525 m/s at 30 km, -1.6e7 at 40 km). Altitude is now
  clamped to -500..11,000 m inside the pressure model.
- **Progressive Arc** Progression ratio: the centre-most gap(s) now get
  exactly the stated multiple of the edge gaps' step for every element count
  from 4 up. Before, it was exact only for an odd number of gaps (e.g. 7
  elements at ratio 3 gave 2.6). Layouts with an odd element count (5, 7,
  9, ...) change slightly when ratio > 1; even counts (4, 6, 8, ...) are
  unchanged. 3 elements still can't progress (two gaps, both centre and
  edge).
- Every topology function now raises a clear "needs N entries" ValueError for
  a too-short trim list (the GUI already treats it as "skip") instead of an
  IndexError, matching Focus/Avoid Point; `manual()` likewise.
- `arc_virtual_source` starts its search from two extra points so a near-
  plane-wave (heavily steered/wide) arc isn't reported from a poor local fit,
  and returns None for NaN inputs; the readout says "at infinity" or "no
  reliable point-source fit" for extreme cases instead of a meaningless
  "0.001 m behind".
- `level_taper_db` no longer returns `-0.0` for a Uniform taper.
- Docs: the Arc tutorial comparison said "within ~0.07 ms"; the true gap is
  ~0.11 ms at the edge (3.66 vs 3.77 ms at c = 343 m/s; c ~ 340 m/s and the
  tutorial's rounded inputs explain it to within 0.04 ms). README and the
  `arc_steering` docstring now say so.

Fixed: typed values ignored the spinbox range while a project load clamped to
it, so e.g. an Ellipse ratio of 3.0 ran live but came back as 2.0 (with a
warning) after save/load. The ranged fields (Arc, Steer, Ellipse ratio,
Progression, Group delay/level, Temperature, Humidity, Altitude, ...) now clamp
a typed value to their own range when committed (Return / focus-out / arrows).
Pattern alpha and Null angle keep their own handling. The taper's Max atten
(0-30 dB) and Sidelobe (10-100 dB) boxes clamp the same way.

Fixed: project-load warnings were misleading. A non-numeric or missing value
in a project field (e.g. `steer_deg: "a"`) was reported as "out of range --
clamped to <current value>"; it now says it isn't a valid number and the
current value was kept. NaN / infinity in those fields is treated the same
way instead of being loaded (it slipped through the range check before). A
sub count too big for the topology used to give two overlapping warnings
("clamped to 48" then "clamped to 24"); it's now one: "Sub count 999 in the
file isn't possible for this topology -- using 24."

Changed (internal, no behaviour change intended):
- Slider drags and Manual typing now go through `_schedule_change`, which
  runs the recompute + OSC send once when Tk is idle instead of once per
  event, so a fast drag collapses to its latest value instead of queueing a
  backlog. Direct changes (topology, Makeup Gain, load, spinbox arrows)
  remain synchronous.
- **New** now resets to the app's own freshly-built state (`App._factory_defaults`,
  captured at launch) instead of a second hard-coded copy in `project_io`
  (`default_project_dict`, removed). That copy had drifted: New didn't reset
  the floor-bounce fields; it does now.
- `_on_topology_change` split into `_apply_topology_visibility`,
  `_clamp_count_for_topology` and `_topology_note`.

Changed: `array_math._arc_radius_m` factored out of `_arc_column_delays_s`
(delays verified identical).

## [0.9.3] - 2026-09-29
Added: **Makeup Gain** button (with **Clear**) in the Level taper panel.
Adds the current on-axis taper cost (`taper_onaxis_loss_db`) to Group level
as positive gain, to win back the forward level the taper gave up. Tracked
separately from any Group level typed by hand (orange "includes +X dB
makeup" note), so clicking again replaces its own previous contribution
instead of stacking and Clear removes exactly that amount. A snapshot, not
live: re-click after changing the taper. Result is clamped to Group
level's -40..+18 dB range. Saved in `.sadrt` files as `group.makeup_db`
(missing in older files = 0).

Fixed (live-show safety, `sad_realtime_osc.py` / `project_io.py`):
- A half-typed or invalid field (empty Spinbox, "-" in a Manual X/Y entry)
  no longer mutes every sub over OSC. `_compute` returns `None` on failure
  and `_on_change` then skips the table update and the OSC send, instead of
  treating it as "zero subs" and sending the silent state to every sub.
- Loading a project (or New) with Live send on no longer streams half-loaded
  intermediate state: Live send is switched off first.
- Tabbing through the Subs field without changing it no longer rebuilds the
  rows and wipes typed Manual positions/gains; an empty count no longer raises.
- OSC host, port and address prefix are snapshotted on Apply / Reconnect and
  used for sending and the status line, so editing a field without Apply
  can't change where or under which addresses values stream. Apply validates
  the port (1-65535), host, and that the prefix starts with `/`, and closes
  the old socket. The Live send checkbox now connects if needed, sends the
  full state on enable, and switches itself back off if the settings are
  invalid. Note: editing the prefix now needs Apply / Reconnect to take effect.

Fixed (`array_math.py`): `gain_db_to_osc` / `osc_to_gain_db` now map NaN to
the floor (0.0 / -144 dB) instead of full-scale, and no longer overflow on
huge dB values; Taylor window accepts a negative sidelobe value like
Chebyshev does; `pressure_at_altitude_pa` clamps instead of returning a
complex number at extreme altitude; `floor_bounce`, `forward_aspect_ratio`
and arc radius use a tolerance instead of an exact-zero test;
`steered_window_weights` clamps `center_index` to [0, n-1].

Changed (`array_math.py`, no behaviour change intended): consolidated
duplicated code -- cosine-sum window coefficients table, shared
`_arc_point` geometry, `_focus_delays_ms` (Focus/Avoid Point),
`_trims`, `_mean_linear_db` (taper loss), `level_taper_db` branching,
and precomputed DFT twiddle factors.

## [0.9.2] - 2026-09-21
Changed: renamed the **Live** tab to **Design**, and split the three-tab
layout (Live / OSC / Setup) into four: **Design** (Array, Topology
options, Level taper, Sub bandwidth, Info, the per-sub table), **Setup**
(Units, DSP clock, Environment, Venue → arc, Sub box dimensions --
venue/system parameters), **Alignment** (Group, Pre-alignment delay
lookup, Sub → tops alignment wizard, Floor bounce null -- the
calibration tasks done once per show, previously mixed into Setup), and
**OSC** (unchanged, now last since it's touched far less often than
Design). Tab order is now Design / Setup / Alignment / OSC.

Fixed: the per-sub table stayed pinned to its row-count-derived size when
the window was enlarged by hand, leaving the extra room as blank
scrollable canvas below it instead of the table using it.
`_build_scroll_tab`'s canvas now stretches its embedded content frame's
height to match whenever the canvas itself is given more room than the
content naturally needs (manual resize), letting the table's existing
`fill="both", expand=True` pack absorb the extra space -- same mechanism
already used for the horizontal stretch, generalized to vertical. Only
ever grows content, never shrinks it below its natural height, so
scrolling still kicks in normally when the window is smaller than the
content needs.

## [0.9.1] - 2026-09-21
Changed: split OSC output out of the Live tab into its own **OSC** tab
(Live / OSC / Setup), rather than sharing Live with Array/Topology
options/Level taper/Sub bandwidth/Info/the per-sub table. OSC output is
reached for constantly during a show same as everything else in the old
Live tab, but doesn't need to compete with the per-sub table for space --
the table is the thing you actually watch while running the show.
`_fit_window_height`'s per-tab canvas sizing (added in 0.9.0) generalizes
to a third tab with no other change needed. Bumped the per-sub table's
scroll cap (`_TABLE_MAX_HEIGHT_PX`) 320 -> 480px, showing more rows
before it needs to scroll now that it's not sharing the tab with OSC
output.

Fixed: the window's minimum height floor was a flat 400px, left over
from when there was only ever one view to size. With three independently-
sized tabs, that floor forced ~150-250px of dead space under a
genuinely short tab (OSC output alone only needs about 150px). Dropped
to `_MIN_WINDOW_HEIGHT = 200`.

## [0.9.0] - 2026-09-21
Fixed: the window could request a size taller than the physical screen,
with no cap and no scrollbar to recover the clipped part --
`_fit_window_height` sized purely from its own requested size
(`winfo_reqwidth`/`reqheight`), never checking `winfo_screenwidth`/
`winfo_screenheight`. On Gradient Arc Hybrid (worst case: 14 stacked
topology-option rows) this reliably overflowed a 1080p display, and
since neither column scrolled, Windows just clipped the bottom --
usually the OSC output panel and/or the tail of the per-sub table, i.e.
the two things most likely to matter mid-show. `_fit_window_height` now
clamps both the window and each tab's content to the real screen size,
falling back to scrolling (same Canvas+Scrollbar pattern the per-sub
table already used) for whatever doesn't fit.

Changed: split the old two-column layout (left column always-visible,
right column always-visible) into a **Live** / **Setup** notebook tab.
Live holds what you touch while working a show (Array, OSC output,
Topology options, Level taper, Sub bandwidth, Info, the per-sub table);
Setup holds the panels configured once per show (Units, DSP clock,
Environment, Venue → arc, Sub box dimensions, Group, Pre-alignment,
Sub → tops alignment wizard, Floor bounce null). Previously both were
stacked/side-by-side and always on screen at once, which is most of why
the window overflowed 1080p in the first place. Also moved OSC output
from dead last in the build order to right under Array -- it's the
single most operationally critical control during a show and doesn't
belong buried under Topology options/Level taper/Sub bandwidth/Info/the
whole per-sub table.

Changed: added Windows per-monitor DPI-awareness
(`SetProcessDpiAwareness`, falling back to the older
`SetProcessDPIAware` on Windows 7/8) so a scaled display (125%/150%,
common on laptops) doesn't compound the screen-size budget above with an
extra layer of OS bitmap-upscaling. No-op on non-Windows platforms.

Changed: centralized the field/panel padding that used to be a bare
`padx=5, pady=5` / `padx=10, pady=5` literal repeated at over a hundred
call sites into `FIELD_PAD_X`/`FIELD_PAD_Y`/`PANEL_PAD_X`/`PANEL_PAD_Y`,
tightened slightly to reduce the vertical footprint. Converted the
always-visible per-topology explanatory paragraph (previously a wrapped
label below the per-sub table) into a hover tooltip next to the Topology
dropdown, using the same `_help_icon` pattern every other explanatory
text in this app already uses, instead of permanently eating vertical
space.

## [0.8.2] - 2026-09-20
Fixed: **End-Fire** and **Gradient / Cardioid Pairs** showed their
computed spread position in the wrong per-sub table column under the X/Y
convention feature. Both are front-to-back stacks -- every element
shares one lateral position and spreads only in depth (the README
already said as much: End-Fire's Y is "distance from Sub 1 along the
array", Gradient's is "front/rear depth offset within a pair", and Sub
box dimensions already checks *depth* for both) -- the opposite of every
other computed topology here (Arc, Physical, Progressive, the Arc
Hybrids, Focus/Avoid Point), which are side-by-side lines spread only in
lateral. `_update_table` treated `_compute_positions()`'s result as
always lateral regardless of topology, so in L-Acoustics Mode (Y =
depth) these two showed their depth progression in X instead of Y.
Now routes it to the matching column per topology
(`is_depth_stacked` in `_update_table`, `sad_realtime_osc.py`); verified
against both X/Y conventions and cross-checked that Arc/Physical/Focus/
Avoid/the Arc Hybrids (already correct) didn't regress.

## [0.8.1] - 2026-09-20
Removed the **Subcardioid** preset (α = 0.75) from Pattern. Unlike the
remaining four presets, it has no true null anywhere -- just a shallow
dip that only reaches its textbook ~6 dB figure in the idealized
small-spacing limit. At this app's own default spacing (1.4 m, itself
the ¼λ-optimum recommendation for a 60 Hz passband top), verified
front/rear behaviour is far worse: the pattern fully **inverts** (rear
~24 dB *louder* than front) right around 50-60 Hz -- not an edge case,
the app's own suggested operating point. The other four presets all
degrade gracefully instead of inverting, because each has a genuine
structural null anchoring the pattern at every frequency; Subcardioid's
shallow, unanchored dip has nothing holding it in place as spacing grows
relative to wavelength. Cardioid (α = 0.5) was already this control's
default and stays the default. Still reachable by typing α > 0.5 into
Pattern α by hand -- this removes the one-click preset only, not the
underlying math (`gradient_pair_delay_ms` in `array_math.py` is
unrestricted below α = 1.0, same as before).

## [0.8.0] - 2026-09-20
**Null angle (°)** control for Gradient / Cardioid Pairs and Gradient Arc
Hybrid -- a robust, broadband alternative to Avoid Point for a
noise-sensitive site: dials the pair's already-exact broadband null
directly by bearing (90° through 180° off the pair's own front axis)
instead of only via the less physically intuitive Pattern α. This is not
a new mechanism -- `gradient_null_angle_deg` / `alpha_from_null_angle_deg`
in `array_math.py` just re-parameterize `gradient_pair_delay_ms`'s
existing exact construction (theta_null = acos(alpha/(alpha-1))), so the
null stays exactly as broadband/frequency-independent as Pattern/alpha's
always was. Verified by far-field superposition at every angle across the
full 90-180° range, not just the four named presets -- every case lands
at floating-point zero at every frequency tested, same standard as
Avoid Point's own verification.

Three-way live sync, following the same convention Pattern/alpha already
established: picking a named Pattern sets both alpha and Null angle;
editing Null angle solves for alpha and resets Pattern to custom; editing
alpha directly updates Null angle to match and resets Pattern to custom
(`_sync_null_angle_from_alpha` / `_on_null_angle_edited`). Alpha values
above 0.5 (Subcardioid and wider) have no true null at all, so Null angle
simply stops updating rather than showing a meaningless value -- the
field's own 90-180° range also makes an out-of-range angle unreachable
from that side. No new `.sadrt` field -- entirely derived from the
existing `gradient_alpha`, restored on project load via the same sync
function.

For the two Arc Hybrids specifically, Null angle combines with the
existing array-wide **Steer** control (which shifts the whole array's aim
asymmetrically) to bias a broad rejection zone toward one specific side
of a site, rather than being pinned to a symmetric cone around the
array's own axis -- flagged in the UI help text as the more robust
real-world tool for a genuinely noise-sensitive application than Avoid
Point's single fragile point-null, since it holds up across the whole
sub passband rather than one design frequency and isn't pinned to an
exact, wavelength-fragile XY coordinate.

Fixed in passing: the Pattern combobox itself was still gridded at row 9
-- a leftover from 0.7.0, which moved its label to row 11 to make room
for Avoid Point's own fields but missed updating the combobox's own grid
call to match. Caught while adding Null angle to the same row block, not
by symptom.

## [0.7.0] - 2026-09-20
New topology: **Avoid Point** ("Protection Mode") -- the destructive twin
of Focus Point, for placing an exact broadband null at one XY point (e.g.
a noise-sensitive site). Same physical layout and the same time-alignment
delay law as Focus Point, but with alternating polarity (odd sub normal,
even reversed, `avoid_point` in `array_math.py`) instead of Focus Point's
all-normal polarity, so the aligned arrivals cancel instead of add --
exact at every frequency by construction, the same delay-align-then-invert
mechanism that already makes Gradient/Cardioid's rear null exact, not a
new one. For an odd sub count the extra unpaired sub's polarity group
gets an automatic `20*log10(n_reversed/n_normal)` dB correction so both
groups' total level still balance exactly (visible as a small negative
Gain Trim on that group only). Verified by reconstructing the far-field
sum at several frequencies for both even and odd element counts -- every
case lands at floating-point zero (~1e-15), not merely small. New **Avoid
X** / **Avoid Y** fields (Topology options panel), same controls as Focus
X/Y. Like Focus Point, no Level taper (amplitude shading would unbalance
the exact-cancellation split) and Gain Trim stays a flat computed value.

Honesty note carried into the UI help text and topology note: the null is
exact in arrival-time/phase terms only -- this app has no polar/SPL
prediction, so real-world cancellation depth also depends on each
element's actual level reaching the target (near-field distance-spreading
differences across the array aren't modelled). For a genuinely
noise-sensitive application, cross-check against measurement or a
prediction tool rather than trusting the geometry blind.

New `.sadrt` fields: `array.avoid_x_m`, `array.avoid_y_m`.

## [0.6.0] - 2026-09-20
GUI polish pass -- precision, clutter, and a coordinate convention, plus a
British English pass and site credit:

- **1 mm / 0.1° precision floors**: every length field (Spacing, Radius, box
  dimensions, Group/alignment/venue distances) now quantizes to the nearest
  millimetre on both typed entry and slider drag (`UNIT_DECIMALS`,
  `_make_length_field`'s `commit`, `_on_spacing_slider`/
  `_on_row_spacing_slider`), instead of showing 4 decimal places of whatever
  unit happened to be active -- which meant the same value showed anywhere
  from 0.1 mm to 1 micron of apparent precision depending purely on which
  unit (m/cm/mm) was selected, with the underlying stored value never
  actually rounded. Arc angle gets the same treatment at 0.1°
  (`_labeled_slider`'s new opt-in `decimals` parameter, so Group delay/
  level, Temperature, Humidity, and Altitude are unaffected).
- **Per-sub table cleanup**: dropped the redundant **Gain (0-1 OSC)** column
  (that value still goes out over OSC as `gain`, just no longer duplicated
  in the table); merged **Delay (ms)/(smp)** and **Delay + Group (ms)/(smp)**
  into one column pair with a new **Show delay as** ms/samples toggle in the
  DSP clock panel (`_update_delay_headers`).
- **Gain Trim is read-only** for the four computed topologies -- it was the
  only directly-editable cell in an otherwise read-only row; set it via the
  Level taper panel or Group level instead. Manual mode keeps its editable
  Gain Trim entry, matching its X/Y/Polarity.
- **Array panel split**: everything topology-specific (Arc, Radius, Steer,
  Shape, Ellipse ratio, Row spacing, Progression, Focus X/Y, Pattern/α)
  moved out of "Array" into a new **Topology options** panel that only
  shows the handful of controls the current topology actually uses
  (`_build_topology_options_panel`). Array itself is now a stable Topology/
  Count/Spacing regardless of topology -- Gradient Arc Hybrid no longer
  stacks nine unrelated rows into one box.
- **X/Y convention**: a new selector in Units -- **d&b Mode** (X = depth,
  Y = lateral) or **L-Acoustics Mode** (swapped, default) -- controlling
  which per-sub table column is depth vs lateral, and which of Manual
  mode's typed X/Y fields actually drives the delay calculation
  (`_manual_depth_vars`/`_manual_lateral_vars`). Switching convention
  mid-session re-labels in place without touching any typed Manual
  positions.
- British English spelling and formatting pass across the GUI and README
  (centre, towards, dialled, generalised, metres, em dashes in place of
  `--`).
- Added a freekieaudio.uk credit line and a "100% vibe coded -- use at your
  own risk" disclaimer to the GUI footer and README.

New `.sadrt` field: `units.xy_convention`.

## [0.5.0] - 2026-09-20
Three additions from a beamforming-technology survey against microphone
arrays, steerable loudspeaker columns, and RF phased-array antennas — same
underlying array math, different fields, each already publishing exactly
the piece this app was missing:

- **Chebyshev / Taylor level taper windows**: two more options on the
  existing 9-window **Window** dropdown, the standard antenna-array
  tapers designed to give a *chosen, equal sidelobe level* rather than an
  arbitrary edge attenuation (Dolph 1946 / Taylor 1955) — exactly the gap
  `window_weights`' own docstring used to name ("no Chebyshev/Kaiser/
  Tukey, which need an extra design parameter"). Replace **Max atten
  (dB)** with a new **Sidelobe (dB)** field (default 30, range 10-100)
  when selected; gain trim becomes a literal `20*log10` of the window's
  own weights instead of the other 9 windows' linear remap, so the edge
  elements land at (Chebyshev: exactly; Taylor: approximately) that many
  dB down. Pure-Python ports of `scipy.signal.windows.chebwin`/`.taylor`
  (`_chebyshev_weights`/`_taylor_weights` in `array_math.py`, no new
  dependency — matches this app's existing hand-rolled window set) using
  a manual DFT (`_dft_real`, element counts here are small enough that
  O(n²) is free); verified by reconstructing the array factor and
  confirming every sidelobe lands at exactly the requested dB (n=16,
  30 dB -> every sidelobe -30.00 dB across a full ±90° sweep). Both
  follow Steer the same as the other 9 windows -- `steered_window_
  weights` treats the plain centred n-point array as an interpolated
  shape (`_interp_shape`) and re-centers that, since Chebyshev/Taylor
  have no continuous formula of their own to re-sample the way the
  other 9 windows' `_window_shape` does; re-centering trades away the
  exact equal-ripple property away from center, same honesty trade-off
  `arc_steered_aim_index` already makes for the other windows' own
  steering.
- **Steer-aware grating-lobe spacing limit**: a third readout in Sub
  bandwidth → optimum spacing, shown for Arc / Broadside Steering and
  the two Arc Hybrids, alongside the existing flat ½λ rule of thumb:
  `d < λ / (1 + |sin(Steer)|)`, the phased-array-antenna criterion for
  keeping a spurious lobe out of visible space (`grating_lobe_max_
  spacing_m` in `array_math.py`), evaluated at the same High (Hz) and
  the array's current Steer. Loosest (a full wavelength) at Steer = 0°,
  tightening to exactly ½λ at ±90° -- consistent with (and a rigorous,
  steer-dependent generalization of) the existing rule, which never
  accounted for Steer at all. `OK — ... (... headroom)` / `⚠
  grating-lobe risk: ...`, same phrasing convention as the Sub box
  dimensions collision check. Deliberately scoped to Steer alone, not a
  full grating-lobe model -- doesn't account for a wide Arc angle's own
  additional local curvature.
- **Tunable Gradient/Cardioid pattern**: Gradient / Cardioid Pairs and
  Gradient Arc Hybrid's front/rear pair is no longer a fixed cardioid --
  a new **Pattern** dropdown (Figure-8/Hypercardioid/Supercardioid/
  Cardioid/Subcardioid/"— custom —") plus **Pattern α** slider (0-0.9)
  set the rear element's delay via `transit_ms * α/(1-α)`
  (`gradient_pair_delay_ms` in `array_math.py`), the standard first-order
  differential-array pattern family `E(θ) = α + (1-α)·cos θ`. α = 0.5
  (Cardioid, the default) reproduces the original fixed behaviour
  exactly. Named presets use the standard literature values (0, 0.25,
  0.37, 0.5, 0.75); picking one fills α, editing α resets Pattern to
  custom, same convention as Sub box dimensions' Profile field. Verified
  by direct far-field superposition (not just the small-kd approximation
  the α formula is usually derived from): the null angle this app's
  delay construction produces, `acos(α/(α-1))`, matches the target
  pattern's own null-angle formula exactly at every α tested (e.g.
  hypercardioid α=0.25 -> 109.47°, supercardioid α=0.37 -> 125.97°, both
  exact to the derivation, not just close).
- **Taper cost readout**: a live `taper cost: X.XX dB on-axis, Y.YY dB
  total power (vs. uniform)` line under the Level taper panel, for every
  window (not just Chebyshev/Taylor) -- sidelobe control has a real SPL
  price a prediction plot doesn't show as a line item. On-axis loss
  follows the mean of the *linear* gains (`taper_onaxis_loss_db` in
  `array_math.py`), since a correctly steered array sums in phase on
  axis; total power follows the mean of the *squared* gains
  (`taper_power_loss_db`), always the smaller (less negative) of the two
  since on-axis coherent summation is hurt by tapering more than raw
  radiated power is.

New `.sadrt` fields: `array.gradient_pattern`, `array.gradient_alpha`,
`level_taper.sidelobe_db`.

## [0.4.2] - 2026-09-20
Fixed: the Array panel's FAR readout only refreshed when Angle changed on Arc
/ Broadside Steering specifically -- stale (or stuck at the initial "FAR: -")
on Physical Horizontal Array, Progressive Arc, and both Arc Hybrids, even
though the label itself has shown for all of `ANGLE_TOPOLOGIES` since those
topologies gained an Angle control. FAR is a pure function of Angle
regardless of topology, so the update now runs for the whole set instead of
just `TOPO_ARC`.

## [0.4.1] - 2026-09-20
Ellipse Shape is no longer Physical Horizontal Array-only: **Arc / Broadside
Steering** and both **Arc Hybrids** now have it too. Since those three are
physically a straight line either way, Ellipse ratio scales the *virtual*
curvature used for delay (`_arc_column_delays_s`'s sagitta term, now takes a
`depth_scale` parameter threaded through `arc_steering`, `end_fire_arc_hybrid`,
`gradient_arc_hybrid`) instead of a real physical placement -- same ratio,
same effect on the pattern, no placement/rotation to touch. `depth_scale =
1.0` reproduces each topology's existing circle math exactly (verified
bit-for-bit). Steer's own linear ramp is deliberately *not* scaled by Ellipse
ratio -- it's an independent superposition regardless of curvature depth.

Venue → arc (FAR) gains a second, independent action: an **"ellipse ratio: X"
+ "Use"** row (`ellipse_ratio_from_far`) alongside the existing "Set arc".
The two are now fully decoupled -- "Set arc" only ever touches Angle, "Use"
only ever touches Ellipse ratio -- so either can be applied without the
other, instead of "Set arc" silently doing both at once (how the FAR < 1
Ellipse case worked in 0.4.0, Physical Horizontal Array only). New
`ELLIPSE_TOPOLOGIES` set (Physical Horizontal Array, Arc / Broadside
Steering, both Arc Hybrids) drives the Shape/Ellipse ratio controls'
visibility across all four the same way `ANGLE_TOPOLOGIES` already does for
Angle-related panels.

## [0.4.0] - 2026-09-20
Three more array-shape extensions (none part of S.A.D., all this app's own,
no polar/SPL prediction to verify any of them against beyond the ratio=1.0/
uniform boundary cases that do reduce exactly to existing verified math):

- **Ellipse shape** for Physical Horizontal Array: a new Shape selector
  (Circle/Ellipse) scales *only* depth by a new Ellipse ratio
  (`physical_ellipse_layout` in `array_math.py`), keeping lateral spread and
  coverage angle unchanged; ratio = 1.0 reproduces the existing circle
  exactly. Rotation is fixed at 0° for Ellipse (not computed -- subs treated
  as omnidirectional enough at these frequencies to skip the true
  tangent-direction math). Linked to venue Length/Width via `angle_from_far_
  ellipse` / `ellipse_ratio_from_far`, which -- unlike the circle's own
  `arc_from_far` -- are defined for FAR < 1 too (a venue wider than it is
  deep): Angle pins at 180°, Ellipse ratio flattens instead, continuous with
  the circle's own FAR = 1 answer.
- **Progressive Arc**: same physical model as Physical Horizontal Array
  (every element on one real circle, so Delay stays 0 and Rotation is the
  true local angle) but with a non-uniform angular step between adjacent
  elements -- a "J-array" spread. New Progression ratio (center:edge step
  ratio, 1.0-8.0) `progressive_arc_layout`; ratio = 1.0 reproduces Physical
  Horizontal Array exactly. Collision check and Level taper extended to
  cover it (always centered, no Steer, like Physical).
- **Focus Point** ("Destruction Mode"): elements in a straight line, delayed
  so their output converges on one target point (Focus X/Y) at the same
  instant -- standard near-field acoustic focusing, exact by construction
  (`focus_point` in `array_math.py`).

Also: `_set_arc_from_venue`'s "stays in place vs. switches to Arc / Broadside
Steering" rule is now driven by one shared `ANGLE_TOPOLOGIES` set (also used
for the Angle/FAR/taper panels' visibility) instead of a separately
maintained condition -- Physical Horizontal Array and the new Progressive Arc
now also stay in place when you press "Set arc" (previously only Arc /
Broadside Steering and the two Hybrids did; Physical used to get knocked back
to Arc / Broadside the same way the Hybrids did before the 0.3.1 fix).

New `.sadrt` fields: `shape`, `ellipse_ratio`, `progression_ratio`,
`focus_x_m`, `focus_y_m`, plus two new topology keys.

## [0.3.1] - 2026-09-20
Fixed: "Set arc" (Venue → arc panel) unconditionally forced the topology to
plain Arc / Broadside Steering, silently knocking you out of an Arc Hybrid
topology (and its Row spacing) every time you used it. Now it only
topology-switches when starting from something whose Angle doesn't mean the
same thing (Physical Horizontal Array, End-Fire, Gradient, Manual) --
starting from Arc / Broadside Steering or either Arc Hybrid, it applies the
solved angle in place. See `_set_arc_from_venue` in `sad_realtime_osc.py`.

## [0.3.0] - 2026-09-20
Two new topologies, this app's own extension (not from S.A.D.): **End-Fire Arc
Hybrid** and **Gradient Arc Hybrid**. Each column is a 1:1 front/rear
End-Fire or Gradient pair, and the columns themselves are arc-steered exactly
like Arc / Broadside Steering (same symmetric, Steer-able delay pattern,
factored out into `_arc_column_delays_s` in `array_math.py` and shared with
`arc_steering`). New **Row spacing** field with its own slider (front-to-back
depth within a column, separate from the existing Spacing field, which
becomes column-to-column) and a live **¼λ** readout next to it. Level taper,
FAR, Steer, and the Venue solver's angle all carry over from Arc / Broadside
Steering; Sub box dimensions now checks both axes (column spacing vs. width,
row spacing vs. depth) for these two. Count label becomes "Columns"; max 24
columns (48 subs). Sub bandwidth panel gains an **optimum row spacing (¼λ)**
row with its own "Use" button, always ¼ wavelength regardless of the ½λ rule
the column Spacing row uses for these two topologies. Persisted in `.sadrt`
project files (`row_spacing_m`, two new topology keys). See
`end_fire_arc_hybrid` / `gradient_arc_hybrid` in `array_math.py` and the
Topologies section of README.md.

## [0.2.1] - 2026-09-19
"New" button in the Project panel resets every setting to factory defaults
(with a confirmation prompt) -- turns off Live send too, same as Load. Goes
through the same tolerant `apply_project_dict` path as loading a file
(`project_io.default_project_dict()`), so there's one reset implementation,
not two that could drift apart.

## [0.2.0] - 2026-09-19
Save/load project files (`.sadrt`, plain JSON) via a new **Project** panel:
Name/notes field, Save / Save As / Load. Persists every setting on screen
(array, taper, environment, group, sub box, venue, alignment wizard, OSC
target, per-sub Manual data). "Live send" is never restored from a loaded
file -- always starts off, so opening a project can't immediately stream OSC
to a stale host. Tolerant loader: missing fields fall back to current
defaults, unrecognized/out-of-range values are clamped or ignored with a
warning dialog rather than crashing. See `project_io.py`.

## [0.1.0] - 2026-09-19
Baseline: End-Fire, Gradient/Cardioid, Physical Horizontal Array, Arc/Broadside
Steering, and Manual topologies with live OSC output, sub profiles, and
pre-align delay import.

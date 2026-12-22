# Change Log

This file summarizes the changes and improvements included in the current
Command Resource Reporter (CRR) project.

**Repository:** [github.com/OmarHanii-bit/Command-Resource-Reporter](https://github.com/OmarHanii-bit/Command-Resource-Reporter)

## Current project — 2026-12-01

### Execution and reporting

- Added supervised command execution with process timing, CPU, memory, page
  fault, and I/O metrics. Windows Job Objects account for child processes;
  POSIX builds use the available process resource counters.
- Improved timeout, cancellation, process-launch error handling, and redirected
  output drainage to avoid GUI hangs and pipe deadlocks.
- Terminate and clean up a suspended child if resuming its main thread fails.
- Retained human-readable, JSON, and CSV reports, with diagnostics kept
  separate from machine-readable report output.
- Documented that CRR executes commands with the caller's permissions and is
  not a sandbox; shell interpretation and untrusted command strings require care.
- Reduced benchmark-summary temporary memory by calculating statistics
  directly from completed run records.

### Benchmark analysis

- Added Exponential Moving Average (EMA) smoothing for repeated wall-time
  measurements, using `alpha = 0.30`.
- Added Z-score outlier detection; measurements with `|z| >= 2.0` are flagged.
- Added configurable wall-time threshold detection for runs at or above the
  selected limit.
- Added analysis output to benchmark reports without changing the existing
  metric serialization formats.
- Added GUI Analysis Settings for a custom benchmark wall-time limit and
  configurable target/CRR CPU and RSS warning thresholds. The existing values
  remain the defaults, and blank wall-time means the benchmark mean.
- Added the three algorithm results and the run's warning limits to GUI JSON
  and CSV exports. JSON adds metadata objects; CSV appends columns, preserving
  all existing report keys and columns. Settings are snapshotted at run start.

### GUI dashboards and results

- Added live target monitoring to the native Win32 GUI. The live chart displays
  raw CPU and current root-process RSS samples alongside incremental EMA lines.
- Added a CRR self-performance display for the reporter's CPU and memory use,
  separately from the target's measurements.
- Added raw and EMA RSS series to the live GUI chart, matching the existing
  raw/EMA CPU presentation.
- Added completed-run comparison charts for wall time, EMA, batch mean,
  Z-score outliers, threshold hits, CPU utilization, and peak RSS.
- Wired the custom GUI wall-time threshold into benchmark chart analysis and
  the configurable limits into live target and CRR self-warning indicators.
- Updated the results pane to show charts together with the original text
  report. **Expand Chart** enlarges the plots; **Show Report** restores the
  combined view.
- Preserved report scrolling and export/copy behavior: exports contain the
  formatted report, not chart pixels.
- Added reproducible GUI screenshot capture and interaction checks for the
  chart/report layout and key controls.

### Build, verification, and documentation

- Improved GUI resizing and input validation, and gated controls during active
  runs to prevent conflicting operations.
- Expanded real-GUI interaction checks to validate settings, custom threshold
  application, and parsed JSON/CSV analysis output; stabilized Save As testing
  by waiting for modal success dialogs to close before starting the next export.
- Added GUI checks for Save As cancellation, existing-file overwrite
  confirmation, and Copy Report; clipboard tests restore the prior contents
  when its formats can be safely snapshotted.
- Made the Windows build stop immediately if any of the seven test workloads
  fails to compile.
- Added `EXECUTION_GUIDE.md` with build/run instructions, output explanations,
  graph legends, screenshot guidance, test commands, and a source-file map.
- Clarified that the POSIX build/runtime path is included but unvalidated;
  verified build and test results apply to Windows only.
- Added Project #98 identification and corrected report descriptions of timer
  precision, aggregate page faults, observer overhead, and the seven workloads.
- Added execution-guide references and clarifying comments to code, build,
  test, and resource files.
- Consolidated redundant project documentation artifacts.

## GUI implementation locations

- `src/gui/gui_main.c` manages GUI controls, background execution, live
  progress, self-performance values, result/report layout, and chart updates.
- `src/gui/chart.c` and `src/gui/chart.h` implement the embedded GDI charts and
  bounded live-sample history.
- `tools/capture_gui.ps1` captures the documented GUI scenarios.
- `tools/test_gui_interactions.ps1` checks native GUI interactions.

For detailed usage and interpretation, see [EXECUTION_GUIDE.md](EXECUTION_GUIDE.md),
[README.md](README.md), and [REPORT.md](REPORT.md).

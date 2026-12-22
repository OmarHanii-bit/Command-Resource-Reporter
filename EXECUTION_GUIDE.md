# Command Resource Reporter Execution Guide

This guide explains how to build and run CRR, how to read its terminal and GUI
results, what each chart displays, and where every implementation file fits.
The source-file comments link here for the end-to-end workflow.

**Repository:** [github.com/OmarHanii-bit/Command-Resource-Reporter](https://github.com/OmarHanii-bit/Command-Resource-Reporter)

## 1. Build the project

Clone the repository and open its root:

```cmd
git clone https://github.com/OmarHanii-bit/Command-Resource-Reporter.git
cd Command-Resource-Reporter
```

Open Windows Command Prompt or PowerShell in the repository root. The Windows
build requires MinGW-w64 GCC and `windres` on `PATH`.

```cmd
build.bat
```

The build produces:

| Output | Purpose |
| :--- | :--- |
| `bin\crr.exe` | Command-line process/resource reporter |
| `bin\crr_gui.exe` | Native Windows GUI with live and benchmark graphs |
| `bin\test_runner.exe` | Core unit and integration test runner |
| `bin\cpu_burn.exe`, `mem_burn.exe`, `sleep_delay.exe` | CPU, memory, and elapsed-time test workloads |
| `bin\child_spawner.exe`, `fail_crash.exe`, `output_flood.exe`, `orphan_spawner.exe` | Process-tree, failure, pipe-drain, and detached-descendant workloads |
| `build\libcrr.a` | Shared core library used by the CLI and GUI |

GNU Make is also supported:

```cmd
mingw32-make all
mingw32-make test
```

The Makefile includes a POSIX path (`make all` / `make test`) that skips the
Windows-only Win32 GUI, but that path has **not been built or run on Linux/macOS
for this submission**. The verified build and test results are Windows-only.
`mingw32-make clean` removes generated `bin` and `build` directories on Windows.

## 2. Run the CLI

Basic form:

```cmd
.\bin\crr.exe [options] -- <command> [arguments...]
```

The `--` separates CRR options from the command being measured. For example:

```cmd
.\bin\crr.exe -- ping 127.0.0.1 -n 3
.\bin\crr.exe -q -- .\bin\sleep_delay.exe 1000
.\bin\crr.exe -q -n 3 --analyze --wall-time-threshold 0.5 -- .\bin\cpu_burn.exe 600
```

Useful options:

| Option | Effect |
| :--- | :--- |
| `-t`, `--timeout <ms\|s\|m>` | Stop a run after the specified duration |
| `-n`, `--repeat <count>` | Run a command repeatedly and summarize completed runs |
| `-f`, `--format human\|json\|csv` | Select the report format |
| `-o`, `--output <file>` | Write the normal report to a file |
| `-d`, `--dir <directory>` | Set the target process working directory |
| `-q`, `--quiet` | Suppress target stdout/stderr |
| `-c`, `--capture` | Capture target stdout/stderr and print it with the result |
| `--no-children` | Disable Windows Job Object process-tree accounting |
| `--analyze` | Analyze repeated wall times with EMA and Z-score |
| `--wall-time-threshold <seconds>` | Flag run times at or above this limit; also enables analysis |
| `--cpu-threshold <percent>` | Alert on live CPU and flag completed runs at or above this limit |
| `--memory-threshold <MiB>` | Alert on live RSS and flag completed runs at or above this peak-RSS limit |
| `--self-cpu-threshold <percent>` | Set CRR's own CPU warning limit (default: 5%) |
| `--self-memory-threshold <MiB>` | Set CRR's own peak-RSS warning limit (default: 128 MiB) |
| `-h`, `--help` | Print all supported options and examples |

Example JSON and CSV reports:

```cmd
.\bin\crr.exe -q -f json -- .\bin\sleep_delay.exe 500
.\bin\crr.exe -q -f csv -- .\bin\cpu_burn.exe 500
```

### CLI output and interpretation

- The normal report is written in human, JSON, or CSV format. It includes
  execution status, elapsed wall time, user/kernel/total CPU time, CPU
  utilization, peak resident set (working set), peak commit/pagefile usage,
  page faults, I/O, and process-tree information when available.
- Target output is normally inherited by the console. `-c` captures and prints
  it; `-q` suppresses it.
- Analysis, threshold alerts, resource-limit decisions, and CRR self-performance
  diagnostics are written to **stderr**. This keeps JSON/CSV stdout and `-o`
  report files parseable and unchanged.
- A resource-limit `OVER` result is informational; crossing a threshold does
  not by itself change the target exit code or report schema.
- Windows live CPU is expressed as a percentage of one core and may exceed
  100% for multi-core process trees. Live RSS is the root process's current
  working set; the completed-run memory limit uses the root process's peak
  working set.

## 3. Understand the three benchmark algorithms

The algorithms consume repeated wall-time samples in execution order. The GUI live chart also applies the same EMA, Z-score, and threshold logic to its rolling 120-sample CPU/RSS window; those transient markers are described in section 4.

| Algorithm | Formula and output | How to interpret it |
| :--- | :--- | :--- |
| Exponential Moving Average (EMA) | `E1 = x1`; `Et = alpha * xt + (1 - alpha) * E(t-1)`. CRR uses `alpha = 0.30`. | Smooths timing noise and follows recent trends. A higher EMA means the smoothed durations are increasing; EMA is not an anomaly verdict. |
| Z-score outlier detection | `zi = (xi - mean) / sample_stddev`; CRR marks `abs(zi) >= 2.0`. | Positive scores are slower than the batch mean; negative scores are faster. A marked sample is unusual relative to this batch, not necessarily over a service budget. Constant or insufficient samples do not produce outliers. |
| Threshold detection | Mark when `xi >= threshold`. | Flags absolute budget crossings. With `--wall-time-threshold`, the CLI uses the supplied seconds; otherwise the CLI and GUI use the batch mean. The GUI's **Analysis Settings...** can supply a custom threshold. Equality is a hit. |

Together, EMA shows trend, Z-score shows relative deviation, and threshold
detection shows an absolute limit crossing. One run can have any combination
of these signals. A flag is evidence to inspect, not proof of a regression.

For multi-run CLI analysis, each stderr row reports `Run`, `Measured`, `EMA`,
`Z-score`, `Outlier`, and `Threshold`. For configured CPU/RSS limits, the
additional per-run output reports measured CPU utilization and peak RSS with
`OVER` or `within`.

## 4. Run the GUI and read its results

Launch the native application:

```cmd
.\bin\crr_gui.exe
```

For a reproducible single-run demonstration:

1. Set **Working directory** to `.\bin` (relative to the repository root).
2. Enter `cpu_burn.exe 3000` (or click the **CPU Burn** preset).
3. Leave **Repeat count** at `1`, then click **Run Benchmark / Report**.
4. Observe the live graph while the workload runs. When it finishes, the
   results ListView is on the left and the original child-output/report text
   stays in the lower part of the right-hand pane.
5. Click **Expand Chart** to show the graph at full height. Click **Show Report**
   to restore the graph-above-report layout.

For completed-run comparison, set **Repeat count** to `3` and run the same
command. The left ListView changes to benchmark statistics, while the right
pane shows the completed-run graphs above the benchmark report.

### GUI results table and text report

- The left ListView shows individual metrics for a single run, or mean/min/max/
  standard deviation rows for a repeated benchmark.
- The text pane on the right includes captured child stdout/stderr followed by
  the normal formatted report. It is scrollable; long report lines may require
  horizontal scrolling.
- **Export JSON...**, **Export CSV...**, and **Copy Report** apply to the normal
  report, not to the transient graph pixels.
- **Clear** resets the displayed output and graph history. Starting another
  run starts a new live sample history.
- Timeout and repeat count accept whole numbers. `0` means no timeout; repeat
  count must be between 1 and 10,000.
- **Analysis Settings...** opens a validated dialog for five finite,
  non-negative values: wall-time threshold (seconds; blank selects the
  benchmark mean), target CPU warning (%), target RSS warning (MiB), CRR self
  CPU warning (%), and CRR self RSS warning (MiB). Defaults are 80% / 512 MiB
  for the target and 5% / 128 MiB for CRR. Settings are snapshotted when a run
  starts, so edits apply to later runs and exports reflect the settings used
  by the completed run.
- For multi-run GUI exports, JSON adds `resource_warning_limits` and an
  `analysis` object containing EMA values, Z-scores/outlier flags, and the
  threshold value/source/hits. CSV appends `wall_time_ema_sec`,
  `wall_time_z_score`, `wall_time_outlier`, `wall_time_threshold_sec`,
  `wall_time_threshold_hit`, and the four target/CRR warning-limit columns.
  Original JSON fields and CSV columns are retained. For a single run, JSON
  records `analysis: null`; CSV analysis cells are empty.

### What each GUI graph means

| Graph / indicator | Data shown | Color and decision rule |
| :--- | :--- | :--- |
| Live target CPU | CPU utilization samples during execution | Blue = raw interval CPU; orange = EMA with alpha `0.30`; dashed line = configured CPU warning limit (omitted with an `(off-scale)` label when far from the data); red circle = live-window Z-score outlier (`\|z\| >= 2`); purple square = latest sample at/above the limit |
| Live target memory | Current root-process resident working set over time | Green = raw RSS; orange = EMA with alpha `0.30`; dashed line = configured RSS warning limit when on scale; red circle = live-window Z-score outlier (`\|z\| >= 2`); purple square = latest sample at/above the limit; displayed in MiB |
| Live self-performance gauges | CRR process CPU and current RSS while supervising | Red when CRR CPU or current RSS is above its configured limit (defaults: 5% / 128 MiB) |
| Benchmark wall time | One measured duration per completed run, EMA, and configured threshold | Blue = measurements; orange = EMA; dashed line = custom limit or mean; red circle = `|z| >= 2`; purple square = at/above the selected threshold |
| Benchmark CPU | Target CPU utilization per run | Green line |
| Benchmark peak RSS | Target peak resident working set per run | Purple line |

The live chart keeps at most 120 samples in a fixed-size ring. CPU and RSS
each display raw samples alongside an incremental EMA. The same 120-sample
window is also passed to `crr_detect_zscore_outliers()` (cutoff `|z| >= 2`, red
circles) and `crr_detect_threshold()` against the configured target CPU/RSS
warning limits (dashed limit line, purple square on the latest sample when
at/above the limit). These live indicators are transient and separate from the
completed-run benchmark analysis. The target CPU warning defaults to **above
80% of one core**; current root-process RSS defaults to `HIGH` above
**512 MiB**. If a configured limit is too far from the current data range to
plot without flattening the series, the dashed line is omitted and the legend
shows `(off-scale)`. The self-performance gauges default to **5% CPU** and
**128 MiB current RSS**. All four limits can be changed through **Analysis
Settings...**; the GUI's wall-time threshold is configurable there as well. The
chart and live status are monitoring views; the final text report keeps its
established metrics and schema.

The GUI's CRR CPU percentage is CRR process CPU time divided by the total
supervised target wall time. The CLI reports its own CPU and peak RSS after
each run. Very short runs can make these ratios noisy because Windows CPU-time
counters have finite granularity; self-performance values describe the
observer, not the target.

In the compact combined layout, benchmark plots use small sparkline-style
panels so the report remains visible below them. **Expand Chart** shows axes
and larger plots when you need to inspect graph details. Every plot draws an
inline legend with a color or marker swatch and label: live CPU/RSS show `raw`,
`EMA`, and `limit …` (with `(off-scale)` when the limit is not drawn), the
benchmark wall-time panel shows `measured`, `EMA`, and `custom limit` or
`batch mean`, and the heading of both chart modes identifies the red circle
(`Z outlier`) and purple square (`threshold hit`). The self-performance title
notes that the bar is the current value and the dark tick is the configured
limit.

## 5. Generate GUI screenshots

After building the GUI, capture real GUI outcomes with:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\capture_gui.ps1
```

The script saves PNGs to `docs\screenshots\`:

| File | Scenario |
| :--- | :--- |
| `01_gui_idle.png` | Startup controls and ready state |
| `02_gui_results.png` | Single-run graph, metrics, and text report |
| `03_gui_benchmark.png` | Three-run comparison graph, statistics, and report |
| `04_gui_launch_failure.png` | Missing command is reported as a launch failure |
| `05_gui_live_chart.png` | Live target raw/EMA CPU and RSS with limit line, Z/hit markers, and self-performance gauges |
| `06_gui_benchmark_chart.png` | Expanded completed-run comparison graph |

These are screenshots of actual executions, not illustrative/mock data. The
capture script refreshes the existing screenshots when it runs.

## 6. Run the regression tests

```cmd
run_tests.bat
```

The batch file builds the project if `bin\test_runner.exe` is missing, then
runs the unit and integration suites. Alternatively:

```cmd
mingw32-make test
```

The runner covers formatting, statistics and algorithms, serialization,
threshold validation, CLI output channels, timing, CPU, memory, timeout,
captured output, pipe-drain regressions, exit codes, and Windows process-tree
tracking (98 assertions across 17 suites). Its final summary reports passed
and failed assertions; a nonzero failure count means the suite failed.

For real-GUI interaction checks (including settings validation, custom
threshold use, JSON/CSV saved-content checks, empty/single-sample charts, and
responsiveness while the live sample ring wraps), after building, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\test_gui_interactions.ps1
```

The interaction script runs 57 checks covering live metrics and charts,
report/chart layout, resizing, execution and analysis-setting validation,
custom thresholds, Save As cancellation and overwrite confirmation, JSON/CSV
exported analysis contents, Copy Report with pre-test clipboard restoration,
export gating, cancellation, and close behavior. Clipboard checks are skipped
if the original clipboard formats cannot be safely preserved.

## 7. Source-file execution map

| File | Role in execution |
| :--- | :--- |
| `Makefile` | Cross-platform targets for building the core library, CLI, GUI, workloads, and tests. |
| `build.bat` | Windows GCC/windres build producing all `bin\` executables and the static library. |
| `run_tests.bat` | Ensures the test runner exists, then executes it. |
| `include\crr.h` | Shared options, metrics, output buffers, status codes, and report data contracts. |
| `include\crr_platform.h` | Selects Windows or POSIX system headers and platform definitions. |
| `include\crr_executor.h` | Declares the process supervisor and live-progress callback contract. |
| `include\crr_formatter.h` | Declares human/JSON/CSV report formatting and output-writing APIs. |
| `include\crr_stats.h` | Declares descriptive statistics, EMA, Z-score, and threshold APIs. |
| `include\crr_version.h` | Shares version and product metadata between binaries. |
| `src\cli\main.c` | Parses CLI options, supervises commands, and routes reports/diagnostics. |
| `src\core\crr_executor_win.c` | Windows process creation, Job Objects, live CPU/RSS, timing, pipes, memory, and I/O metrics. |
| `src\core\crr_executor_posix.c` | Included POSIX process lifecycle and available resource metrics; build/runtime are unvalidated, and GUI live target sampling is Windows-only. |
| `src\core\crr_stats.c` | Calculates benchmark summaries and the three analysis algorithms. |
| `src\core\crr_formatter.c` | Serializes metric structures as human-readable, JSON, or CSV reports. |
| `src\gui\gui_main.c` | Owns the GUI controls, background worker, results table/report pane, live telemetry, and pane layout. |
| `src\gui\chart.c` | Draws live and completed-run graphs plus CRR self-performance gauges with Win32 GDI. |
| `src\gui\chart.h` | Declares the chart control API and bounded live-sample structure. |
| `src\gui\resource.rc` | Embeds the Windows manifest and visual-style/DPI resources. |
| `src\gui\app.manifest` | Enables Common Controls v6 and Windows DPI awareness for the GUI. |
| `tests\test_runner.c` | Runs core unit/integration assertions and prints the test summary. |
| `tests\test_workloads\cpu_burn.c` | Generates controlled CPU work for utilization tests and graph demonstrations. |
| `tests\test_workloads\mem_burn.c` | Commits/touches pages to test resident-memory and page-fault measurement. |
| `tests\test_workloads\sleep_delay.c` | Produces a known wall-time interval with little child CPU use. |
| `tests\test_workloads\child_spawner.c` | Creates descendants for Job Object process-tree verification. |
| `tests\test_workloads\fail_crash.c` | Returns a chosen failure code or deliberately faults for status handling tests. |
| `tests\test_workloads\output_flood.c` | Fills redirected pipes to test deadlock-free drainage. |
| `tests\test_workloads\orphan_spawner.c` | Leaves a descendant holding an inherited pipe after the root exits. |
| `tools\capture_gui.ps1` | Runs GUI demonstrations and saves the six documented screenshots. |
| `tools\test_gui_interactions.ps1` | Automates native GUI interaction and behavior assertions on Windows. |

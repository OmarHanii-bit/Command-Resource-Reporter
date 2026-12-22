# Command Resource Reporter (CRR)

[![Language](https://img.shields.io/badge/Language-C11-00599C.svg)](https://en.wikipedia.org/wiki/C11_(C_standard_revision))
[![Platform](https://img.shields.io/badge/Platform-Windows%20tested%20%7C%20POSIX%20unvalidated-blue.svg)](https://en.wikipedia.org/wiki/Microsoft_Windows)
[![Build](https://img.shields.io/badge/Build-GCC%20%7C%20Make-success.svg)](#building-the-project)
[![Tests](https://img.shields.io/badge/Tests-98%2F98%20Passing-brightgreen.svg)](#testing-and-validation)
[![Repository](https://img.shields.io/badge/Repository-GitHub-181717.svg?logo=github)](https://github.com/OmarHanii-bit/Command-Resource-Reporter)

> **Systems Programming Tool (Intermediate Level)**: A systems utility implemented strictly in the **C Programming Language** that executes commands and reports operating-system measurements, including elapsed wall time, user and kernel CPU time, CPU utilization, peak resident set size (Peak Working Set / Max RSS), total page faults, file/device I/O counters, and recursive child process accounting via Windows Job Objects.

> **Source repository:** [github.com/OmarHanii-bit/Command-Resource-Reporter](https://github.com/OmarHanii-bit/Command-Resource-Reporter)
>
> **Execution guide:** [EXECUTION_GUIDE.md](EXECUTION_GUIDE.md) covers build and run commands, CLI outputs, GUI results, graph legends, screenshots, and a map of every code file.
>
> **Change log:** [CHANGES.md](CHANGES.md) summarizes the implemented execution, analysis, GUI dashboard, and documentation improvements.
>
> **Presentation & template:** [CRR_Presentation.pptx](docs/presentation/CRR_Presentation.pptx) · [CRR_Presentation.pdf](docs/presentation/CRR_Presentation.pdf) · [slide-by-slide outline](docs/presentation/CRR_Presentation_Outline.md) · [filled course template (DOCX)](docs/templates/CRR_Project_Template_Filled.docx) · [filled course template (PDF)](docs/templates/CRR_Project_Template_Filled.pdf)

---

## Table of Contents
1. [Project Overview](#project-overview)
2. [Key Features](#key-features)
3. [Architecture and Design](#architecture-and-design)
4. [Project Directory Layout](#project-directory-layout)
5. [Prerequisites](#prerequisites)
6. [Building the Project](#building-the-project)
7. [Running the CLI Application](#running-the-cli-application)
8. [Running the GUI Control Panel](#running-the-gui-control-panel)
9. [Testing and Validation](#testing-and-validation)
10. [Sample Output](#sample-output)
11. [Known Limitations](#known-limitations)

---

## 1. Project Overview

Performance optimization and systems troubleshooting require exact empirical measurements of resource consumption. While standard command line shells report execution success or failure, they do not provide detailed systems-level metrics regarding memory footprints, operating system page faults, kernel context switches, or disk transfer rates.

**Command Resource Reporter (CRR)** bridges this gap. It acts as a transparent, high-precision process supervisor that spawns target commands, attaches native operating system accounting facilities, monitors execution asynchronously, and serializes comprehensive resource reports in Human-readable, JSON, and CSV formats.

### Team and code ownership

The ownership tags at the start of source files map these responsibilities to the project modules:

| Member | Student ID | Role | Primary modules |
| :--- | :--- | :--- | :--- |
| Omar Hani Mohamed | `692400470` | Team Lead & Systems Architect | `crr.h`, `crr_platform.h`, CLI, build scripts |
| Eslam Mohamed Abdelmoniem | `692400314` | Kernel & Process Lead | Windows process lifecycle, `crr_executor.h` |
| Ahmed Mohamed Ahmed | `692400377` | Job Objects & Tree Accounting | Windows process tree, `child_spawner.c` |
| Mariam Wagih | `692400619` | Memory & PSAPI Specialist | Windows memory metrics, `mem_burn.c` |
| Mariam Yasser Abobakr | `692400268` | Timer & Benchmark Statistics | `crr_stats.c/.h`, timing workload, analysis algorithms |
| Haneen Gamal | `692400593` | I/O & Data Formatters | Pipe I/O and `crr_formatter.c/.h` |
| MennaAllah Gamal Ali | `692400739` | GUI Front-End Engineer | Win32 GUI, resources, manifest |
| Basmala Darwish | `692400400` | Test Harness & Workloads | Workload programs and `run_tests.bat` |
| Habiba Mohamed Omar | `692400714` | QA, Verification & Documentation | Test runner, `README.md`, `REPORT.md` |

The same nine-member roster (names, IDs, groups F1/C1/C4) is carried into the filled course template — [DOCX](docs/templates/CRR_Project_Template_Filled.docx) · [PDF](docs/templates/CRR_Project_Template_Filled.pdf) — and the technical deck — [PPTX](docs/presentation/CRR_Presentation.pptx) · [PDF](docs/presentation/CRR_Presentation.pdf) · [outline](docs/presentation/CRR_Presentation_Outline.md). Grading columns in the template are left blank for the evaluator.

---

## 2. Key Features

- **Strict C Implementation**: Written 100% in standard C (C11), without C++, external runtime dependencies, or bloated GUI frameworks.
- **High-Resolution Wall-Clock Timer**: Uses `QueryPerformanceCounter` on Windows and `clock_gettime(CLOCK_MONOTONIC)` on POSIX to measure elapsed time. Counter resolution is not a guarantee of end-to-end accuracy; results depend on the platform and runtime conditions.
- **Precise CPU Accounting**: Measures both **User Mode CPU Time** (time executing application code) and **Kernel/System CPU Time** (time executing OS system calls), alongside overall **CPU Utilization Percentage**.
- **Memory Profiling (Peak RSS)**: Tracks physical memory resident in RAM (**Peak Working Set Size**) via Windows Process Status API (`GetProcessMemoryInfo` / `PSAPI`), commit charge, and total OS-reported page faults. The public metric does not split soft/minor and hard/major faults.
- **Process Tree & Child Aggregation**: Utilizes native **Windows Job Objects** (`CreateJobObject`, `AssignProcessToJobObject`, `JOBOBJECT_EXTENDED_LIMIT_INFORMATION`) to track and aggregate resource usage across an entire process tree, ensuring child processes spawned by shell scripts or compilers are fully accounted for.
- **I/O Counters**: Records exact byte counts and operation frequencies for file and device read/write calls via `GetProcessIoCounters`.
- **Configurable Timeout Enforcement**: Automatically terminates runaway or hanging processes after a user-defined threshold (`--timeout <time>`).
- **Benchmark / Repeat Mode**: Supports running benchmarks $N$ times (`--repeat <N>`) and calculating full descriptive statistics: minimum, maximum, sample mean, and standard deviation ($\sigma$).
- **Benchmark Time-Series Analysis**: Optional `--analyze` processing applies EMA smoothing, Z-score outlier detection, and a wall-time threshold to repeated measurements.
- **Low-Memory Statistics**: Benchmark summary computation reads metrics directly from run records instead of allocating nine temporary arrays.
- **Live Performance Dashboard**: The GUI plots the latest 120 target CPU and current RSS samples, each with raw measurements, an EMA overlay, a dashed configured limit line when on scale, live-window Z-score outlier markers, and a latest-sample threshold-hit marker. **Analysis Settings...** configures the target CPU/RSS warning limits (defaults: 80% and 512 MiB).
- **Benchmark Lab Charts**: Repeated GUI runs plot wall time with EMA, a configurable threshold (blank uses the batch mean), Z-score outlier markers, CPU utilization, and peak RSS.
- **Benchmark Lab Resource Checks**: Optional CLI limits emit live CPU/RSS alerts when crossed and flag completed runs at or above the configured threshold.
- **CRR Self-Performance Dashboard**: The GUI reports live CRR CPU/current RSS and plots configurable threshold gauges; the CLI reports CPU/peak RSS after each run. Defaults are 5% CPU and 128 MiB RSS.
- **Multi-Format Serialization**: Emits cleanly formatted ASCII tables, RFC 8259-compliant JSON (`--format json`), or RFC 4180-compliant CSV (`--format csv`).
- **GUI Analysis Exports**: JSON exports add EMA, Z-score, threshold results, and the warning limits used; CSV exports append corresponding columns while preserving existing fields.
- **Native Dual Interface**: Includes both a robust command-line interface (`crr.exe`) and an interactive graphical control panel (`crr_gui.exe`) built with pure Win32 API and common controls.

---

## 3. Architecture and Design

```
+-----------------------------------------------------------------------------------+
|                        COMMAND RESOURCE REPORTER (CRR)                            |
+-----------------------------------------------------------------------------------+
|   CLI Application (crr.exe)       |       GUI Control Panel (crr_gui.exe)         |
|   src/cli/main.c                  |       src/gui/gui_main.c                      |
+-----------------------------------+-----------------------------------------------+
                                    |
                                    v
+-----------------------------------------------------------------------------------+
|                          CORE ENGINE LIBRARY (libcrr.a)                           |
+-----------------------------------------------------------------------------------+
|  Process Supervisor & Timer       |  Data Formatters      |  Benchmark Statistics |
|  crr_executor_win.c / posix.c     |  crr_formatter.c      |  crr_stats.c          |
+-----------------------------------+-----------------------+-----------------------+
                                    |
        +---------------------------+---------------------------+
        |                                                       |
        v                                                       v
+--------------------------------+             +--------------------------------+
|     Windows NT Kernel API      |             |         POSIX Systems          |
| - CreateProcessA (CREATE_SUSP) |             | - fork() + execl(/bin/sh)      |
| - Windows Job Objects          |             | - wait4() / getrusage()        |
| - PSAPI / GetProcessMemoryInfo |             | - clock_gettime()              |
| - QueryPerformanceCounter      |             | - POSIX Pipes                  |
| - Win32 Anonymous Pipes        |             | - SIGKILL / Signals            |
+--------------------------------+             +--------------------------------+
```

---

## 4. Project Directory Layout

```
Command Resource Reporter/
├── Makefile                        # GNU Make build system
├── build.bat                       # 1-Click Windows build script
├── run_tests.bat                   # 1-Click test suite execution script
├── README.md                       # Complete evaluator documentation
├── REPORT.md                       # Comprehensive 10-section academic project report
├── CHANGES.md                      # Consolidated change log for the final submission
├── include/
│   ├── crr.h                       # Public API types and metric structures
│   ├── crr_executor.h              # Execution engine interface & progress callbacks
│   ├── crr_formatter.h             # Human, JSON, and CSV serializers
│   ├── crr_platform.h              # OS platform abstraction layer
│   ├── crr_stats.h                 # Benchmark statistical computation engine
│   └── crr_version.h               # Version constants and metadata
├── src/
│   ├── cli/
│   │   └── main.c                  # Command line interface entry point
│   ├── core/
│   │   ├── crr_executor_win.c      # Windows Job Object & PSAPI supervisor
│   │   ├── crr_executor_posix.c    # POSIX rusage & wait4 supervisor
│   │   ├── crr_formatter.c         # Output formatting implementations
│   │   └── crr_stats.c             # Statistical variance/stddev algorithms
│   └── gui/
│       ├── gui_main.c              # Pure Win32 graphical dashboard in C
│       ├── chart.c                 # Embedded GDI live and benchmark charts
│       ├── chart.h                 # Chart control API and fixed-size live history
│       ├── resource.rc             # Windows resource file
│       └── app.manifest            # ComCtl32 v6 visual styles & DPI awareness
├── tests/
│   ├── test_runner.c               # Comprehensive automated test suite (98 asserts)
│   └── test_workloads/
│       ├── cpu_burn.c              # Controlled CPU load workload generator
│       ├── mem_burn.c              # Controlled physical memory commitment workload
│       ├── sleep_delay.c           # Controlled wall-clock delay workload
│       ├── child_spawner.c         # Multi-process spawner for tree verification
│       ├── fail_crash.c            # Fault injection & non-zero exit code workload
│       ├── output_flood.c          # 200 KB stdout flood for pipe deadlock regression
│       └── orphan_spawner.c        # Exits while a detached child keeps stdout open
├── tools/
│   ├── capture_gui.ps1             # Reproducible GUI screenshot capture script
│   └── test_gui_interactions.ps1   # Enter/resize/validation/export-gating/cancel/close assertions against the real GUI
├── docs/
│   ├── screenshots/                # GUI screenshots referenced by REPORT.md
│   ├── presentation/
│   │   ├── CRR_Presentation.pptx   # 19-slide technical deck (speaker notes included)
│   │   ├── CRR_Presentation.pdf    # PDF export of the deck
│   │   ├── CRR_Presentation_Outline.md  # Slide-by-slide outline, timings, Q&A
│   │   └── generate_deck.py        # Reproducible python-pptx generator
│   └── templates/
│       ├── CRR_Project_Template_Filled.docx  # Course template with the 9-member roster
│       ├── CRR_Project_Template_Filled.pdf   # PDF export of the filled template
│       └── generate_template.py    # Reproducible python-docx generator
├── .gitignore                      # Excludes bin/, build/, object files and test logs
└── bin/                            # Compiled binaries (generated on build)
```

---

## 5. Prerequisites

- **Operating System**: Windows 10/11 for the validated build and GUI. A POSIX executor is included, but its Linux/macOS build and runtime have not been validated; the Windows GUI is not portable.
- **C Compiler**: GCC (MinGW-w64 / MSYS2 UCRT64 / WinLibs) or Clang supporting C11.
- **Build Utilities**: `mingw32-make` (or GNU `make`) or standard Windows Command Prompt / PowerShell using `build.bat`.

---

## 6. Building the Project

### Clone the Repository
```cmd
git clone https://github.com/OmarHanii-bit/Command-Resource-Reporter.git
cd Command-Resource-Reporter
```

### Option A: Using the Windows Batch Script (Recommended)
From PowerShell or Command Prompt in the project root:
```cmd
.\build.bat
```
This compiles the static library `libcrr.a`, CLI `bin\crr.exe`, GUI `bin\crr_gui.exe`, all 7 test workloads, and the test runner `bin\test_runner.exe`.

### Option B: Using GNU Make
```cmd
mingw32-make all
```
To clean build artifacts:
```cmd
mingw32-make clean
```
The Makefile also contains a POSIX build path, but it has not been built or
tested on Linux/macOS for this submission. Do not treat that path as validated
platform support.

---

## 7. Running the CLI Application

### Basic Syntax
```cmd
bin\crr.exe [options] -- <command> [arguments...]
bin\crr.exe [options] "<command>"
```

**Execution and safety:** CRR is a process supervisor, not a sandbox. It runs
the requested command with the current account's permissions. POSIX executes
through `/bin/sh -c`; Windows launches directly when possible and may fall back
to `cmd.exe` for shell commands. Quote paths and arguments, use `--` to separate
CRR options from the target command, and do not build command strings from
untrusted input.

### CLI Command Options
| Option | Argument | Description |
| :--- | :--- | :--- |
| `-h`, `--help` | None | Displays help message and exits |
| `-V`, `--version` | None | Displays version information |
| `-t`, `--timeout` | `<ms\|s\|m>` | Set execution timeout (e.g. `500ms`, `5s`, `2m`); invalid values exit 1 |
| `-n`, `--repeat` | `<count>` | Benchmark: repeat command $N$ times ($1 \le N \le 10000$) and report statistics |
| `-f`, `--format` | `human\|json\|csv` | Select output serialization format (default: `human`) |
| `-o`, `--output` | `<file>` | Write metrics report to file instead of stdout; write failures exit 1 |
| `-d`, `--dir` | `<directory>` | Set child process working directory |
| `-q`, `--quiet` | None | Suppress child process stdout/stderr |
| `-c`, `--capture` | None | Buffer child output and display before metrics; safe with `-n` |
| `--no-children` | None | Disable Windows Job Object tree tracking |
| `--analyze` | None | Analyze repeated wall times with EMA and Z-score; requires at least 2 runs |
| `--wall-time-threshold` | `<seconds>` | Flag repeated wall-time samples at or above this limit; also enables analysis |
| `--cpu-threshold` | `<percent>` | Emit a live CPU alert and flag completed runs at or above this limit |
| `--memory-threshold` | `<MiB>` | Emit a live current-RSS alert and flag completed runs at or above this peak working-set limit |
| `--self-cpu-threshold` | `<percent>` | Change CRR self-dashboard warning threshold (default `5`) |
| `--self-memory-threshold` | `<MiB>` | Change CRR self-dashboard warning threshold (default `128`) |
| `-v`, `--verbose` | None | Print diagnostics to stderr (parsed command, limits, per-run status/timing, CRR's own supervision CPU cost); stdout reports stay parseable |

### Practical Usage Examples

1. **Measure a network command:**
   ```cmd
   bin\crr.exe -- ping 127.0.0.1 -n 3
   ```

2. **Measure memory consumption with JSON output:**
   ```cmd
   bin\crr.exe -f json -o memory_report.json -- bin\mem_burn.exe 40
   ```

3. **Benchmark a compilation command 5 times with statistics:**
   ```cmd
   bin\crr.exe -n 5 -f human -- gcc -O2 -c src\core\crr_stats.c -o build\test.o
   ```

4. **Enforce a 500 millisecond timeout on a long task:**
   ```cmd
   bin\crr.exe -t 500ms -- bin\sleep_delay.exe 2000
   ```

5. **Generate CSV export for spreadsheet analysis:**
   ```cmd
   bin\crr.exe -f csv -o results.csv -- bin\cpu_burn.exe 300
   ```

6. **Analyze repeated wall times** (the analysis table goes to stderr, leaving JSON/CSV stdout clean):
   ```cmd
   bin\crr.exe -n 10 --analyze --wall-time-threshold 0.5 -- bin\sleep_delay.exe 300
   ```
   `--analyze` requires at least two runs. Without an explicit `--wall-time-threshold`, runs at or above the benchmark mean are marked. EMA uses alpha `0.30`; Z-score marks `|z| >= 2.0`.
7. **Benchmark Lab resource limits** (resource results go to stderr; reports remain unchanged):
   ```cmd
   bin\crr.exe -n 5 -f json --cpu-threshold 80 --memory-threshold 512 -- bin\cpu_burn.exe 300
   ```
   Each completed run is marked `OVER` when CPU utilization is at least 80% of one core or peak root-process working set reaches 512 MiB. Configure either or both limits; neither is enabled by default.
8. **CRR self-performance dashboard** (printed to stderr after the run):
   ```cmd
   bin\crr.exe --self-cpu-threshold 5 --self-memory-threshold 128 -- bin\sleep_delay.exe 1000
   ```
   This reports CRR's own CPU percentage and peak resident memory, marking either metric `HIGH` only when it exceeds its limit. Defaults are 5% CPU and 128 MiB.

### Benchmark analysis algorithms

The public statistics API (`include/crr_stats.h`) can process any finite numeric series. The CLI and GUI apply the algorithms to wall-clock time for repeated runs; the GUI's **Analysis Settings...** dialog selects a custom threshold or the default batch mean. Each operation is linear in the observation count; APIs use constant auxiliary memory when callers supply output buffers.

| Algorithm | Category | Formula / decision | Usage reason | Cost and trade-off |
| :--- | :--- | :--- | :--- | :--- |
| Exponential Moving Average (EMA) | Online trend smoothing / monitoring | `E1 = x1`; `Et = alpha * xt + (1 - alpha) * E(t-1)` | Smooths run-to-run noise while emphasizing recent measurements; smaller alpha smooths more but lags changes. | `O(n)` time, `O(1)` internal space; one recurrence per sample after validation. |
| Z-Score Outlier Detection | Statistical anomaly detection | `zi = (xi - mean) / sample_stddev`; outlier if `abs(zi) >= cutoff` | Finds unusually high or low runs relative to the sample; default cutoff is `2.0`. | `O(n)` time, `O(1)` internal space; needs a baseline and is sensitive to small or non-normal samples. |
| Threshold Detection | Rule-based limit monitoring | `hit_i = (xi >= threshold)` | Checks a known performance budget directly; unlike Z-score, it does not depend on the sample distribution. | `O(n)` time, `O(1)` internal space; fastest simple comparison, but the limit must be chosen meaningfully. |

**Combined findings:** EMA displays the smoothed trend, Z-score highlights relative anomalies, and threshold detection flags violations of a chosen budget. If no threshold is supplied, CRR uses the benchmark mean as the comparison line. A flag is diagnostic evidence, not proof of a defect; investigate the command, environment, and sample size before drawing conclusions.

With sample standard deviation and a cutoff of `2.0`, batches of two to five
observations cannot produce a marked Z-score; at least six observations are
needed for that marker to be mathematically possible. Prefer ten or more
comparable runs for a more informative assessment. Constant series produce
zero scores, and Z-scores remain sensitive to the selected sample.

### Reading the combined analysis output

For each completed run, CRR prints one analysis row to **stderr**. The columns are independent views of the same measured wall time; the algorithms do not modify the measurement or the normal benchmark summary.

| Output column | What it contains | How to read it |
| :--- | :--- | :--- |
| `Run` | Run position, starting at 1 | Rows follow execution order; this is also the order used by EMA. |
| `Measured` | Actual wall time in seconds | The original measurement used by all three algorithms. |
| `EMA` | Smoothed wall-time value in seconds | Starts at the first measurement; later values combine the current measurement with the previous EMA using alpha `0.30`. It follows trends but can lag sudden changes. |
| `Z-score` | Signed distance from the run-series mean in sample standard deviations | Positive means slower-than-average; negative means faster-than-average. `Outlier` is `yes` when the absolute score is at least `2.0`. |
| `Outlier` | Z-score decision (`yes` / `no`) | `yes` identifies an unusually distant sample relative to this batch, not necessarily a performance-budget violation. |
| `Threshold` | Absolute limit decision (`yes` / `no`) | `yes` means the measured time is **greater than or equal to** the configured threshold. If none was supplied, the threshold shown in the heading is the batch mean. |

**How to combine the signals:** An EMA rise with ordinary Z-scores can indicate a gradual slowdown. A high positive Z-score with `Threshold = no` means the run was unusually slow relative to this batch but remained below the limit; a negative outlier means it was unusually fast. `Threshold = yes` with an ordinary Z-score means the run crossed the limit but was not unusual among its peers. When both flags are `yes`, the run crossed the limit and was statistically unusual—the Z-score sign tells whether it was unusually slow (positive) or unusually fast (negative). Interpret the flags with the selected limit and run context; neither alone proves a regression.

The regular report remains separate: human output still shows its usual aggregate metrics, while JSON and CSV keep their existing schemas and are not mixed with analysis text. With `-o`, the selected report file contains only that regular report; analysis is still printed to stderr. These algorithms analyze **wall time only** in the CLI: CPU, memory, page-fault, and I/O report values are unchanged and are not classified by these flags.

### Performance dashboards

| Component | Purpose and output | Default warning behavior |
| :--- | :--- | :--- |
| **Performance Dashboard (GUI, live)** | During execution the status line refreshes about every 25 ms with elapsed time, raw CPU utilization over the latest polling interval, and the target process's current working set. The embedded chart keeps the latest 120 samples and plots raw and EMA CPU and RSS series (`alpha = 0.30`), computes Z-score outliers (`|z| >= 2`, red circles) and threshold hits against the configured target limits over the same rolling window, and draws the limit as a dashed line when on scale (purple square on the latest sample when at/above the limit; `(off-scale)` in the legend when omitted). When Job Object tracking is enabled, live CPU includes the process tree; current RSS is for the root process. | **Analysis Settings...** configures the default 80% CPU and 512 MiB RSS warning limits; `HIGH` appears only above the selected limit. Live Z-score/threshold markers are transient window indicators, separate from benchmark analysis. CPU may exceed 100% for multi-core trees; short polling windows can show sampling jitter. |
| **Benchmark Lab (GUI chart)** | For at least two completed repetitions, plots per-run wall time, EMA (alpha 0.30), a custom wall-time threshold or the batch mean when blank, Z-score outliers (`|z| >= 2`, red circles), CPU utilization, and peak RSS. | Purple squares mark samples at or above the selected threshold. The five GUI analysis settings are applied when a run starts; changing them later affects the next run. |
| **Benchmark Lab (CLI, live + completed runs)** | Configured `--cpu-threshold` / `--memory-threshold` limits trigger one live stderr alert when crossed (CPU interval utilization / current root RSS), then print per-run CPU utilization and peak root-process working set with `OVER` / `within` status. CPU percentage uses a one-core basis and can exceed 100% for multi-core workloads. This runs alongside `--analyze` if both are requested. | Optional: no resource warning is calculated unless a corresponding limit is configured. A limit is reached at equality. Warnings do not change the command's exit code or report schema. |
| **CRR Self-Performance (GUI + CLI)** | The GUI shows CRR CPU/current RSS as the command runs and as threshold gauges in the chart; its CPU ratio is CRR CPU time divided by supervised target wall time. The CLI reports CRR CPU/elapsed time and peak RSS after each run. | GUI warning limits are configurable (defaults: 5% CPU and 128 MiB RSS); CLI defaults use the same values for CPU and peak RSS. CLI thresholds are configurable with `--self-cpu-threshold` / `--self-memory-threshold`. Very short runs can produce noisier CPU ratios due to timer granularity. |

CLI diagnostics go to **stderr**, keeping CLI human/JSON/CSV reports and `-o` files unchanged. GUI JSON exports add a root-level `resource_warning_limits` object and an `analysis` object (`ema`, `z_score`, and `threshold`) for multi-run results. GUI CSV exports append analysis and warning-limit columns; existing columns remain unchanged. Single-run exports contain the limits and no benchmark analysis. GUI exports describe settings captured when that run started.

### Quick demo from Windows Command Prompt

Open Command Prompt or PowerShell in the repository root and run these setup commands (skip `build.bat` if the `bin` executables are already built):

```cmd
build.bat
```

1. **Live Performance Dashboard (GUI):** Launch the GUI:
   ```cmd
   .\bin\crr_gui.exe
   ```
   Set **Working directory** to `.\bin`, enter `cpu_burn.exe 3000`, and click **Run Benchmark / Report**. The right pane shows the live chart above the original text output while the command runs: blue is raw target CPU, orange is its EMA, green is raw RSS, and orange is RSS EMA; the dashed line is the configured CPU/RSS limit when on scale, red circles mark live-window Z-score outliers (`|z| >= 2`), and a purple square marks the latest sample at or above the limit. The CRR self-performance line shows CRR CPU/current RSS; the status line marks target CPU above 80% or RSS above 512 MiB as `HIGH`. Click **Expand Chart** to use the full right pane for the graph; **Show Report** returns to the combined chart-and-output view.

2. **Benchmark Lab (completed-run comparison):** Run three CPU-burn samples:
   ```cmd
   .\bin\crr.exe -q -n 3 --analyze --wall-time-threshold 0.5 --cpu-threshold 50 --memory-threshold 1 -- .\bin\cpu_burn.exe 600
   ```
   This prints EMA, Z-score, and threshold analysis, live threshold alerts, and per-run CPU/RSS limit results. In the GUI, set repeat count to `3`, run the same CPU workload, and the chart switches to completed-run wall time with EMA, a mean line, Z-score/threshold markers, plus CPU and peak RSS panels. The 0.5-second, 50% CPU, and 1 MiB RSS limits in the CLI command are intentionally low so the demo flags are easy to see.

3. **CRR Self-Performance Dashboard:** Run a one-second sleep workload:
   ```cmd
   .\bin\crr.exe -q --self-memory-threshold 1 -- .\bin\sleep_delay.exe 1000
   ```
   At the end, look for `CRR self-performance`, which reports CRR's own CPU and peak RSS. The 1 MiB limit is intentionally low to make the CRR RSS warning visible.

**Implementation locations (current source lines):** EMA is `crr_compute_ema()` in `src/core/crr_stats.c:140`; Z-score detection is `crr_detect_zscore_outliers()` at `:156`; absolute threshold detection is `crr_detect_threshold()` at `:194`. CLI algorithm orchestration/output is `print_benchmark_analysis()` in `src/cli/main.c:50`; completed-run checks are in `print_benchmark_resource_limits()` at `:100`; live CLI alerts are emitted by `cli_live_alert_cb()` at `:140` and wired by `execute_with_cli_monitoring()` at `:162`; CRR self metrics and warnings are in `print_self_performance_dashboard()` at `:234`. Live Windows CPU sampling is in `src/core/crr_executor_win.c:535-540`; GUI alert limits are `src/gui/gui_main.c:75-76` and status rendering is at `:821-829`.

**Observed performance:** On Windows 11 x64 with GCC 15.2.0 (`-O2`) and a 12th Gen Intel Core i5-12450HX, a local microbenchmark processed the same 1,000,000-value series 20 times. Average API times per pass were **2.082 ms** for threshold detection, **3.841 ms** for EMA, and **10.463 ms** for Z-score. These timings depend on hardware/compiler; asymptotically, all three are `O(n)`. Z-score takes longer because it calculates sample mean/variance and then scores the series, while threshold detection does comparisons only. With sample standard deviation and cutoff 2.0, batches of two to five observations cannot produce a marked score; prefer at least ten comparable runs for a useful assessment.

---

## 8. Running the GUI Control Panel

Launch the native graphical control panel by running:
```cmd
bin\crr_gui.exe
```

### GUI Features & Controls
- **Command Input**: Type any arbitrary system command or executable path.
- **Quick Preset Buttons**: One-click test buttons (`CPU Burn`, `Mem Burn`, `Sleep Delay`, `Child Tree`) that insert the workload's absolute path (resolved next to `crr_gui.exe`), so they work regardless of the launch directory.
- **Working Directory Selector**: Includes text entry and a native folder picker dialog (`Browse...`).
- **Execution Settings**: Numeric fields for Timeout and Benchmark Repeat count, plus checkboxes for Job Object tree tracking and output capture.
- **Analysis Settings...**: Configure the wall-time threshold (blank uses the completed batch mean), target CPU/RSS warning limits, and CRR self CPU/RSS warning limits. Defaults remain 80% / 512 MiB for the target and 5% / 128 MiB for CRR. Values must be finite and non-negative; changes apply to the next run.
- **Input Validation**: The timeout and repeat fields accept digits only (`0` = no timeout, repeat 1–10000). Letters, signs, or out-of-range values raise an `Invalid Input` message naming the field and return focus to it.
- **Worker Thread Execution**: Commands run on an asynchronous worker thread while the UI message loop remains available for interaction and live updates.
- **Live Target Dashboard**: About every 25 ms, the status line shows elapsed time, raw CPU utilization, and current root-process RSS; `HIGH` marks values above the configured limits. The chart plots the latest 120 raw/EMA CPU and raw/EMA RSS samples, adds live-window Z-score outlier markers and a dashed limit line when on scale, and marks the latest sample with a purple square when it reaches the limit; an `(off-scale)` legend label indicates the limit is too far from the data to draw.
- **Completed-Run Chart**: With at least two completed repetitions, the chart shows wall-time samples, EMA, the configured threshold (or batch mean), Z-score outliers (red), threshold crossings (purple), CPU, and peak RSS. It uses the project EMA/Z-score/threshold functions.
- **CRR Self-Performance**: A separate status line shows CRR CPU/current RSS and marks values above the configured self limits. The chart contains matching CPU/RSS gauges; these are observer metrics, not target measurements.
- **Real-Time Metrics Grid**: A 12-row dual-column ListView for a single run, switching to mean/min/max/std-dev rows for a benchmark.
- **Combined Chart and Report**: The right-hand pane shows the graph above the text output. **Expand Chart** temporarily gives the graph the full pane; **Show Report** returns to the combined view.
- **Log / Output Console**: Monospaced console view displaying child stdout, stderr, and the generated report with proper line breaks.
- **Export Toolbar**: Native dialogs to export results to **JSON**, **CSV**, or copy the report directly to the Windows Clipboard.
- **Structured analysis**: JSON adds `analysis.ema`, `analysis.z_score`, `analysis.threshold`, and `resource_warning_limits`; CSV appends `wall_time_ema_sec`, `wall_time_z_score`, `wall_time_outlier`, `wall_time_threshold_sec`, `wall_time_threshold_hit`, and the four warning-limit columns. Existing report keys and CSV columns are retained.
- **Reproducible screenshots**: `tools\capture_gui.ps1` captures idle, report, live-chart, benchmark-chart, and launch-failure views in `docs/screenshots/`.

Closing the window while a command is running cancels it, waits for the worker thread to exit, and only then releases state.

---

## 9. Testing and Validation

CRR includes an automated test runner (`bin\test_runner.exe`) containing **98 test assertions** across 17 test suites. The runner links the same `libcrr.a` used by the CLI and drives real child processes, so timings, exit codes, Job Object counts, pipe behavior, live and completed-run resource warnings, and CRR self-performance reporting are genuine measurements rather than mocks. The process exits 0 when every assertion passes and 1 otherwise.

To run the complete test suite:
```cmd
.\run_tests.bat
```
or
```cmd
mingw32-make test
```

Expected last lines:
```
====================================================================
 TEST SUMMARY: Total: 98 | Passed: 98 | Failed: 0
====================================================================
```

### Verified Test Cases
1. **Options Initialization** (5): confirms zero-configuration defaults (no timeout, 1 repeat, tracking on, capture off).
2. **Byte & Time Formatting** (7): validates scale transitions (B, KiB, MiB, GiB) and duration formatting (ms, s, m).
3. **Statistical Math** (6): validates mean, min, max, and Bessel-corrected sample standard deviation against ground truth.
4. **EMA, Z-Score & Threshold Analysis** (21): verifies smoothing values and step response, small-sample limitations, anomaly flags, threshold equality, and invalid/degenerate inputs.
5. **JSON & CSV Serialization** (6): verifies valid schema generation, headers, and aggregate/per-run rows.
6. **Serializer Escaping** (8): verifies JSON escaping of Windows backslashes/quotes and RFC 4180 quote doubling in CSV.
7. **Error Handling & Validation** (15): NULL/empty commands, undersized buffers, unwritable output paths, malformed/non-finite CLI limits, live and completed-run resource warnings, and a present CLI binary.
8. **Exit Code Propagation** (2): verifies accurate reporting of both exit 0 and non-zero exit codes (e.g. exit 42).
9. **Wall-Clock Accuracy** (3): verifies timer duration under thread sleep workloads with near-zero CPU.
10. **CPU Time & Utilization** (2): verifies CPU burn load matches user CPU time and utilization calculations.
11. **Max RSS Measurement** (2): verifies that a 25 MiB commit produces $\ge 20\text{ MiB}$ peak working set and page faults.
12. **Timeout Enforcement** (3): verifies automatic termination of runaway processes upon reaching the timeout limit.
13. **Output Capture** (2): verifies complete stdout interception without loss.
14. **Pipe Drain Without Output Sink** (3): verifies that capture enabled with no output sink (the benchmark path) does not deadlock on a 200 KB stdout flood.
15. **Detached Descendant Holding stdout** (2): verifies that a command which exits while a background child still holds the pipe returns promptly instead of waiting for that orphan.
16. **Missing Command Classification** (6): verifies that an unresolvable name is a launch failure rather than a successful `cmd.exe` run that exits 1, while a real command exiting 42 and a shell built-in still succeed.
17. **Child Process Tree Tracking** (5): verifies multi-process Job Object accounting across parent and child tasks, including job-wide page-fault and I/O write totals.

### GUI Evidence
`tools\capture_gui.ps1` drives the real GUI (preset → Run → wait for completion) and saves PNGs via `PrintWindow`:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\capture_gui.ps1
```
The resulting images are referenced by [REPORT.md](./REPORT.md) §6.1.

Interactive behavior is asserted separately by `tools\test_gui_interactions.ps1` (57 checks), which verifies empty and single-sample charts, live CPU/RSS telemetry and warnings, chart/report visibility and expansion, responsiveness while the live ring buffer wraps, Enter in the command field, resize/reflow, invalid execution and analysis settings, a 2-run benchmark, Save As cancellation and overwrite confirmation, JSON/CSV analysis contents, Copy Report with clipboard restoration, export gating, cancelled-benchmark accounting, Cancel, and close-mid-run behavior. Clipboard checks are skipped if the original clipboard formats cannot be safely preserved:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File tools\test_gui_interactions.ps1
```
Expected output ends with `GUI interaction failures: 0` and exit code 0.

---

## 10. Sample Output

### Human-Readable CLI Report
```
================================================================================
 COMMAND RESOURCE USAGE REPORT (1.0.0)
================================================================================
 Command Line         : bin/cpu_burn.exe 250
 Working Directory    : <current>
 Status               : SUCCESS (Exit Code: 0)
 Child Processes      : 1 tracked [Job Object tree active]
--------------------------------------------------------------------------------
 TIME METRICS
   Wall-Clock Elapsed :     0.360670 s  (360.67 ms)
   User CPU Time      :     0.234375 s  (234.38 ms)
   Kernel/System CPU  :     0.000000 s  (0.00 ms)
   Total CPU Time     :     0.234375 s  (234.38 ms)
   CPU Utilization    :        64.98 %
--------------------------------------------------------------------------------
 MEMORY METRICS
   Max Resident Set   :      4354048 B  (4.15 MiB)
   Peak Commit Charge :       671744 B  (656.00 KiB)
   Page Faults        :         1106
--------------------------------------------------------------------------------
 I/O METRICS
   File / Device Read :         1826 B  (1.78 KiB, 1 ops)
   File / Device Write:           56 B  (56 B, 1 ops)
================================================================================
```
Measured with `bin\crr.exe -- bin\cpu_burn.exe 250` on Windows 11 (`10.0.26300.9818`) with GCC 15.2.0. Values vary by run; the JSON/CSV appendices in [REPORT.md](./REPORT.md) §10 contain further real samples.

---

## 11. Known Limitations

- **POSIX fallback is unvalidated and reduced**: it was not built or run on Linux/macOS for this submission. By code inspection, timeouts terminate only the direct `/bin/sh` child (no process group), I/O byte counters are not populated (`getrusage` block counts land in the operation fields), commit charge is 0, progress callbacks always report RSS 0, and a shell exit 127 is not reclassified as a launch failure.
- **GUI**: Windows-only, and the layout scales proportionally rather than reflowing: controls keep their design-time positions, stretched with the window, so a very wide window makes the two panes taller/wider but not better balanced. Minimum size is 860×620. Fonts are not re-scaled for high-DPI displays. Pressing Enter in the command field does trigger Run — the field is subclassed and routes the key through the same enabled/disabled Run path as the button.
- **ANSI code page**: paths/commands using characters outside the active code page may be misrendered (the `A` Win32 APIs are used throughout).
- **Detached descendants are not waited for**: after the root command exits, CRR drains the pipe for 250 ms and returns. A background process that inherited stdout is not terminated and anything it writes afterwards is not part of the report.
- **Observer overhead is quantified, not zero**: `-v` reports CRR's own CPU cost while supervising. It is a fixed per-run charge of about one scheduler tick, which is 0.04% of a 12-core host for a 3 s target but dominates sub-second runs (see REPORT.md §7.6). Windows quantizes process CPU counters to 15.625 ms, so sub-tick costs are reported as `< 15.6 ms`.
- **Privilege separation**: processes spawned with elevated UAC privileges from an un-elevated prompt cannot be assigned to user-level Job Objects due to Windows kernel security restrictions.
- **Short-lived micro-tasks**: Windows process CPU-time counters advance in scheduler-tick units (15.625 ms on the reference machine), so short-run CPU ratios are quantized and noisy. QPC provides a high-resolution elapsed-time counter, but counter resolution does not guarantee equivalent end-to-end accuracy.

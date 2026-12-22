# Command Resource Reporter (CRR) — Presentation Outline

**CSC4041 · Systems Programming · Intermediate Systems Project · Project 98 · Fall 2026**

- **Repository:** https://github.com/OmarHanii-bit/Command-Resource-Reporter
- **Deck:** `docs/presentation/CRR_Presentation.pptx` (19 slides, 16:9, speaker notes on every slide)
- **PDF:** `docs/presentation/CRR_Presentation.pdf`
- **Generator:** `python docs/presentation/generate_deck.py` (requires `python-pptx`; export the PDF with PowerPoint)
- **Target length:** 14–15 minutes + Q&A
- **Evidence base:** `REPORT.md`, `README.md`, `bin\test_runner.exe` (98/98), `tools\test_gui_interactions.ps1` (57 checks), `docs/screenshots/`

---

## Timing at a glance

| Section | Slides | Time |
| :--- | :---: | :---: |
| Opening & executive summary | 1–2 | 1:30 |
| Problem & scope | 3–4 | 1:30 |
| Team & ownership | 5 | 0:40 |
| Architecture, execution engine, metrics | 6–8 | 2:30 |
| Algorithms (statistics, EMA, Z-score, threshold) | 9–11 | 2:30 |
| GUI layout & async safety | 12–13 | 1:40 |
| Systems hazards | 14 | 1:00 |
| Verification | 15 | 0:50 |
| Build/run & deliverables | 16–17 | 0:50 |
| Status, conclusion & demo offer | 18–19 | 1:10 |
| **Total** | **19** | **~14:10** |

---

## Slide-by-slide outline

### 1. Title — Command Resource Reporter (0:30)
- **Visual:** title, one-line definition, the nine team members, and a terminal card with real CLI output from `bin\cpu_burn.exe 300`.
- **Say:** CRR runs a command and reports wall-clock time, user/kernel CPU, CPU %, peak RSS, commit, page faults, I/O, and process-tree totals. Pure C11; ships a CLI and a native Win32 GUI.
- **Don't overclaim:** the terminal numbers are one real run, not a promise of repeatability.

### 2. Executive summary — One command. A complete resource profile. (1:00)
- **Visual:** three cards — MEASURE / SUPERVISE / EXPLAIN — plus KPI strip (9 members, 2 interfaces, 98/98 core assertions, 57 GUI checks, 0 runtime dependencies).
- **Say:** The systems idea is that the measurement boundary is the **process tree**, not just the launched root. A Job Object is attached before the target can spawn children, so descendants are accounted for.
- **Transition:** Why does this matter on Windows?

### 3. Problem — Windows developers lack a native, lightweight `time -v`. (0:50)
- **Visual:** shell-vs-CRR comparison table; three hazards (process-tree race, pipe deadlock, false launch success) with fixes and evidence.
- **Say:** A shell gives an exit code; a naive wrapper gives one process's numbers and can hang or lie. CRR closes the tree race by ordering, drains pipes while polling, and classifies launch errors instead of masking them with `cmd.exe`.

### 4. Requirements & scope — What is in scope, and what is deliberately not. (0:40)
- **Visual:** four requirement groups (Execute, Measure, Analyze, Present); four quality bars with honest caveats; out-of-scope banner.
- **Say:** Correct process semantics come first; analysis and GUI sit on top. Out of scope: hardware PMU counters, eBPF/kernel tracing, sandboxing, billing-grade accuracy.
- **Caveats to state:** POSIX fallback is present but **not validated**; the `<0.1%` observer-overhead goal is **not** universal for short runs.

### 5. Team & ownership — Nine members, three squads, one integrated system. (0:40)
- **Visual:** roster table — names, IDs, groups (F1/C1/C4), roles, primary modules; squad line.
- **Say:** Names and IDs match the course template; roles match the source-file ownership headers. The filled template is at `docs/templates/CRR_Project_Template_Filled.docx` with grading columns left blank.
- **Squads:** Kernel & Architecture · Telemetry & Math · UI, QA & Docs.

### 6. Architecture — Three layers, one shared metrics contract. (0:45)
- **Visual:** UI layer (`crr.exe`, `crr_gui.exe`) → `libcrr.a` core (executor, formatter, statistics) → OS layer (Windows NT full path, POSIX fallback).
- **Say:** The CLI and GUI both link the same static library; there is no separate mock path. `crr_options_t → crr_metrics_t → crr_stats_summary_t → human/JSON/CSV or GUI`.

### 7. Execution engine — Attach accounting before the target can run. (1:00)
- **Visual:** six-step flow (Validate → Create job → Spawn suspended → Assign → Resume & poll → Report); simplified code snippet; timeout/cancel card.
- **Say:** The race-free sequence is `CreateJobObjectA` → `CreateProcessA(..., CREATE_SUSPENDED)` → `AssignProcessToJobObject` → `ResumeThread`. Every descendant inherits the job. The polling loop drains pipes with `PeekNamedPipe`, enforces timeout/cancel, and terminates the whole job tree on expiry.
- **Detail:** CLI timeout exit code is 124; cancelled GUI runs are excluded from benchmark statistics.

### 8. Measurement model — Nine signals, each tied to a native OS source. (0:45)
- **Visual:** metric-to-API table with units and rationale; RSS-vs-commit callout.
- **Say:** Every row maps to a specific API (`QueryPerformanceCounter`, `GetProcessTimes`, `GetProcessMemoryInfo`, Job Object accounting, `GetProcessIoCounters`). RSS is physical resident memory; commit is virtual/pagefile-backed — CRR reports both and labels them separately.

### 9. Algorithm 1 · Descriptive statistics — Summarize N runs without numerical blow-up. (0:50)
- **Visual:** formulas for mean and Bessel-corrected sample standard deviation; "Why two passes?"; live `-n 5` example (mean 0.3516 s, min 0.3409 s, max 0.3664 s, stddev 0.0115 s).
- **Say:** Two-pass avoids cancellation in the one-pass `Σx² − (Σx)²/N` formula; Bessel's `N−1` gives an unbiased sample variance. `O(N)` time, `O(1)` auxiliary space — no nine temporary arrays.
- **Test anchor:** `[1, 2, 3] → μ = 2.0, s = 1.0`.

### 10. Algorithms 2–4 · Time-series analysis — Three lenses on a repeated wall-time series. (1:00)
- **EMA:** `E₁ = x₁`, `Eₜ = αxₜ + (1−α)Eₜ₋₁`, `α = 0.30`; smooths noise, shows direction.
- **Z-score:** `zᵢ = (xᵢ − μ)/s`, flag `|zᵢ| ≥ 2.0`; Welford accumulation; constant series → `z = 0`.
- **Threshold:** flag `xᵢ ≥ T`, equality counts; `T` = user limit or batch mean; distribution-independent.
- **Say:** Each answers a different question; a flag is a prompt for investigation, not proof of a regression. All three are `O(N)` time, `O(1)` space.

### 11. Algorithms in the product — Same math, different surfaces. (0:40)
- **Visual:** usage matrix; sample `--analyze` stderr table (5 runs, EMA, Z-score, outlier, threshold); "Why stderr?" card.
- **Say:** Do not claim every algorithm runs everywhere: the live dashboard applies EMA, Z-score, and threshold to its rolling 120-sample CPU/RSS window (raw + EMA lines, dashed limit line, red outlier circles, purple latest-hit square); Benchmark Lab uses all four on completed runs; CLI `-n` uses descriptive stats; `--analyze` uses all four and writes diagnostics to **stderr** so JSON/CSV stay parseable. CPU/RSS warning limits and CRR self-performance use threshold checks.
- **Shared code:** GUI calls the same `crr_compute_ema()`, `crr_detect_zscore_outliers()`, `crr_detect_threshold()` routines as the CLI.

### 12. GUI · Control panel — A live dashboard over the same C core. (1:00)
- **Visual:** screenshot `docs/screenshots/03_gui_benchmark.png` with six margin callouts and legend.
- **Point at:** (1) command/working directory/presets, (2) timeout/repeat/tree/capture, (3) Run/Cancel/Clear/Expand/Analysis Settings, (4) 12-row metrics ListView, (5) live raw + EMA CPU/RSS chart (120-sample ring buffer, limit line, Z/hit markers), (6) child output + full report + JSON/CSV/Copy Report.
- **Say:** Every control drives the real executor; the screenshot is reproducible via `tools\capture_gui.ps1`.

### 13. GUI · Responsiveness & safety — The UI thread never waits on the child. (0:40)
- **Visual:** UI thread vs worker thread; `WM_CRR_PROGRESS`, `WM_CRR_FINISHED`, cancel flag, `WM_DESTROY` (cancel, wait ≤ 5 s, close handle); validation/failure-handling cards; 57 scripted GUI checks.
- **Say:** The worker owns the supervisor loop and posts progress/finished messages; the UI thread only renders and validates. Exports are gated during a run; missing executables become FAILED/ERROR, not SUCCESS exit 1; unwritable paths and clipboard failures are reported.

### 14. Systems engineering — Four failure modes we designed out. (1:00)
- **Process-tree race:** create suspended → assign job → resume; `child_spawner` tracks ≥ 2 processes (6 assertions).
- **Pipe deadlock:** drain with `PeekNamedPipe` even with no sink; 200 KB flood completes `< 3 s` (3 assertions).
- **Orphan pipe hang:** post-exit drain stops after 250 ms; 8 s orphan returns in ~0.3 s (2 assertions).
- **False launch success:** classify `CreateProcessA` errors; use the shell only for shell lines; missing command → FAILED, exit 1 (6 assertions).
- **Say:** 18 defects were found and resolved during test-first hardening, including JSON escaping, CSV quoting, pipe-drain deadlock, launch classification, GUI teardown, and job-wide I/O aggregation.

### 15. Verification — Real child processes. No mocked metrics. (0:50)
- **Visual:** KPI band (98/98 core assertions, 57 GUI checks, 18 defects fixed); assertions-by-suite table; bar chart of 98 assertions across 17 suites.
- **Say:** The runner links the same `libcrr.a` as the CLI and asserts on actual OS measurements. The largest suites are analysis (21), error handling (15), escaping (8), formatters (7), statistics (6), JSON/CSV (6), missing command (6), and Job Object tree (5).
- **Environment:** Windows 11 x64 build 26300, GCC 15.2.0 (MinGW-w64), `build.bat`, `bin\test_runner.exe`, exit code 0.

### 16. Build & run — From clean checkout to measured command in two steps. (0:30)
- **Visual:** prerequisites; `build.bat` + `run_tests.bat`; usage cheat sheet; clean rebuild card; build pipeline.
- **Say:** No package manager, runtime, or generated project files — GCC C11 and `windres` are enough. Expected test summary: `Total: 98 | Passed: 98 | Failed: 0`. Build produces `bin\crr.exe`, `bin\crr_gui.exe`, seven workloads, and `bin\test_runner.exe`.

### 17. Deliverables — Report, code, GUI, and template tell the same story. (0:20)
- **Visual:** requirement → implementation → evidence table; 10-section report map; filled-template card.
- **Say:** Traceability is explicit: every claim maps to a module and a test or screenshot. The filled template uses the same roster and leaves marks blank.

### 18. Honest status — What works, what is bounded, what comes next. (0:40)
- **Limitations:** POSIX fallback unvalidated (reduced metric set); Windows-only GUI with ANSI APIs and non-scaling fonts; overhead goal `<0.1%` not met for short runs (0.98% for 100 ms, 0.04% for 3 s); detached descendant output after the 250 ms drain window is not captured; runs with caller's permissions (not a sandbox); some GUI interactions remain manual.
- **Future work:** Linux eBPF + cgroups, PMU hardware counters, UTF-8/W APIs + per-monitor DPI + validated POSIX executor, more GUI automation + signed installer + versioned schemas.

### 19. Conclusion — A small tool that makes process cost visible. (0:30)
- **Visual:** CORRECT / USEFUL / EVALUABLE cards; three-step demo; closing panel.
- **Say:** If a measurement can hang, miss children, or mistake a launch error for a result, it is not a measurement yet. CRR gets the systems behavior right, adds useful analysis, and is evaluable through code, tests, report, GUI, and template.
- **Optional live demo (only if time allows):**
  1. `bin\crr.exe -q -- bin\mem_burn.exe 25`
  2. `bin\crr.exe -q -n 5 --analyze -- bin\cpu_burn.exe 300`
  3. `bin\crr_gui.exe` → CPU Burn preset → Export JSON

---

## Likely Q&A — concise answers

| Question | Answer |
| :--- | :--- |
| Why not use WMI/ETW/Perfmon? | Adds COM/runtime dependencies and observer overhead; Job Objects + PSAPI + `GetProcessTimes` give tree-wide accounting with a small, auditable C surface. |
| Why `CREATE_SUSPENDED`? | A running child can spawn descendants before `AssignProcessToJobObject`; suspending closes that window so every descendant inherits the job. |
| Why not a blocking `ReadFile` on the pipes? | A 4 KB pipe buffer fills and the child blocks on write while the parent waits. `PeekNamedPipe` drains in the polling loop even when no sink is attached. |
| Why two-pass stddev? | Avoids catastrophic cancellation in `Σx² − (Σx)²/N`; pass 1 computes μ, pass 2 sums squared deviations. `N−1` is Bessel's correction. |
| Why is analysis written to stderr? | Diagnostics stay separate from machine-readable JSON/CSV on stdout or `-o`; the exit status still reflects the child, not a warning. |
| Does the GUI reimplement the algorithms? | No — it calls the same `crr_stats.c` routines as the CLI. The live chart uses EMA, Z-score, and threshold on its rolling 120-sample CPU/RSS window; Benchmark Lab uses all four. |
| Is `cpu_utilization` > 100% a bug? | No. It is aggregate tree CPU divided by wall time; multiple concurrent descendants can exceed 100%. |
| Is commit the same as RSS? | No. RSS is resident physical memory (`PeakWorkingSetSize`); commit is virtual/pagefile-backed (`PeakJobMemoryUsed`). CRR reports both. |
| What about POSIX? | A fallback executor exists but is not built or validated for this submission and reports a reduced metric set. Windows is the full path. |
| How is overhead measured? | `-v` reports CRR's own CPU; measured host share is ~0.04% for a 3 s run and ~0.98% for 100 ms — fixed per-run cost dominates short runs. |
| Where are the nine members recorded? | Report §1.2, README team table, deck slide 5, and `docs/templates/CRR_Project_Template_Filled.docx` (grading columns blank). |

---

## Regeneration

```bat
python docs\presentation\generate_deck.py
python docs\templates\generate_template.py
```

Then export `CRR_Presentation.pptx` and `CRR_Project_Template_Filled.docx` to PDF with PowerPoint/Word (`ExportAsFixedFormat`, or `SaveAs(..., 32)` for PowerPoint).

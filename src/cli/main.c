/**
 * @file main.c
 * @brief Command Line Interface (CLI) entry point and command-line parser.
 * @responsibility Omar Hani Mohamed (692400470) - Team Lead & Systems Architect.
 *
 * This module implements the console interface for the Command Resource Reporter:
 * 1. Command-Line Argument Parsing:
 *    - Validates syntax and flags (-t, -n, -f, -o, -d, -q, -c, --no-children, -v).
 *    - Recognizes the standard POSIX double-dash ("--") delimiter, treating all
 *      subsequent tokens as part of the target command line without misinterpreting
 *      flags intended for the child command.
 *    - Dynamically reconstructs quoted arguments to preserve spaces and special characters.
 *
 * 2. Execution Modes:
 *    - Single-run mode: Executes the target once and displays immediate resource metrics.
 *    - Benchmark mode (-n <count>): Repeats execution N times, aggregates metrics,
 *      calculates sample mean, min, max, and standard deviation, and emits formatted summaries.
 *
 * 3. Serialization Routing:
 *    - Emits Human-readable tables, JSON, or CSV to stdout or user-specified file (-o).
 *
 * Execution guide: see EXECUTION_GUIDE.md, "Run the CLI", for command syntax,
 * options, output channels, and benchmark-analysis interpretation.
 */

#include "crr.h"
#include "crr_executor.h"
#include "crr_formatter.h"
#include "crr_stats.h"
#include "crr_version.h"

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdbool.h>
#include <ctype.h>

#ifdef _WIN32
#include <windows.h>
#include <psapi.h>
#else
#include <time.h>
#include <sys/resource.h>
#endif

#define ANALYSIS_EMA_ALPHA 0.30
#define ANALYSIS_ZSCORE_CUTOFF 2.0
#define BYTES_PER_MIB (1024.0 * 1024.0)
#define DEFAULT_SELF_CPU_LIMIT_PCT 5.0
#define DEFAULT_SELF_RSS_LIMIT_MIB 128.0

static int print_benchmark_analysis(const crr_metrics_t *runs,
                                   size_t count,
                                   double wall_time_threshold,
                                   bool threshold_is_custom) {
    /* One allocation holds raw wall times plus all algorithm output arrays. */
    size_t workspace_size = count * (3 * sizeof(double) + 2 * sizeof(bool));
    double *workspace = (double*)malloc(workspace_size);
    if (!workspace) return -1;

    double *wall_times = workspace;
    double *ema = wall_times + count;
    double *z_scores = ema + count;
    bool *outliers = (bool*)(z_scores + count);
    bool *threshold_hits = outliers + count;
    for (size_t i = 0; i < count; ++i) {
        wall_times[i] = runs[i].wall_time_sec;
    }

    /* Apply all three algorithms independently to the measured wall-time series. */
    int result = crr_compute_ema(wall_times, count, ANALYSIS_EMA_ALPHA, ema);
    if (result == 0) {
        result = crr_detect_zscore_outliers(wall_times, count,
                                             ANALYSIS_ZSCORE_CUTOFF, z_scores, outliers);
    }
    if (result == 0) {
        result = crr_detect_threshold(wall_times, count,
                                      wall_time_threshold, threshold_hits);
    }
    if (result != 0) {
        free(workspace);
        return -1;
    }

    fprintf(stderr,
            "\nBenchmark analysis: wall time (seconds), %zu runs\n"
            "EMA alpha: %.2f | Z-score outlier cutoff: |z| >= %.1f\n"
            "Threshold: wall time >= %.6f s (%s)\n"
            "Run  Measured     EMA          Z-score      Outlier  Threshold\n",
            count, ANALYSIS_EMA_ALPHA, ANALYSIS_ZSCORE_CUTOFF,
            wall_time_threshold, threshold_is_custom ? "user-specified" : "benchmark mean");
    for (size_t i = 0; i < count; ++i) {
        fprintf(stderr, "%-4zu %-12.6f %-12.6f %-12.4f %-8s %s\n",
                i + 1, wall_times[i], ema[i], z_scores[i],
                outliers[i] ? "yes" : "no",
                threshold_hits[i] ? "yes" : "no");
    }
    free(workspace);
    return 0;
}

static void print_benchmark_resource_limits(const crr_metrics_t *runs,
                                           size_t count,
                                           bool check_cpu,
                                           double cpu_threshold_pct,
                                           bool check_memory,
                                           double memory_threshold_mib) {
    if (!check_cpu && !check_memory) return;

    /* Compare completed-run metrics only; limit warnings never rewrite exit status. */
    fprintf(stderr, "\nBenchmark Lab resource checks (%zu completed run%s)\n",
            count, count == 1 ? "" : "s");
    for (size_t i = 0; i < count; ++i) {
        double rss_mib = (double)runs[i].max_rss_bytes / BYTES_PER_MIB;
        fprintf(stderr, "Run %zu:", i + 1);
        if (check_cpu) {
            fprintf(stderr, " CPU %.2f%% [%s limit %.2f%%]",
                    runs[i].cpu_utilization_pct,
                    runs[i].cpu_utilization_pct >= cpu_threshold_pct ? "OVER" : "within",
                    cpu_threshold_pct);
        }
        if (check_memory) {
            fprintf(stderr, "%speak RSS %.2f MiB [%s limit %.2f MiB]",
                    check_cpu ? " | " : " ",
                    rss_mib,
                    rss_mib >= memory_threshold_mib ? "OVER" : "within",
                    memory_threshold_mib);
        }
        fputc('\n', stderr);
    }
}

typedef struct {
    bool check_cpu;
    double cpu_threshold_pct;
    bool check_memory;
    double memory_threshold_mib;
    bool cpu_reported;
    bool memory_reported;
} cli_live_monitor_t;

static void cli_live_alert_cb(void *user_data,
                              double elapsed_sec,
                              double cpu_utilization_pct,
                              uint64_t current_rss_bytes) {
    cli_live_monitor_t *monitor = (cli_live_monitor_t*)user_data;
    if (!monitor) return;

    if (monitor->check_cpu && !monitor->cpu_reported &&
        cpu_utilization_pct >= monitor->cpu_threshold_pct) {
        fprintf(stderr, "[CRR Live] Target CPU %.2f%% reached limit %.2f%% at %.2fs\n",
                cpu_utilization_pct, monitor->cpu_threshold_pct, elapsed_sec);
        monitor->cpu_reported = true;
    }
    double current_rss_mib = (double)current_rss_bytes / BYTES_PER_MIB;
    if (monitor->check_memory && !monitor->memory_reported &&
        current_rss_mib >= monitor->memory_threshold_mib) {
        fprintf(stderr, "[CRR Live] Target RSS %.2f MiB reached limit %.2f MiB at %.2fs\n",
                current_rss_mib, monitor->memory_threshold_mib, elapsed_sec);
        monitor->memory_reported = true;
    }
}

static int execute_with_cli_monitoring(const crr_options_t *opts,
                                      crr_metrics_t *metrics,
                                      crr_output_t *output,
                                      bool check_cpu,
                                      double cpu_threshold_pct,
                                      bool check_memory,
                                      double memory_threshold_mib) {
    if (!check_cpu && !check_memory) return crr_execute(opts, metrics, output);

    cli_live_monitor_t monitor = {
        check_cpu, cpu_threshold_pct, check_memory, memory_threshold_mib, false, false
    };
    return crr_execute_with_callbacks(opts, metrics, output,
                                      cli_live_alert_cb, NULL, &monitor);
}

/**
 * @brief Returns the CPU time consumed by the CRR process itself, in 100 ns units.
 *
 * Used to quantify observer overhead: the supervisor's own cost of polling,
 * accounting, and reporting while the child runs.
 */
static uint64_t process_cpu_ticks_100ns(void) {
#ifdef _WIN32
    FILETIME ft_create, ft_exit, ft_kernel, ft_user;
    ULARGE_INTEGER k, u;
    if (!GetProcessTimes(GetCurrentProcess(), &ft_create, &ft_exit, &ft_kernel, &ft_user)) {
        return 0;
    }
    k.LowPart = ft_kernel.dwLowDateTime;
    k.HighPart = ft_kernel.dwHighDateTime;
    u.LowPart = ft_user.dwLowDateTime;
    u.HighPart = ft_user.dwHighDateTime;
    return k.QuadPart + u.QuadPart;
#else
    return (uint64_t)((double)clock() * (10000000.0 / (double)CLOCKS_PER_SEC));
#endif
}

static double monotonic_seconds(void) {
#ifdef _WIN32
    LARGE_INTEGER frequency, now;
    if (!QueryPerformanceFrequency(&frequency) || !QueryPerformanceCounter(&now) ||
        frequency.QuadPart <= 0) {
        return 0.0;
    }
    return (double)now.QuadPart / (double)frequency.QuadPart;
#else
    struct timespec now;
    if (clock_gettime(CLOCK_MONOTONIC, &now) != 0) return 0.0;
    return (double)now.tv_sec + (double)now.tv_nsec / 1000000000.0;
#endif
}

static bool process_peak_rss_bytes(uint64_t *bytes) {
    if (!bytes) return false;
#ifdef _WIN32
    PROCESS_MEMORY_COUNTERS counters;
    if (!GetProcessMemoryInfo(GetCurrentProcess(), &counters, sizeof(counters))) return false;
    *bytes = (uint64_t)counters.PeakWorkingSetSize;
#else
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) != 0) return false;
#if defined(__APPLE__)
    *bytes = (uint64_t)usage.ru_maxrss;
#else
    *bytes = (uint64_t)usage.ru_maxrss * 1024ULL;
#endif
#endif
    return true;
}

static void print_self_performance_dashboard(uint64_t cpu_start_100ns,
                                             double wall_start_sec,
                                             double cpu_threshold_pct,
                                             double rss_threshold_mib) {
    /* Compare CRR's own process-wide CPU and peak RSS against independent limits. */
    uint64_t cpu_end_100ns = process_cpu_ticks_100ns();
    double elapsed = monotonic_seconds() - wall_start_sec;
    /* Self CPU percentage is CRR CPU time divided by total elapsed CRR wall time. */
    double cpu_pct = (elapsed > 0.0 && cpu_end_100ns >= cpu_start_100ns)
        ? ((double)(cpu_end_100ns - cpu_start_100ns) / 10000000.0 / elapsed) * 100.0
        : 0.0;
    uint64_t peak_rss_bytes = 0;
    bool rss_available = process_peak_rss_bytes(&peak_rss_bytes);
    bool high_cpu = cpu_pct > cpu_threshold_pct;
    bool high_rss = rss_available && (double)peak_rss_bytes / BYTES_PER_MIB > rss_threshold_mib;

    fprintf(stderr, "CRR self-performance: CPU %.2f%% (limit %.2f%%), ",
            cpu_pct, cpu_threshold_pct);
    if (rss_available) {
        fprintf(stderr, "peak RSS %.2f MiB (limit %.2f MiB)",
                (double)peak_rss_bytes / BYTES_PER_MIB, rss_threshold_mib);
    } else {
        fprintf(stderr, "peak RSS unavailable");
    }
    fprintf(stderr, " [%s%s]\n",
            high_cpu ? "HIGH CPU" : "CPU OK",
            high_rss ? ", HIGH RSS" : (rss_available ? ", RSS OK" : ""));
}

static bool parse_finite_double(const char *text, double *value) {
    if (!text || !value) return false;
    char *end = NULL;
    double parsed = strtod(text, &end);
    if (end == text || *end != '\0' || !isfinite(parsed)) return false;
    *value = parsed;
    return true;
}

/**
 * @brief Prints program name, version, and copyright banner.
 */
static void print_banner(void) {
    printf("%s v%s\n", CRR_PROGRAM_NAME, CRR_VERSION_STRING);
    printf("%s\n\n", CRR_COPYRIGHT);
}

/**
 * @brief Displays comprehensive help and usage guide.
 */
static void print_help(const char *prog_name) {
    print_banner();
    printf("USAGE:\n");
    printf("  %s [options] -- <command> [args...]\n", prog_name);
    printf("  %s [options] \"<command>\"\n\n", prog_name);
    printf("DESCRIPTION:\n");
    printf("  Executes a command and reports high-precision resource usage including\n");
    printf("  wall-clock time, user/kernel CPU time, CPU utilization %%, peak resident\n");
    printf("  set size (Peak Working Set), page faults, and I/O counters.\n\n");
    printf("OPTIONS:\n");
    printf("  -h, --help               Display this help message and exit\n");
    printf("  -V, --version            Display version information and exit\n");
    printf("  -t, --timeout <ms|s|m>   Set execution timeout (e.g. 500ms, 5s, 2m; default: none)\n");
    printf("  -n, --repeat <count>     Run command N times and report statistical aggregates\n");
    printf("  -f, --format <fmt>       Output format: human (default), json, or csv\n");
    printf("  -o, --output <file>      Write resource report to file instead of stdout\n");
    printf("  -d, --dir <directory>    Set initial working directory for child process\n");
    printf("  -q, --quiet              Suppress child process stdout and stderr\n");
    printf("  -c, --capture            Capture child output into internal buffer\n");
    printf("      --no-children        Disable Windows Job Object child process tree aggregation\n");
    printf("      --analyze            Analyze repeated wall times with EMA and Z-score\n");
    printf("      --wall-time-threshold <seconds>  Also flag runs at or above this limit\n");
    printf("      --cpu-threshold <percent>        Live and completed-run CPU limit\n");
    printf("      --memory-threshold <MiB>         Live and completed-run peak RSS limit\n");
    printf("      --self-cpu-threshold <percent>   CRR CPU warning limit (default: 5%%)\n");
    printf("      --self-memory-threshold <MiB>    CRR peak RSS warning limit (default: 128 MiB)\n");
    printf("  -v, --verbose            Print diagnostics to stderr (keeps stdout reports parseable)\n\n");
    printf("EXAMPLES:\n");
    printf("  %s -- ping 127.0.0.1 -n 3\n", prog_name);
    printf("  %s -t 10s -f json -o report.json -- gcc -O3 -c module.c\n", prog_name);
    printf("  %s -n 5 -f human -- my_benchmark.exe --threads 4\n", prog_name);
    printf("  %s \"cmd.exe /c dir /s\"\n\n", prog_name);
}

/**
 * @brief Parses flexible timeout strings (e.g., "500ms", "5s", "2m", or raw numbers).
 *
 * @param str    Input string
 * @param out_ms Receives the timeout in milliseconds (0 disables the timeout)
 * @return 0 on success, -1 if the value is missing, malformed, or out of range
 */
static int parse_timeout(const char *str, uint32_t *out_ms) {
    if (!str || !out_ms || *str == '\0') return -1;

    char *endptr = NULL;
    double val = strtod(str, &endptr);
    /* "nan" and "inf" parse cleanly but fail every range comparison below, so
       they must be rejected explicitly before the conversion to uint32_t. */
    if (endptr == str || !isfinite(val) || val < 0.0) return -1;

    while (endptr && isspace((unsigned char)*endptr)) endptr++;

    double multiplier_ms;
    if (*endptr == '\0') {
        /* Default heuristic: values < 100 assumed seconds, >= 100 assumed milliseconds */
        multiplier_ms = (val < 100.0) ? 1000.0 : 1.0;
    } else if (strcmp(endptr, "ms") == 0) {
        multiplier_ms = 1.0;
    } else if (strcmp(endptr, "s") == 0 || strcmp(endptr, "sec") == 0) {
        multiplier_ms = 1000.0;
    } else if (strcmp(endptr, "m") == 0 || strcmp(endptr, "min") == 0) {
        multiplier_ms = 60000.0;
    } else {
        return -1;
    }

    double ms = val * multiplier_ms;
    if (ms < 0.0 || ms > 4294967295.0) return -1;

    *out_ms = (uint32_t)ms;
    return 0;
}

/**
 * @brief Reassembles tokens from argv into a single command line string, quoting as needed.
 *
 * Preserves spaces inside arguments by wrapping tokens containing whitespace in quotes.
 *
 * @param argc       Total argument count
 * @param argv       Argument vector
 * @param start_idx  Index of the first token belonging to the target command
 * @return Dynamically allocated command string (must be freed by caller)
 */
static char* assemble_command(int argc, char *argv[], int start_idx) {
    size_t total_len = 0;
    for (int i = start_idx; i < argc; ++i) {
        total_len += strlen(argv[i]) + 3; /* Allocate space for quotes and spaces */
    }
    if (total_len == 0) return NULL;

    char *cmd = (char*)malloc(total_len + 1);
    if (!cmd) return NULL;
    cmd[0] = '\0';

    for (int i = start_idx; i < argc; ++i) {
        bool needs_quotes = (strchr(argv[i], ' ') != NULL || strchr(argv[i], '\t') != NULL);
        if (i > start_idx) strcat(cmd, " ");
        if (needs_quotes) strcat(cmd, "\"");
        strcat(cmd, argv[i]);
        if (needs_quotes) strcat(cmd, "\"");
    }

    return cmd;
}

/**
 * @brief Main entry point for the CLI executable.
 */
int main(int argc, char *argv[]) {
    if (argc < 2) {
        print_help(argv[0]);
        return 1;
    }

    crr_options_t opts;
    crr_options_init(&opts);

    int cmd_start_idx = -1;
    char *dynamic_command = NULL;
    bool analyze_benchmark = false;
    bool custom_wall_time_threshold = false;
    double wall_time_threshold = 0.0;
    bool cpu_threshold_set = false;
    bool memory_threshold_set = false;
    double cpu_threshold_pct = 0.0;
    double memory_threshold_mib = 0.0;
    double self_cpu_threshold_pct = DEFAULT_SELF_CPU_LIMIT_PCT;
    double self_memory_threshold_mib = DEFAULT_SELF_RSS_LIMIT_MIB;

    /* Parse command-line options */
    for (int i = 1; i < argc; ++i) {
        if (strcmp(argv[i], "--") == 0) {
            /* Standard delimiter: everything following is target command */
            cmd_start_idx = i + 1;
            break;
        } else if (strcmp(argv[i], "-h") == 0 || strcmp(argv[i], "--help") == 0) {
            print_help(argv[0]);
            return 0;
        } else if (strcmp(argv[i], "-V") == 0 || strcmp(argv[i], "--version") == 0) {
            print_banner();
            return 0;
        } else if (strcmp(argv[i], "-t") == 0 || strcmp(argv[i], "--timeout") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            if (parse_timeout(argv[i], &opts.timeout_ms) != 0) {
                fprintf(stderr, "Error: Invalid timeout '%s'. Use e.g. 500ms, 5s, or 2m\n", argv[i]);
                return 1;
            }
        } else if (strcmp(argv[i], "-n") == 0 || strcmp(argv[i], "--repeat") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            char *endptr = NULL;
            long n = strtol(argv[i], &endptr, 10);
            if (endptr == argv[i] || *endptr != '\0' || n < 1 || n > 10000) {
                fprintf(stderr, "Error: Repeat count must be a number between 1 and 10000\n");
                return 1;
            }
            opts.repeat_count = (uint32_t)n;
        } else if (strcmp(argv[i], "-f") == 0 || strcmp(argv[i], "--format") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            if (strcmp(argv[i], "json") == 0) {
                opts.format = CRR_FORMAT_JSON;
            } else if (strcmp(argv[i], "csv") == 0) {
                opts.format = CRR_FORMAT_CSV;
            } else if (strcmp(argv[i], "human") == 0) {
                opts.format = CRR_FORMAT_HUMAN;
            } else {
                fprintf(stderr, "Error: Unknown format '%s'. Valid options: human, json, csv\n", argv[i]);
                return 1;
            }
        } else if (strcmp(argv[i], "--analyze") == 0) {
            analyze_benchmark = true;
        } else if (strcmp(argv[i], "--wall-time-threshold") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            char *endptr = NULL;
            wall_time_threshold = strtod(argv[i], &endptr);
            if (endptr == argv[i] || *endptr != '\0' ||
                !isfinite(wall_time_threshold) || wall_time_threshold < 0.0) {
                fprintf(stderr, "Error: Wall-time threshold must be a finite number of seconds >= 0\n");
                return 1;
            }
            analyze_benchmark = true;
            custom_wall_time_threshold = true;
        } else if (strcmp(argv[i], "--cpu-threshold") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            if (!parse_finite_double(argv[i], &cpu_threshold_pct) || cpu_threshold_pct < 0.0) {
                fprintf(stderr, "Error: CPU threshold must be a finite percentage >= 0\n");
                return 1;
            }
            cpu_threshold_set = true;
        } else if (strcmp(argv[i], "--memory-threshold") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            if (!parse_finite_double(argv[i], &memory_threshold_mib) || memory_threshold_mib <= 0.0) {
                fprintf(stderr, "Error: Memory threshold must be a finite MiB value > 0\n");
                return 1;
            }
            memory_threshold_set = true;
        } else if (strcmp(argv[i], "--self-cpu-threshold") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            if (!parse_finite_double(argv[i], &self_cpu_threshold_pct) || self_cpu_threshold_pct < 0.0) {
                fprintf(stderr, "Error: CRR CPU threshold must be a finite percentage >= 0\n");
                return 1;
            }
        } else if (strcmp(argv[i], "--self-memory-threshold") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            if (!parse_finite_double(argv[i], &self_memory_threshold_mib) ||
                self_memory_threshold_mib <= 0.0) {
                fprintf(stderr, "Error: CRR memory threshold must be a finite MiB value > 0\n");
                return 1;
            }
        } else if (strcmp(argv[i], "-o") == 0 || strcmp(argv[i], "--output") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            opts.output_file = argv[i];
        } else if (strcmp(argv[i], "-d") == 0 || strcmp(argv[i], "--dir") == 0) {
            if (++i >= argc) {
                fprintf(stderr, "Error: Missing argument for %s\n", argv[i - 1]);
                return 1;
            }
            opts.working_dir = argv[i];
        } else if (strcmp(argv[i], "-q") == 0 || strcmp(argv[i], "--quiet") == 0) {
            opts.quiet = true;
        } else if (strcmp(argv[i], "-c") == 0 || strcmp(argv[i], "--capture") == 0) {
            opts.capture_output = true;
        } else if (strcmp(argv[i], "--no-children") == 0) {
            opts.track_children = false;
        } else if (strcmp(argv[i], "-v") == 0 || strcmp(argv[i], "--verbose") == 0) {
            opts.verbose = true;
        } else if (argv[i][0] == '-') {
            fprintf(stderr, "Error: Unrecognized option '%s'. Use --help for usage.\n", argv[i]);
            return 1;
        } else {
            /* First non-option token initiates the target command string */
            cmd_start_idx = i;
            break;
        }
    }

    if (cmd_start_idx < 0 || cmd_start_idx >= argc) {
        fprintf(stderr, "Error: No command specified to execute.\n");
        fprintf(stderr, "Try '%s --help' for more information.\n", argv[0]);
        return 1;
    }
    if (analyze_benchmark && opts.repeat_count < 2) {
        fprintf(stderr, "Error: benchmark analysis requires --repeat of at least 2\n");
        return 1;
    }

    dynamic_command = assemble_command(argc, argv, cmd_start_idx);
    if (!dynamic_command) {
        fprintf(stderr, "Error: Failed to assemble command string.\n");
        return 1;
    }
    opts.command = dynamic_command;

    if (opts.verbose) {
        /* Diagnostics go to stderr so JSON/CSV reports on stdout stay parseable. */
        fprintf(stderr, "[CRR] Target command : %s\n", opts.command);
        fprintf(stderr, "[CRR] Working dir    : %s\n", opts.working_dir ? opts.working_dir : "<current>");
        fprintf(stderr, "[CRR] Timeout        : %u ms%s\n", opts.timeout_ms,
                opts.timeout_ms == 0 ? " (none)" : "");
        fprintf(stderr, "[CRR] Repeat count   : %u\n", opts.repeat_count);
        fprintf(stderr, "[CRR] Track children : %s\n", opts.track_children ? "YES (Job Object)" : "NO");
        fprintf(stderr, "[CRR] Capture output : %s\n", opts.capture_output ? "YES" : "NO");
        fprintf(stderr, "[CRR] Format         : %s\n",
                opts.format == CRR_FORMAT_JSON ? "json" : (opts.format == CRR_FORMAT_CSV ? "csv" : "human"));
    }
    uint64_t self_cpu_start_100ns = process_cpu_ticks_100ns();
    double self_wall_start_sec = monotonic_seconds();

    /* ========================================================================= */
    /* SINGLE-RUN EXECUTION PATH                                                 */
    /* ========================================================================= */
    if (opts.repeat_count == 1) {
        crr_metrics_t metrics;
        crr_output_t captured_out;
        memset(&captured_out, 0, sizeof(captured_out));

        uint64_t overhead_ticks_start = process_cpu_ticks_100ns();
        int res = execute_with_cli_monitoring(&opts, &metrics,
                                              opts.capture_output ? &captured_out : NULL,
                                              cpu_threshold_set, cpu_threshold_pct,
                                              memory_threshold_set, memory_threshold_mib);
        uint64_t overhead_ticks = process_cpu_ticks_100ns() - overhead_ticks_start;

        if (opts.verbose) {
            fprintf(stderr, "[CRR] Result         : status=%s (%d) exit=%d wall=%.6fs rss=%llu B processes=%u\n",
                    crr_status_str(metrics.status_code), (int)metrics.status_code, metrics.exit_code,
                    metrics.wall_time_sec, (unsigned long long)metrics.max_rss_bytes, metrics.process_count);
            fprintf(stderr, "[CRR] Overhead       : ");
            if (overhead_ticks == 0) {
                fprintf(stderr, "< 15.6 ms CRR CPU while supervising (below the Windows timer tick)");
                if (metrics.wall_time_sec > 0.0) {
                    fprintf(stderr, ", < %.2f%% of wall time", 100.0 * 0.015625 / metrics.wall_time_sec);
                }
            } else {
                fprintf(stderr, "%.3f ms CRR CPU while supervising (%llu timer ticks)",
                        (double)overhead_ticks / 10000.0,
                        (unsigned long long)((overhead_ticks + 156249ULL) / 156250ULL));
                if (metrics.wall_time_sec > 0.0) {
                    fprintf(stderr, ", %.2f%% of wall time",
                            100.0 * ((double)overhead_ticks / 10000000.0) / metrics.wall_time_sec);
                }
            }
            fprintf(stderr, "\n");
        }

        if (opts.capture_output) {
            if (captured_out.stdout_buf && captured_out.stdout_len > 0) {
                printf("[Child stdout]:\n%s\n", captured_out.stdout_buf);
            }
            if (captured_out.stderr_buf && captured_out.stderr_len > 0) {
                fprintf(stderr, "[Child stderr]:\n%s\n", captured_out.stderr_buf);
            }
            crr_free_output(&captured_out);
        }

        if (res != CRR_SUCCESS && !metrics.timed_out) {
            fprintf(stderr, "CRR Execution Error: %s (code %d)\n", crr_status_str((crr_status_t)res), res);
            if (res == CRR_ERR_SPAWN_FAILED) {
                fprintf(stderr, "CRR Launch Error: no executable or shell built-in matches '%s'.\n",
                        opts.command);
            }
        }

        /* Format report buffer */
        size_t report_cap = 8192;
        char *report_buf = (char*)malloc(report_cap);
        int report_ok = 0;
        if (!report_buf) {
            fprintf(stderr, "CRR Report Error: memory allocation failed.\n");
            report_ok = -1;
        } else {
            int format_rc = 0;
            if (opts.format == CRR_FORMAT_HUMAN) {
                format_rc = crr_format_human(&metrics, &opts, report_buf, report_cap);
            } else if (opts.format == CRR_FORMAT_JSON) {
                format_rc = crr_format_json(&metrics, &opts, report_buf, report_cap);
            } else if (opts.format == CRR_FORMAT_CSV) {
                format_rc = crr_format_csv(&metrics, &opts, report_buf, report_cap, true);
            }

            if (format_rc != 0) {
                fprintf(stderr, "CRR Report Error: failed to format the report (buffer too small).\n");
                report_ok = -1;
            } else if (crr_write_output(report_buf, opts.output_file) != 0) {
                fprintf(stderr, "CRR Report Error: failed to write the report to '%s'.\n",
                        opts.output_file ? opts.output_file : "<stdout>");
                report_ok = -1;
            }
            free(report_buf);
        }

        if (report_ok == 0 && (cpu_threshold_set || memory_threshold_set)) {
            print_benchmark_resource_limits(&metrics, 1, cpu_threshold_set,
                                            cpu_threshold_pct, memory_threshold_set,
                                            memory_threshold_mib);
        }
        print_self_performance_dashboard(self_cpu_start_100ns, self_wall_start_sec,
                                         self_cpu_threshold_pct, self_memory_threshold_mib);

        free(dynamic_command);
        if (report_ok != 0) return 1;
        if (metrics.timed_out) return 124;
        if (metrics.status_code != CRR_SUCCESS) return 1;
        return metrics.exit_code;
    }

    /* ========================================================================= */
    /* MULTI-RUN BENCHMARK EXECUTION PATH                                        */
    /* ========================================================================= */
    crr_metrics_t *runs = (crr_metrics_t*)malloc(opts.repeat_count * sizeof(crr_metrics_t));
    if (!runs) {
        fprintf(stderr, "Error: Memory allocation failed for benchmark runs.\n");
        free(dynamic_command);
        return 1;
    }

    if (opts.format == CRR_FORMAT_HUMAN && !opts.quiet) {
        printf("Benchmarking command across %u runs: %s\n", opts.repeat_count, opts.command);
    }

    /* Execute the command N times */
    uint64_t overhead_ticks_total = 0;
    for (uint32_t r = 0; r < opts.repeat_count; ++r) {
        if (opts.verbose) {
            fprintf(stderr, "[CRR] Running iteration %u/%u...\n", r + 1, opts.repeat_count);
        }
        uint64_t iter_ticks_start = process_cpu_ticks_100ns();
        int res = execute_with_cli_monitoring(&opts, &runs[r], NULL,
                                              cpu_threshold_set, cpu_threshold_pct,
                                              memory_threshold_set, memory_threshold_mib);
        uint64_t iter_ticks = process_cpu_ticks_100ns() - iter_ticks_start;
        overhead_ticks_total += iter_ticks;
        if (opts.verbose) {
            fprintf(stderr, "[CRR] Iteration %u/%u: status=%s (%d) exit=%d wall=%.6fs rss=%llu B overhead=%.3f ms\n",
                    r + 1, opts.repeat_count, crr_status_str(runs[r].status_code),
                    (int)runs[r].status_code, runs[r].exit_code, runs[r].wall_time_sec,
                    (unsigned long long)runs[r].max_rss_bytes, (double)iter_ticks / 10000.0);
        }
        if (res == CRR_ERR_SPAWN_FAILED) {
            fprintf(stderr, "CRR Launch Error: no executable or shell built-in matches '%s'.\n",
                    opts.command);
            print_self_performance_dashboard(self_cpu_start_100ns, self_wall_start_sec,
                                             self_cpu_threshold_pct, self_memory_threshold_mib);
            free(runs);
            free(dynamic_command);
            return 1;
        }
    }
    if (opts.verbose) {
        fprintf(stderr, "[CRR] Observer overhead: %.3f ms total, %.3f ms/run across %u runs "
                        "(%llu timer ticks)\n",
                (double)overhead_ticks_total / 10000.0,
                (double)overhead_ticks_total / 10000.0 / (double)opts.repeat_count,
                opts.repeat_count,
                (unsigned long long)((overhead_ticks_total + 156249ULL) / 156250ULL));
    }

    /* Calculate descriptive statistics across all runs */
    crr_stats_summary_t summary;
    crr_compute_stats(runs, opts.repeat_count, &summary);
    if (analyze_benchmark && !custom_wall_time_threshold) {
        wall_time_threshold = summary.wall_time.mean;
    }

    size_t report_cap = 16384 + (opts.repeat_count * 256);
    char *report_buf = (char*)malloc(report_cap);
    int report_ok = 0;
    if (!report_buf) {
        fprintf(stderr, "CRR Report Error: memory allocation failed.\n");
        report_ok = -1;
    } else {
        int format_rc = 0;
        if (opts.format == CRR_FORMAT_HUMAN) {
            format_rc = crr_format_stats_human(&summary, &opts, report_buf, report_cap);
        } else if (opts.format == CRR_FORMAT_JSON) {
            format_rc = crr_format_stats_json(&summary, runs, &opts, report_buf, report_cap);
        } else if (opts.format == CRR_FORMAT_CSV) {
            format_rc = crr_format_stats_csv(&summary, runs, &opts, report_buf, report_cap);
        }

        if (format_rc != 0) {
            fprintf(stderr, "CRR Report Error: failed to format the benchmark report (buffer too small).\n");
            report_ok = -1;
        } else if (crr_write_output(report_buf, opts.output_file) != 0) {
            fprintf(stderr, "CRR Report Error: failed to write the report to '%s'.\n",
                    opts.output_file ? opts.output_file : "<stdout>");
            report_ok = -1;
        }
        free(report_buf);
    }

    if (report_ok == 0) {
        /* Print derived analysis to stderr so machine-readable report files stay valid. */
        if (analyze_benchmark &&
            print_benchmark_analysis(runs, opts.repeat_count,
                                     wall_time_threshold, custom_wall_time_threshold) != 0) {
            fprintf(stderr, "CRR Analysis Error: failed to allocate or compute benchmark analysis.\n");
            report_ok = -1;
        }
        if (report_ok == 0 && (cpu_threshold_set || memory_threshold_set)) {
            print_benchmark_resource_limits(runs, opts.repeat_count, cpu_threshold_set,
                                            cpu_threshold_pct, memory_threshold_set,
                                            memory_threshold_mib);
        }
    }

    print_self_performance_dashboard(self_cpu_start_100ns, self_wall_start_sec,
                                     self_cpu_threshold_pct, self_memory_threshold_mib);
    free(runs);
    free(dynamic_command);
    if (report_ok != 0) return 1;
    return (summary.failed_runs > 0) ? 1 : 0;
}

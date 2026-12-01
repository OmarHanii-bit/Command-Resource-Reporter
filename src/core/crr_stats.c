/**
 * @file crr_stats.c
 * @brief Statistical calculation algorithms for multi-run benchmarks.
 * @responsibility Mariam Yasser Abobakr (692400268) - Timer & Benchmark Statistics.
 *
 * This module computes descriptive statistics for multi-run evaluations.
 *
 * Theory and Numerical Stability:
 * When computing sample variance, standard one-pass algorithms (\sum x^2 - (\sum x)^2 / N)
 * suffer from catastrophic cancellation when the variance is small compared to the squared mean.
 * This implementation uses a numerically stable two-pass algorithm:
 *   Pass 1: Computes the arithmetic sample mean (\mu).
 *   Pass 2: Computes squared deviations from the mean ((x_i - \mu)^2).
 *
 * Bessel's Correction:
 * Sample variance uses denominator (N - 1) instead of N to yield an unbiased estimator
 * of the population variance for small sample sizes:
 *   s^2 = \frac{1}{N - 1} \sum_{i=1}^{N} (x_i - \bar{x})^2
 *
 * Execution guide: see EXECUTION_GUIDE.md, "Understand the three benchmark
 * algorithms", for formulas and interpretation of EMA, Z-score, and thresholds.
 */

#include "crr_stats.h"
#include <math.h>
#include <string.h>

typedef enum {
    METRIC_WALL_TIME,
    METRIC_USER_CPU,
    METRIC_KERNEL_CPU,
    METRIC_TOTAL_CPU,
    METRIC_CPU_UTILIZATION,
    METRIC_MAX_RSS,
    METRIC_PAGE_FAULTS,
    METRIC_IO_READ,
    METRIC_IO_WRITE
} metric_kind_t;

static double get_metric_value(const crr_metrics_t *run, metric_kind_t metric) {
    switch (metric) {
        case METRIC_WALL_TIME:       return run->wall_time_sec;
        case METRIC_USER_CPU:        return run->user_cpu_time_sec;
        case METRIC_KERNEL_CPU:      return run->kernel_cpu_time_sec;
        case METRIC_TOTAL_CPU:       return run->total_cpu_time_sec;
        case METRIC_CPU_UTILIZATION: return run->cpu_utilization_pct;
        case METRIC_MAX_RSS:         return (double)run->max_rss_bytes;
        case METRIC_PAGE_FAULTS:     return (double)run->page_faults;
        case METRIC_IO_READ:         return (double)run->io_read_bytes;
        case METRIC_IO_WRITE:        return (double)run->io_write_bytes;
    }
    return 0.0;
}

/**
 * @brief Computes min, max, mean, and sample standard deviation for one run metric.
 *
 * @param runs    Array of execution measurements
 * @param count   Number of elements in the array
 * @param metric  Metric to extract from each run
 * @param out     Output pointer for the statistical metric container
 */
static void compute_single_metric(const crr_metrics_t *runs,
                                  size_t count,
                                  metric_kind_t metric,
                                  crr_stat_metric_t *out) {
    if (count == 0) {
        memset(out, 0, sizeof(*out));
        return;
    }

    /* Pass 1: Find min, max, and compute sum for arithmetic mean */
    double min = get_metric_value(&runs[0], metric);
    double max = min;
    double sum = 0.0;

    for (size_t i = 0; i < count; ++i) {
        double v = get_metric_value(&runs[i], metric);
        if (v < min) min = v;
        if (v > max) max = v;
        sum += v;
    }

    double mean = sum / (double)count;

    /* Pass 2: Compute sum of squared deviations from the sample mean */
    double var_sum = 0.0;
    for (size_t i = 0; i < count; ++i) {
        double diff = get_metric_value(&runs[i], metric) - mean;
        var_sum += diff * diff;
    }

    /* Apply Bessel's correction (N - 1) for sample standard deviation */
    double stddev = (count > 1) ? sqrt(var_sum / (double)(count - 1)) : 0.0;

    out->min = min;
    out->max = max;
    out->mean = mean;
    out->stddev = stddev;
}

/**
 * @brief Computes comprehensive multi-run statistics across all resource metrics.
 *
 * Extracts each metric directly from the run records and computes its summary without
 * allocating temporary arrays, while aggregating success, failure, and timeout tallies.
 *
 * @param runs     Array of individual run metrics
 * @param count    Number of runs in the array
 * @param summary  Output statistical summary structure
 */
void crr_compute_stats(const crr_metrics_t *runs, size_t count, crr_stats_summary_t *summary) {
    if (!runs || count == 0 || !summary) return;

    memset(summary, 0, sizeof(*summary));
    summary->runs_count = count;

    /* Aggregate outcomes without allocating temporary per-metric arrays. */
    for (size_t i = 0; i < count; ++i) {
        const crr_metrics_t *m = &runs[i];

        if (m->timed_out) {
            summary->timed_out_runs++;
        }
        if (m->status_code == CRR_SUCCESS && m->exit_code == 0) {
            summary->successful_runs++;
        } else {
            summary->failed_runs++;
        }
    }

    compute_single_metric(runs, count, METRIC_WALL_TIME, &summary->wall_time);
    compute_single_metric(runs, count, METRIC_USER_CPU, &summary->user_cpu);
    compute_single_metric(runs, count, METRIC_KERNEL_CPU, &summary->kernel_cpu);
    compute_single_metric(runs, count, METRIC_TOTAL_CPU, &summary->total_cpu);
    compute_single_metric(runs, count, METRIC_CPU_UTILIZATION, &summary->cpu_utilization);
    compute_single_metric(runs, count, METRIC_MAX_RSS, &summary->max_rss_bytes);
    compute_single_metric(runs, count, METRIC_PAGE_FAULTS, &summary->page_faults);
    compute_single_metric(runs, count, METRIC_IO_READ, &summary->io_read_bytes);
    compute_single_metric(runs, count, METRIC_IO_WRITE, &summary->io_write_bytes);
}

int crr_compute_ema(const double *values, size_t count, double alpha, double *output) {
    if (!values || !output || count == 0 || !isfinite(alpha) || alpha < 0.0 || alpha > 1.0) {
        return -1;
    }
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(values[i])) return -1;
    }

    /* Seed with the first observation, then smooth each newer sample against prior EMA. */
    output[0] = values[0];
    for (size_t i = 1; i < count; ++i) {
        output[i] = alpha * values[i] + (1.0 - alpha) * output[i - 1];
    }
    return 0;
}

int crr_detect_zscore_outliers(const double *values,
                               size_t count,
                               double cutoff,
                               double *z_scores,
                               bool *outliers) {
    if (!values || !z_scores || !outliers || count == 0 ||
        !isfinite(cutoff) || cutoff <= 0.0) {
        return -1;
    }

    /* Welford accumulation keeps the sample variance stable without a temporary array. */
    long double mean = 0.0L;
    long double squared_deviation_sum = 0.0L;
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(values[i])) return -1;
        long double value = (long double)values[i];
        long double delta = value - mean;
        mean += delta / (long double)(i + 1);
        squared_deviation_sum += delta * (value - mean);
    }

    /* Use Bessel's n-1 correction; a singleton or constant series has no outlier signal. */
    double standard_deviation = (count > 1)
        ? sqrt((double)(squared_deviation_sum / (long double)(count - 1)))
        : 0.0;
    if (!isfinite(standard_deviation)) return -1;

    /* Standardize each original observation; the cutoff is applied to absolute Z-score. */
    for (size_t i = 0; i < count; ++i) {
        z_scores[i] = standard_deviation > 0.0
            ? (double)(((long double)values[i] - mean) / (long double)standard_deviation)
            : 0.0;
        if (!isfinite(z_scores[i])) return -1;
        outliers[i] = fabs(z_scores[i]) >= cutoff;
    }
    return 0;
}

int crr_detect_threshold(const double *values,
                         size_t count,
                         double threshold,
                         bool *detected) {
    if (!values || !detected || count == 0 || !isfinite(threshold)) return -1;
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(values[i])) return -1;
    }
    /* This is an absolute limit check, and equality is considered a threshold crossing. */
    for (size_t i = 0; i < count; ++i) {
        detected[i] = values[i] >= threshold;
    }
    return 0;
}

/**
 * @file crr_stats.h
 * @brief Statistical analysis engine for multi-run benchmark evaluations.
 * @responsibility Mariam Yasser Abobakr (692400268) - Timer & Benchmark Statistics.
 *
 * This header defines data structures and functions for computing descriptive
 * statistics across multiple executions of the same command. It enables rigorous
 * benchmark comparisons by calculating:
 * - Minimum observed value
 * - Maximum observed value
 * - Arithmetic sample mean: \mu = (1/N) * \sum(x_i)
 * - Corrected sample standard deviation: \sigma = \sqrt{(1/(N-1)) * \sum(x_i - \mu)^2}
 *
 * Execution guide: see EXECUTION_GUIDE.md, "Understand the three benchmark
 * algorithms" and "What each GUI graph means".
 */

#ifndef CRR_STATS_H
#define CRR_STATS_H

#include "crr.h"

#ifdef __cplusplus
extern "C" {
#endif

/**
 * @brief Descriptive statistical summary for a single continuous metric.
 */
typedef struct {
    double min;     /**< Minimum observed value across all runs */
    double max;     /**< Maximum observed value across all runs */
    double mean;    /**< Arithmetic sample mean */
    double stddev;  /**< Sample standard deviation (Bessel-corrected with N-1 denominator) */
} crr_stat_metric_t;

/**
 * @brief Aggregated statistical summary covering all resource dimensions.
 */
typedef struct {
    size_t             runs_count;       /**< Total number of benchmark runs evaluated */
    size_t             successful_runs;  /**< Count of runs that exited with status 0 */
    size_t             failed_runs;      /**< Count of runs that returned non-zero exit codes */
    size_t             timed_out_runs;   /**< Count of runs that exceeded the timeout limit */

    crr_stat_metric_t  wall_time;        /**< Elapsed wall-clock time statistics (seconds) */
    crr_stat_metric_t  user_cpu;         /**< User mode CPU time statistics (seconds) */
    crr_stat_metric_t  kernel_cpu;       /**< Kernel mode CPU time statistics (seconds) */
    crr_stat_metric_t  total_cpu;        /**< Total CPU time statistics (seconds) */
    crr_stat_metric_t  cpu_utilization;  /**< CPU utilization percentage statistics (%) */
    crr_stat_metric_t  max_rss_bytes;    /**< Peak Resident Set Size statistics (bytes) */
    crr_stat_metric_t  page_faults;      /**< Page fault count statistics */
    crr_stat_metric_t  io_read_bytes;    /**< File/device read bytes statistics */
    crr_stat_metric_t  io_write_bytes;   /**< File/device write bytes statistics */
} crr_stats_summary_t;

/**
 * @brief Computes statistical metrics across an array of execution measurements.
 *
 * Performs two-pass variance calculation to prevent floating-point catastrophic cancellation.
 * If count is 1, standard deviation is set to 0.0.
 *
 * @param runs     Pointer to array of crr_metrics_t containing individual run results
 * @param count    Number of elements in the runs array
 * @param summary  Output pointer where statistical metrics will be stored
 */
void crr_compute_stats(const crr_metrics_t *runs, size_t count, crr_stats_summary_t *summary);

/**
 * @brief Computes an exponential moving average over an ordered numeric series.
 *
 * The first output equals the first observation; each later output is
 * alpha * current + (1 - alpha) * previous. Uses O(n) time and O(1) internal
 * memory; input and output buffers must each contain count elements.
 *
 * @param values Input observations
 * @param count Number of observations
 * @param alpha Smoothing factor in [0, 1]
 * @param output Destination for the smoothed series
 * @return 0 on success, -1 for invalid arguments or non-finite observations
 */
int crr_compute_ema(const double *values, size_t count, double alpha, double *output);

/**
 * @brief Marks observations whose absolute sample Z-score meets the cutoff.
 *
 * Uses the sample standard deviation (n - 1). For fewer than two observations
 * or a constant series, all scores and outlier flags are zero/false.
 *
 * @param values Input observations
 * @param count Number of observations
 * @param cutoff Positive absolute Z-score cutoff
 * @param z_scores Destination for signed Z-scores
 * @param outliers Destination for outlier flags
 * @return 0 on success, -1 for invalid arguments or non-finite observations
 */
int crr_detect_zscore_outliers(const double *values,
                               size_t count,
                               double cutoff,
                               double *z_scores,
                               bool *outliers);

/**
 * @brief Marks observations greater than or equal to an absolute threshold.
 *
 * @param values Input observations
 * @param count Number of observations
 * @param threshold Numeric threshold
 * @param detected Destination for threshold-crossing flags
 * @return 0 on success, -1 for invalid arguments or non-finite observations
 */
int crr_detect_threshold(const double *values,
                         size_t count,
                         double threshold,
                         bool *detected);

#ifdef __cplusplus
}
#endif

#endif /* CRR_STATS_H */

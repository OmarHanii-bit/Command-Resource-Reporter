/**
 * @file chart.h
 * @brief Lightweight Win32 chart child control for CRR's GUI.
 * @responsibility MennaAllah Gamal Ali (692400739) - GUI Front-End Engineer.
 * Execution guide: see EXECUTION_GUIDE.md, "What each GUI graph means", for
 * the live sample structure and corresponding output visuals.
 */

#ifndef CRR_GUI_CHART_H
#define CRR_GUI_CHART_H

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
#include "crr.h"

#define CRR_CHART_CLASS_NAME "CRR_BenchmarkChart"
#define CRR_CHART_LIVE_CAPACITY 120

typedef struct {
    double elapsed_sec;
    double target_cpu_pct;
    double target_cpu_ema_pct;
    uint64_t target_rss_bytes;
    double target_rss_ema_bytes;
    double crr_cpu_pct;
    uint64_t crr_rss_bytes;
    double target_cpu_limit_pct;
    double target_rss_limit_mib;
    double crr_cpu_limit_pct;
    double crr_rss_limit_mib;
    bool crr_sample_valid;
} crr_chart_live_sample_t;

bool crr_chart_register_class(HINSTANCE instance);
HWND crr_chart_create(HWND parent, HINSTANCE instance, int control_id,
                      int x, int y, int width, int height);
void crr_chart_reset_live(HWND chart);
bool crr_chart_add_live_sample(HWND chart, const crr_chart_live_sample_t *sample);
/** Forces an immediate repaint so samples held by the redraw throttle are shown. */
void crr_chart_refresh(HWND chart);
bool crr_chart_set_benchmark(HWND chart, const crr_metrics_t *runs, size_t count,
                             double wall_time_threshold_sec, bool custom_threshold);

#endif

/**
 * @file chart.c
 * @brief GDI charts for live monitoring and completed CRR benchmarks.
 * @responsibility MennaAllah Gamal Ali (692400739) - GUI Front-End Engineer.
 * Execution guide: see EXECUTION_GUIDE.md, "What each GUI graph means", for
 * live-series colors, benchmark markers, gauge limits, and chart behavior.
 */

#include "chart.h"
#include "crr_stats.h"

#include <windows.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define WM_CRR_CHART_RESET        (WM_APP + 71)
#define WM_CRR_CHART_ADD_SAMPLE   (WM_APP + 72)
#define WM_CRR_CHART_SET_RUNS     (WM_APP + 73)
#define CHART_EMA_ALPHA           0.30
#define CHART_ZSCORE_CUTOFF       2.0
#define BYTES_PER_MIB             1048576.0

typedef struct {
    const crr_metrics_t *runs;
    size_t count;
    double wall_time_threshold_sec;
    bool custom_threshold;
} chart_runs_request_t;

typedef struct {
    crr_chart_live_sample_t live[CRR_CHART_LIVE_CAPACITY];
    size_t live_count;
    size_t live_next;
    bool benchmark_mode;
    size_t run_count;
    double *wall_times;
    double *ema;
    double *z_scores;
    double *cpu_utilization;
    double *rss_mib;
    bool *outliers;
    bool *threshold_hits;
    double wall_time_threshold;
    bool custom_threshold;
    crr_chart_live_sample_t last_live;
    DWORD last_redraw_ms;
} chart_state_t;

static void free_benchmark_data(chart_state_t *state) {
    if (!state) return;
    free(state->wall_times);
    free(state->ema);
    free(state->z_scores);
    free(state->cpu_utilization);
    free(state->rss_mib);
    free(state->outliers);
    free(state->threshold_hits);
    state->wall_times = NULL;
    state->ema = NULL;
    state->z_scores = NULL;
    state->cpu_utilization = NULL;
    state->rss_mib = NULL;
    state->outliers = NULL;
    state->threshold_hits = NULL;
    state->run_count = 0;
    state->wall_time_threshold = 0.0;
    state->custom_threshold = false;
    state->benchmark_mode = false;
}

static bool prepare_benchmark_data(chart_state_t *state,
                                   const crr_metrics_t *runs,
                                   size_t count,
                                   double wall_time_threshold_sec,
                                   bool custom_threshold) {
    if (!state || !runs || count < 2 ||
        count > SIZE_MAX / sizeof(crr_metrics_t) ||
        count > SIZE_MAX / sizeof(double)) {
        return false;
    }

    double *wall_times = (double*)malloc(count * sizeof(*wall_times));
    double *ema = (double*)malloc(count * sizeof(*ema));
    double *z_scores = (double*)malloc(count * sizeof(*z_scores));
    double *cpu_utilization = (double*)malloc(count * sizeof(*cpu_utilization));
    double *rss_mib = (double*)malloc(count * sizeof(*rss_mib));
    bool *outliers = (bool*)malloc(count * sizeof(*outliers));
    bool *threshold_hits = (bool*)malloc(count * sizeof(*threshold_hits));
    if (!wall_times || !ema || !z_scores || !cpu_utilization || !rss_mib ||
        !outliers || !threshold_hits) {
        free(wall_times);
        free(ema);
        free(z_scores);
        free(cpu_utilization);
        free(rss_mib);
        free(outliers);
        free(threshold_hits);
        return false;
    }

    for (size_t i = 0; i < count; ++i) {
        wall_times[i] = runs[i].wall_time_sec;
        cpu_utilization[i] = runs[i].cpu_utilization_pct;
        rss_mib[i] = (double)runs[i].max_rss_bytes / BYTES_PER_MIB;
    }

    crr_stats_summary_t summary;
    crr_compute_stats(runs, count, &summary);
    double threshold = custom_threshold
        ? wall_time_threshold_sec : summary.wall_time.mean;
    if (!isfinite(threshold) ||
        crr_compute_ema(wall_times, count, CHART_EMA_ALPHA, ema) != 0 ||
        crr_detect_zscore_outliers(wall_times, count, CHART_ZSCORE_CUTOFF,
                                   z_scores, outliers) != 0 ||
        crr_detect_threshold(wall_times, count, threshold,
                             threshold_hits) != 0) {
        free(wall_times);
        free(ema);
        free(z_scores);
        free(cpu_utilization);
        free(rss_mib);
        free(outliers);
        free(threshold_hits);
        return false;
    }

    free_benchmark_data(state);
    state->run_count = count;
    state->wall_times = wall_times;
    state->ema = ema;
    state->z_scores = z_scores;
    state->cpu_utilization = cpu_utilization;
    state->rss_mib = rss_mib;
    state->outliers = outliers;
    state->threshold_hits = threshold_hits;
    state->wall_time_threshold = threshold;
    state->custom_threshold = custom_threshold;
    state->benchmark_mode = true;
    return true;
}

static void draw_text(HDC dc, int x, int y, const char *text, COLORREF color) {
    SetTextColor(dc, color);
    TextOutA(dc, x, y, text, (int)strlen(text));
}

typedef enum {
    LEGEND_LINE,
    LEGEND_DASHED,
    LEGEND_CIRCLE,
    LEGEND_SQUARE
} legend_style_t;

typedef struct {
    legend_style_t style;
    COLORREF color;
    const char *label;
} legend_item_t;

static int text_width(HDC dc, const char *text) {
    SIZE size;
    if (!GetTextExtentPoint32A(dc, text, (int)strlen(text), &size)) return 0;
    return size.cx;
}

static int legend_item_width(HDC dc, const legend_item_t *item) {
    return 18 + text_width(dc, item->label);
}

static int legend_width(HDC dc, const legend_item_t *items, size_t count) {
    int total = 0;
    for (size_t i = 0; i < count; ++i) {
        total += legend_item_width(dc, &items[i]);
        if (i + 1 < count) total += 10;
    }
    return total;
}

static void draw_legend_item(HDC dc, int x, int y, const legend_item_t *item) {
    int mid = y + 6;
    if (item->style == LEGEND_LINE || item->style == LEGEND_DASHED) {
        HPEN pen = CreatePen(item->style == LEGEND_DASHED ? PS_DASH : PS_SOLID,
                             item->style == LEGEND_DASHED ? 1 : 2, item->color);
        if (pen) {
            HGDIOBJ old_pen = SelectObject(dc, pen);
            MoveToEx(dc, x, mid, NULL);
            LineTo(dc, x + 14, mid);
            SelectObject(dc, old_pen);
            DeleteObject(pen);
        }
    } else {
        HBRUSH brush = CreateSolidBrush(item->color);
        HPEN pen = CreatePen(PS_SOLID, 1, RGB(255, 255, 255));
        if (brush && pen) {
            HGDIOBJ old_brush = SelectObject(dc, brush);
            HGDIOBJ old_pen = SelectObject(dc, pen);
            if (item->style == LEGEND_CIRCLE) {
                Ellipse(dc, x + 2, mid - 4, x + 11, mid + 5);
            } else {
                Rectangle(dc, x + 3, mid - 4, x + 10, mid + 3);
            }
            SelectObject(dc, old_pen);
            SelectObject(dc, old_brush);
        }
        if (brush) DeleteObject(brush);
        if (pen) DeleteObject(pen);
    }
    draw_text(dc, x + 18, y, item->label, RGB(51, 65, 85));
}

static void draw_legend(HDC dc, int x, int y, const legend_item_t *items, size_t count) {
    for (size_t i = 0; i < count; ++i) {
        draw_legend_item(dc, x, y, &items[i]);
        x += legend_item_width(dc, &items[i]);
        if (i + 1 < count) x += 10;
    }
}

/* True when a threshold can be plotted without flattening the data series. */
static bool threshold_fits_scale(const double *values, size_t count, double threshold) {
    if (!values || count == 0 || !isfinite(threshold)) return false;
    double min_value = values[0];
    double max_value = values[0];
    for (size_t i = 1; i < count; ++i) {
        if (values[i] < min_value) min_value = values[i];
        if (values[i] > max_value) max_value = values[i];
    }
    double padding = (max_value - min_value) * 0.10;
    if (padding < 0.01) padding = (fabs(max_value) + 1.0) * 0.05;
    double low = min_value - padding;
    double high = max_value + padding;
    if (threshold >= low && threshold <= high) return true;
    double expanded_low = threshold < low ? threshold : low;
    double expanded_high = threshold > high ? threshold : high;
    double expanded_span = expanded_high - expanded_low;
    return expanded_span > 0.0 && (high - low) / expanded_span >= 0.35;
}

static void draw_heading_with_markers(HDC dc, RECT client, const char *heading) {
    draw_text(dc, 8, 5, heading, RGB(31, 41, 55));
    const legend_item_t marker_legend[] = {
        { LEGEND_CIRCLE, RGB(220, 38, 38), "Z outlier" },
        { LEGEND_SQUARE, RGB(124, 58, 237), "threshold hit" }
    };
    const size_t marker_legend_count =
        sizeof(marker_legend) / sizeof(marker_legend[0]);
    int marker_width = legend_width(dc, marker_legend, marker_legend_count);
    if (8 + text_width(dc, heading) + 12 + marker_width <= client.right - 10) {
        draw_legend(dc, client.right - 10 - marker_width, 5,
                    marker_legend, marker_legend_count);
    }
}

static int plot_x(RECT plot, size_t index, size_t count) {
    int width = plot.right - plot.left;
    if (count < 2 || width <= 0) return plot.left + width / 2;
    return plot.left + (int)(((double)index / (double)(count - 1)) * width + 0.5);
}

static int plot_y(RECT plot, double value, double min_value, double max_value) {
    int height = plot.bottom - plot.top;
    double span = max_value - min_value;
    if (height <= 0 || span <= 0.0) return plot.bottom;
    double fraction = (value - min_value) / span;
    if (fraction < 0.0) fraction = 0.0;
    if (fraction > 1.0) fraction = 1.0;
    return plot.bottom - (int)(fraction * height + 0.5);
}

static void draw_series(HDC dc, RECT plot, const double *values, size_t count,
                        double min_value, double max_value, COLORREF color,
                        int width, bool draw_points) {
    if (!values || count == 0) return;
    HPEN pen = CreatePen(PS_SOLID, width, color);
    if (!pen) return;
    HGDIOBJ old_pen = SelectObject(dc, pen);
    HBRUSH point_brush = draw_points && count <= 12
        ? CreateSolidBrush(color) : NULL;
    bool have_previous = false;
    POINT previous = {0, 0};
    for (size_t i = 0; i < count; ++i) {
        if (!isfinite(values[i])) {
            have_previous = false;
            continue;
        }
        POINT current = { plot_x(plot, i, count),
                          plot_y(plot, values[i], min_value, max_value) };
        if (have_previous) {
            MoveToEx(dc, previous.x, previous.y, NULL);
            LineTo(dc, current.x, current.y);
        }
        if (point_brush) {
            HGDIOBJ old_brush = SelectObject(dc, point_brush);
            Ellipse(dc, current.x - 3, current.y - 3,
                    current.x + 4, current.y + 4);
            SelectObject(dc, old_brush);
        }
        previous = current;
        have_previous = true;
    }
    if (point_brush) DeleteObject(point_brush);
    SelectObject(dc, old_pen);
    DeleteObject(pen);
}

static void draw_plot(HDC dc, RECT area, const char *title, const char *unit,
                      const double *values, const double *secondary,
                      const double *z_scores,
                      const bool *outliers, const bool *threshold_hits,
                      size_t count, double threshold, bool show_threshold,
                      COLORREF primary_color,
                      const legend_item_t *legend, size_t legend_count,
                      bool limit_scale_to_data) {
    /* Compact panels preserve a visible sparkline when the report shares the pane. */
    int area_height = area.bottom - area.top;
    if (count == 0 || area.right - area.left < 140 || area_height < 38) return;
    bool compact = area_height < 70;

    char label[64];
    draw_text(dc, area.left + 5, area.top, title, RGB(31, 41, 55));
    int legend_indent = 0;
    if (legend && legend_count > 0) {
        int width = legend_width(dc, legend, legend_count);
        int title_end = area.left + 5 + text_width(dc, title) + 12;
        int right_edge = area.right - 10;
        if (title_end + width <= right_edge) {
            draw_legend(dc, right_edge - width, area.top, legend, legend_count);
        } else {
            draw_legend(dc, area.left + 5, area.top + 13, legend, legend_count);
            legend_indent = 14;
        }
    }
    RECT plot = compact
        ? (RECT){ area.left + 5, area.top + 16 + legend_indent, area.right - 10, area.bottom - 3 }
        : (RECT){ area.left + 43, area.top + 25 + legend_indent, area.right - 10, area.bottom - 23 };
    if (plot.bottom <= plot.top) return;

    double min_value = values[0];
    double max_value = values[0];
    for (size_t i = 0; i < count; ++i) {
        if (values[i] < min_value) min_value = values[i];
        if (values[i] > max_value) max_value = values[i];
        if (secondary) {
            if (secondary[i] < min_value) min_value = secondary[i];
            if (secondary[i] > max_value) max_value = secondary[i];
        }
    }
    bool threshold_visible = false;
    if (show_threshold) {
        if (!limit_scale_to_data) {
            if (threshold < min_value) min_value = threshold;
            if (threshold > max_value) max_value = threshold;
            threshold_visible = true;
        } else {
            double data_padding = (max_value - min_value) * 0.10;
            if (data_padding < 0.01) data_padding = (fabs(max_value) + 1.0) * 0.05;
            double low = min_value - data_padding;
            double high = max_value + data_padding;
            if (threshold >= low && threshold <= high) {
                threshold_visible = true;
            } else {
                double expanded_low = threshold < low ? threshold : low;
                double expanded_high = threshold > high ? threshold : high;
                double expanded_span = expanded_high - expanded_low;
                if (expanded_span > 0.0 && (high - low) / expanded_span >= 0.35) {
                    min_value = expanded_low;
                    max_value = expanded_high;
                    threshold_visible = true;
                }
            }
        }
    }
    double padding = (max_value - min_value) * 0.10;
    if (padding < 0.01) padding = (fabs(max_value) + 1.0) * 0.05;
    min_value -= padding;
    max_value += padding;

    HPEN grid_pen = CreatePen(PS_SOLID, 1, RGB(225, 229, 235));
    HPEN axis_pen = CreatePen(PS_SOLID, 1, RGB(100, 116, 139));
    if (!grid_pen || !axis_pen) {
        if (grid_pen) DeleteObject(grid_pen);
        if (axis_pen) DeleteObject(axis_pen);
        return;
    }
    HGDIOBJ old_pen = SelectObject(dc, grid_pen);
    if (compact) {
        MoveToEx(dc, plot.left, plot.bottom, NULL);
        LineTo(dc, plot.right, plot.bottom);
    } else {
        for (int tick = 0; tick <= 3; ++tick) {
            int y = plot.bottom - (int)(((double)tick / 3.0) *
                                        (plot.bottom - plot.top) + 0.5);
            MoveToEx(dc, plot.left, y, NULL);
            LineTo(dc, plot.right, y);
            double value = min_value + ((double)tick / 3.0) * (max_value - min_value);
            if (strcmp(unit, "%") == 0) {
                snprintf(label, sizeof(label), "%.0f%%", value);
            } else if (strcmp(unit, "MiB") == 0) {
                snprintf(label, sizeof(label), "%.1f", value);
            } else {
                snprintf(label, sizeof(label), "%.3f", value);
            }
            SetTextColor(dc, RGB(75, 85, 99));
            TextOutA(dc, area.left + 1, y - 7, label, (int)strlen(label));
        }
    }
    SelectObject(dc, axis_pen);
    if (!compact) {
        MoveToEx(dc, plot.left, plot.top, NULL);
        LineTo(dc, plot.left, plot.bottom);
        LineTo(dc, plot.right, plot.bottom);
    }
    SelectObject(dc, old_pen);
    DeleteObject(grid_pen);
    DeleteObject(axis_pen);

    draw_series(dc, plot, values, count, min_value, max_value,
                primary_color, 2, true);
    if (secondary) {
        draw_series(dc, plot, secondary, count, min_value, max_value,
                    RGB(234, 88, 12), 2, false);
    }

    if (show_threshold && threshold_visible) {
        HPEN threshold_pen = CreatePen(PS_DASH, 1, RGB(71, 85, 105));
        if (threshold_pen) {
            old_pen = SelectObject(dc, threshold_pen);
            int y = plot_y(plot, threshold, min_value, max_value);
            MoveToEx(dc, plot.left, y, NULL);
            LineTo(dc, plot.right, y);
            SelectObject(dc, old_pen);
            DeleteObject(threshold_pen);
        }
    }

    /* Red circles identify Z-score outliers; purple squares identify threshold hits. */
    if (outliers || threshold_hits) {
        for (size_t i = 0; i < count; ++i) {
            bool is_outlier = outliers && outliers[i];
            bool is_threshold_hit = threshold_hits && threshold_hits[i];
            if (!is_outlier && !is_threshold_hit) continue;
            int x = plot_x(plot, i, count);
            int y = plot_y(plot, values[i], min_value, max_value);
            HBRUSH brush = CreateSolidBrush(is_outlier ? RGB(220, 38, 38)
                                                       : RGB(124, 58, 237));
            HPEN marker_pen = CreatePen(PS_SOLID, 1, RGB(255, 255, 255));
            if (brush && marker_pen) {
                HGDIOBJ old_brush = SelectObject(dc, brush);
                old_pen = SelectObject(dc, marker_pen);
                if (is_outlier) {
                    Ellipse(dc, x - 4, y - 4, x + 5, y + 5);
                } else {
                    Rectangle(dc, x - 3, y - 3, x + 4, y + 4);
                }
                SelectObject(dc, old_pen);
                SelectObject(dc, old_brush);
            }
            if (brush) DeleteObject(brush);
            if (marker_pen) DeleteObject(marker_pen);
            if (is_outlier && z_scores && !compact) {
                char z_label[24];
                snprintf(z_label, sizeof(z_label), "z=%.1f", z_scores[i]);
                draw_text(dc, x + 5, y - 8, z_label, RGB(185, 28, 28));
            }
        }
    }

    if (count > 1 && !compact) {
        snprintf(label, sizeof(label), "1");
        draw_text(dc, plot.left, plot.bottom + 2, label, RGB(75, 85, 99));
        snprintf(label, sizeof(label), "%zu", count);
        SIZE text_size;
        GetTextExtentPoint32A(dc, label, (int)strlen(label), &text_size);
        draw_text(dc, plot.right - text_size.cx, plot.bottom + 2, label, RGB(75, 85, 99));
    }
}

static void draw_gauge(HDC dc, int x, int y, int width, const char *label,
                       double value, double limit, double scale, const char *unit) {
    char text[128];
    if (strcmp(unit, "%") == 0) {
        snprintf(text, sizeof(text), "%s %.1f%% (limit %.0f%%)",
                 label, value, limit);
    } else {
        snprintf(text, sizeof(text), "%s %.1f %s (limit %.0f)",
                 label, value, unit, limit);
    }
    draw_text(dc, x, y, text,
              value > limit ? RGB(185, 28, 28) : RGB(31, 41, 55));

    RECT bar = { x, y + 16, x + width, y + 27 };
    HBRUSH background = CreateSolidBrush(RGB(226, 232, 240));
    if (background) {
        FillRect(dc, &bar, background);
        DeleteObject(background);
    }
    if (scale <= 0.0) scale = 1.0;
    double fraction = value / scale;
    if (fraction < 0.0) fraction = 0.0;
    if (fraction > 1.0) fraction = 1.0;
    RECT fill = bar;
    fill.right = fill.left + (int)(fraction * (bar.right - bar.left));
    HBRUSH fill_brush = CreateSolidBrush(value > limit
                                        ? RGB(220, 38, 38) : RGB(37, 99, 235));
    if (fill_brush) {
        FillRect(dc, &fill, fill_brush);
        DeleteObject(fill_brush);
    }
    int limit_x = bar.left + (int)((limit / scale) * (bar.right - bar.left));
    HPEN limit_pen = CreatePen(PS_SOLID, 2, RGB(15, 23, 42));
    if (limit_pen) {
        HGDIOBJ old_pen = SelectObject(dc, limit_pen);
        MoveToEx(dc, limit_x, bar.top - 2, NULL);
        LineTo(dc, limit_x, bar.bottom + 2);
        SelectObject(dc, old_pen);
        DeleteObject(limit_pen);
    }
}

static void draw_self_dashboard(HDC dc, RECT client,
                                const crr_chart_live_sample_t *sample) {
    int top = client.bottom - 75;
    HPEN separator = CreatePen(PS_SOLID, 1, RGB(203, 213, 225));
    if (separator) {
        HGDIOBJ old_pen = SelectObject(dc, separator);
        MoveToEx(dc, 10, top, NULL);
        LineTo(dc, client.right - 10, top);
        SelectObject(dc, old_pen);
        DeleteObject(separator);
    }
    draw_text(dc, 10, top + 5, "CRR self-performance (bar = current, tick = limit)",
              RGB(31, 41, 55));
    if (!sample || !sample->crr_sample_valid) {
        draw_text(dc, 10, top + 24, "CRR CPU/RSS sample unavailable", RGB(185, 28, 28));
        return;
    }

    int width = (client.right - 35) / 2;
    double cpu_scale = sample->crr_cpu_pct > sample->crr_cpu_limit_pct
        ? sample->crr_cpu_pct * 1.15 : sample->crr_cpu_limit_pct;
    if (cpu_scale < 10.0) cpu_scale = 10.0;
    double rss_mib = (double)sample->crr_rss_bytes / BYTES_PER_MIB;
    double rss_scale = rss_mib > sample->crr_rss_limit_mib
        ? rss_mib * 1.15 : sample->crr_rss_limit_mib;
    if (rss_scale < 1.0) rss_scale = 1.0;
    draw_gauge(dc, 10, top + 24, width, "CPU", sample->crr_cpu_pct,
               sample->crr_cpu_limit_pct, cpu_scale, "%");
    draw_gauge(dc, 20 + width, top + 24, width, "RSS", rss_mib,
               sample->crr_rss_limit_mib, rss_scale, "MiB");
}

static void draw_chart(HWND hwnd, chart_state_t *state) {
    PAINTSTRUCT paint;
    HDC dc = BeginPaint(hwnd, &paint);
    RECT client;
    GetClientRect(hwnd, &client);
    HBRUSH background = CreateSolidBrush(RGB(255, 255, 255));
    if (background) {
        FillRect(dc, &client, background);
        DeleteObject(background);
    }
    SetBkMode(dc, TRANSPARENT);

    if (!state) {
        draw_text(dc, 10, 10, "Chart data unavailable", RGB(185, 28, 28));
        EndPaint(hwnd, &paint);
        return;
    }

    if (state->benchmark_mode && state->run_count > 1) {
        char heading[128];
        snprintf(heading, sizeof(heading), "Benchmark n=%zu", state->run_count);
        draw_heading_with_markers(dc, client, heading);

        const legend_item_t wall_legend_custom[] = {
            { LEGEND_LINE, RGB(37, 99, 235), "measured" },
            { LEGEND_LINE, RGB(234, 88, 12), "EMA" },
            { LEGEND_DASHED, RGB(71, 85, 105), "custom limit" }
        };
        const legend_item_t wall_legend_mean[] = {
            { LEGEND_LINE, RGB(37, 99, 235), "measured" },
            { LEGEND_LINE, RGB(234, 88, 12), "EMA" },
            { LEGEND_DASHED, RGB(71, 85, 105), "batch mean" }
        };
        const legend_item_t cpu_legend[] = {
            { LEGEND_LINE, RGB(22, 163, 74), "per run" }
        };
        const legend_item_t rss_legend[] = {
            { LEGEND_LINE, RGB(124, 58, 237), "per run" }
        };

        int plot_top = 25;
        int plot_bottom = client.bottom - 78;
        int panel_height = (plot_bottom - plot_top) / 3;
        RECT panel = { 5, plot_top, client.right - 5, plot_top + panel_height };
        const legend_item_t *wall_legend = state->custom_threshold
            ? wall_legend_custom : wall_legend_mean;
        size_t wall_legend_count = state->custom_threshold
            ? sizeof(wall_legend_custom) / sizeof(wall_legend_custom[0])
            : sizeof(wall_legend_mean) / sizeof(wall_legend_mean[0]);
        draw_plot(dc, panel, "Wall time (s)", "s",
                  state->wall_times, state->ema, state->z_scores, state->outliers,
                  state->threshold_hits, state->run_count,
                  state->wall_time_threshold, true, RGB(37, 99, 235),
                  wall_legend, wall_legend_count, false);
        panel.top += panel_height;
        panel.bottom += panel_height;

        draw_plot(dc, panel, "CPU utilization (%)", "%", state->cpu_utilization,
                  NULL, NULL, NULL, NULL, state->run_count, 0.0, false,
                  RGB(22, 163, 74), cpu_legend,
                  sizeof(cpu_legend) / sizeof(cpu_legend[0]), false);
        panel.top += panel_height;
        panel.bottom += panel_height;
        draw_plot(dc, panel, "Peak RSS (MiB)", "MiB", state->rss_mib, NULL,
                  NULL, NULL, NULL, state->run_count, 0.0, false,
                  RGB(124, 58, 237), rss_legend,
                  sizeof(rss_legend) / sizeof(rss_legend[0]), false);
        draw_self_dashboard(dc, client, &state->last_live);
    } else {
        draw_heading_with_markers(dc, client, "Live target (120)");

        double cpu[CRR_CHART_LIVE_CAPACITY];
        double ema[CRR_CHART_LIVE_CAPACITY];
        double rss[CRR_CHART_LIVE_CAPACITY];
        double rss_ema[CRR_CHART_LIVE_CAPACITY];
        double cpu_z[CRR_CHART_LIVE_CAPACITY] = {0.0};
        double rss_z[CRR_CHART_LIVE_CAPACITY] = {0.0};
        bool cpu_outliers[CRR_CHART_LIVE_CAPACITY] = {false};
        bool rss_outliers[CRR_CHART_LIVE_CAPACITY] = {false};
        bool cpu_hit_markers[CRR_CHART_LIVE_CAPACITY] = {false};
        bool rss_hit_markers[CRR_CHART_LIVE_CAPACITY] = {false};
        size_t count = state->live_count;
        size_t first = state->live_count == CRR_CHART_LIVE_CAPACITY
            ? state->live_next : 0;
        for (size_t i = 0; i < count; ++i) {
            size_t index = (first + i) % CRR_CHART_LIVE_CAPACITY;
            cpu[i] = state->live[index].target_cpu_pct;
            ema[i] = state->live[index].target_cpu_ema_pct;
            rss[i] = (double)state->live[index].target_rss_bytes / BYTES_PER_MIB;
            rss_ema[i] = (double)state->live[index].target_rss_ema_bytes / BYTES_PER_MIB;
        }

        double cpu_limit = state->last_live.target_cpu_limit_pct;
        double rss_limit = state->last_live.target_rss_limit_mib;
        bool cpu_z_valid = false;
        bool rss_z_valid = false;
        if (count > 0) {
            cpu_z_valid = crr_detect_zscore_outliers(cpu, count, CHART_ZSCORE_CUTOFF,
                                                     cpu_z, cpu_outliers) == 0;
            rss_z_valid = crr_detect_zscore_outliers(rss, count, CHART_ZSCORE_CUTOFF,
                                                     rss_z, rss_outliers) == 0;
            bool cpu_hits[CRR_CHART_LIVE_CAPACITY];
            bool rss_hits[CRR_CHART_LIVE_CAPACITY];
            if (crr_detect_threshold(cpu, count, cpu_limit, cpu_hits) == 0) {
                cpu_hit_markers[count - 1] = cpu_hits[count - 1];
            }
            if (crr_detect_threshold(rss, count, rss_limit, rss_hits) == 0) {
                rss_hit_markers[count - 1] = rss_hits[count - 1];
            }
        }

        char cpu_limit_label[64];
        char rss_limit_label[64];
        if (threshold_fits_scale(cpu, count, cpu_limit)) {
            snprintf(cpu_limit_label, sizeof(cpu_limit_label),
                     "limit %.0f%%", cpu_limit);
        } else {
            snprintf(cpu_limit_label, sizeof(cpu_limit_label),
                     "limit %.0f%% (off-scale)", cpu_limit);
        }
        if (threshold_fits_scale(rss, count, rss_limit)) {
            snprintf(rss_limit_label, sizeof(rss_limit_label),
                     "limit %.0f MiB", rss_limit);
        } else {
            snprintf(rss_limit_label, sizeof(rss_limit_label),
                     "limit %.0f (off-scale)", rss_limit);
        }
        const legend_item_t cpu_legend[] = {
            { LEGEND_LINE, RGB(37, 99, 235), "raw" },
            { LEGEND_LINE, RGB(234, 88, 12), "EMA" },
            { LEGEND_DASHED, RGB(71, 85, 105), cpu_limit_label }
        };
        const legend_item_t rss_legend[] = {
            { LEGEND_LINE, RGB(22, 163, 74), "raw" },
            { LEGEND_LINE, RGB(234, 88, 12), "EMA" },
            { LEGEND_DASHED, RGB(71, 85, 105), rss_limit_label }
        };

        int plot_top = 25;
        int plot_bottom = client.bottom - 78;
        int panel_height = (plot_bottom - plot_top) / 2;
        RECT panel = { 5, plot_top, client.right - 5, plot_top + panel_height };
        draw_plot(dc, panel, "CPU (%)", "%",
                  cpu, ema,
                  cpu_z_valid ? cpu_z : NULL,
                  cpu_z_valid ? cpu_outliers : NULL,
                  cpu_hit_markers, count, cpu_limit, true,
                  RGB(37, 99, 235), cpu_legend,
                  sizeof(cpu_legend) / sizeof(cpu_legend[0]), true);
        panel.top += panel_height;
        panel.bottom += panel_height;
        draw_plot(dc, panel, "RSS (MiB)", "MiB",
                  rss, rss_ema,
                  rss_z_valid ? rss_z : NULL,
                  rss_z_valid ? rss_outliers : NULL,
                  rss_hit_markers, count, rss_limit, true,
                  RGB(22, 163, 74), rss_legend,
                  sizeof(rss_legend) / sizeof(rss_legend[0]), true);
        draw_self_dashboard(dc, client, &state->last_live);
    }
    EndPaint(hwnd, &paint);
}

static LRESULT CALLBACK chart_wnd_proc(HWND hwnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    chart_state_t *state = (chart_state_t*)GetWindowLongPtrA(hwnd, GWLP_USERDATA);
    switch (msg) {
        case WM_NCCREATE: {
            chart_state_t *created = (chart_state_t*)calloc(1, sizeof(*created));
            if (!created) return FALSE;
            SetWindowLongPtrA(hwnd, GWLP_USERDATA, (LONG_PTR)created);
            return TRUE;
        }
        case WM_CRR_CHART_RESET:
            if (state) {
                free_benchmark_data(state);
                state->live_count = 0;
                state->live_next = 0;
                state->last_redraw_ms = 0;
                memset(&state->last_live, 0, sizeof(state->last_live));
                InvalidateRect(hwnd, NULL, TRUE);
            }
            return 0;
        case WM_CRR_CHART_ADD_SAMPLE:
            if (state && (const crr_chart_live_sample_t*)lParam) {
                const crr_chart_live_sample_t *sample =
                    (const crr_chart_live_sample_t*)lParam;
                state->live[state->live_next] = *sample;
                state->last_live = *sample;
                state->live_next = (state->live_next + 1) % CRR_CHART_LIVE_CAPACITY;
                if (state->live_count < CRR_CHART_LIVE_CAPACITY) state->live_count++;
                DWORD now = GetTickCount();
                if ((DWORD)(now - state->last_redraw_ms) >= 250) {
                    state->last_redraw_ms = now;
                    InvalidateRect(hwnd, NULL, FALSE);
                }
            }
            return 0;
        case WM_CRR_CHART_SET_RUNS:
            if (!state || !lParam) return FALSE;
            {
                const chart_runs_request_t *request =
                    (const chart_runs_request_t*)lParam;
                bool result = prepare_benchmark_data(state, request->runs, request->count,
                                                     request->wall_time_threshold_sec,
                                                     request->custom_threshold);
                if (result) InvalidateRect(hwnd, NULL, TRUE);
                return result ? TRUE : FALSE;
            }
        case WM_ERASEBKGND:
            return 1;
        case WM_PAINT:
            draw_chart(hwnd, state);
            return 0;
        case WM_NCDESTROY:
            if (state) {
                free_benchmark_data(state);
                free(state);
            }
            SetWindowLongPtrA(hwnd, GWLP_USERDATA, 0);
            return DefWindowProcA(hwnd, msg, wParam, lParam);
        default:
            return DefWindowProcA(hwnd, msg, wParam, lParam);
    }
}

bool crr_chart_register_class(HINSTANCE instance) {
    WNDCLASSEXA wc;
    memset(&wc, 0, sizeof(wc));
    wc.cbSize = sizeof(wc);
    wc.lpfnWndProc = chart_wnd_proc;
    wc.hInstance = instance;
    wc.hCursor = LoadCursor(NULL, IDC_ARROW);
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.lpszClassName = CRR_CHART_CLASS_NAME;
    if (RegisterClassExA(&wc)) return true;
    return GetLastError() == ERROR_CLASS_ALREADY_EXISTS;
}

HWND crr_chart_create(HWND parent, HINSTANCE instance, int control_id,
                      int x, int y, int width, int height) {
    return CreateWindowExA(WS_EX_CLIENTEDGE, CRR_CHART_CLASS_NAME, "",
                           WS_CHILD | WS_CLIPSIBLINGS | WS_CLIPCHILDREN,
                           x, y, width, height, parent,
                           (HMENU)(INT_PTR)control_id, instance, NULL);
}

void crr_chart_reset_live(HWND chart) {
    if (chart && IsWindow(chart)) SendMessageA(chart, WM_CRR_CHART_RESET, 0, 0);
}

bool crr_chart_add_live_sample(HWND chart, const crr_chart_live_sample_t *sample) {
    if (!chart || !IsWindow(chart) || !sample) return false;
    SendMessageA(chart, WM_CRR_CHART_ADD_SAMPLE, 0, (LPARAM)sample);
    return true;
}

void crr_chart_refresh(HWND chart) {
    if (!chart || !IsWindow(chart)) return;
    RedrawWindow(chart, NULL, NULL, RDW_INVALIDATE | RDW_UPDATENOW);
}

bool crr_chart_set_benchmark(HWND chart, const crr_metrics_t *runs, size_t count,
                             double wall_time_threshold_sec, bool custom_threshold) {
    if (!chart || !IsWindow(chart) || !runs || count < 2) return false;
    chart_runs_request_t request = {
        runs, count, wall_time_threshold_sec, custom_threshold
    };
    return SendMessageA(chart, WM_CRR_CHART_SET_RUNS, 0, (LPARAM)&request) != FALSE;
}

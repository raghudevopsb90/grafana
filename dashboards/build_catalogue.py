#!/usr/bin/env python3
"""Generate the catalogue application dashboard."""

from __future__ import annotations

import json
from pathlib import Path

DS = {"type": "prometheus", "uid": "prometheus"}
SEL = 'namespace="$namespace",job="catalogue"'
POD = 'namespace="$namespace",pod=~"catalogue-.*"'


def thresh(*steps):
    return {
        "mode": "absolute",
        "steps": [{"color": color, "value": value} for color, value in steps],
    }


def prom(expr, ref="A", instant=True, legend=None, fmt=None):
    target = {
        "datasource": DS,
        "editorMode": "code",
        "expr": expr,
        "instant": instant,
        "range": not instant,
        "refId": ref,
    }
    if legend is not None:
        target["legendFormat"] = legend
    target["format"] = fmt or "time_series"
    return target


def stat(pid, title, expr, x, y, w=4, h=4, unit="short", thresholds=None, decimals=None, description=""):
    defaults = {
        "color": {"mode": "thresholds"},
        "thresholds": thresholds or thresh(("green", None), ("red", 1)),
        "unit": unit,
        "mappings": [],
    }
    if decimals is not None:
        defaults["decimals"] = decimals
    return {
        "id": pid,
        "type": "stat",
        "title": title,
        "description": description,
        "datasource": DS,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "targets": [prom(expr, instant=True)],
        "fieldConfig": {"defaults": defaults, "overrides": []},
        "options": {
            "colorMode": "background",
            "graphMode": "area",
            "justifyMode": "auto",
            "orientation": "auto",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "textMode": "auto",
            "wideLayout": True,
        },
    }


def timeseries(pid, title, targets, x, y, w=12, h=8, unit="short", description=""):
    return {
        "id": pid,
        "type": "timeseries",
        "title": title,
        "description": description,
        "datasource": DS,
        "gridPos": {"h": h, "w": w, "x": x, "y": y},
        "targets": targets,
        "fieldConfig": {
            "defaults": {
                "color": {"mode": "palette-classic"},
                "custom": {
                    "drawStyle": "line",
                    "fillOpacity": 15,
                    "lineWidth": 2,
                    "showPoints": "never",
                    "spanNulls": True,
                },
                "unit": unit,
            },
            "overrides": [],
        },
        "options": {
            "legend": {
                "calcs": ["lastNotNull", "max"],
                "displayMode": "table",
                "placement": "bottom",
                "showLegend": True,
            },
            "tooltip": {"mode": "multi", "sort": "desc"},
        },
    }


def row(pid, title, y):
    return {
        "id": pid,
        "type": "row",
        "title": title,
        "collapsed": False,
        "gridPos": {"h": 1, "w": 24, "x": 0, "y": y},
        "panels": [],
    }


def build():
    panels = []
    pid = 1

    panels.append(
        {
            "id": pid,
            "type": "text",
            "title": "",
            "gridPos": {"h": 3, "w": 24, "x": 0, "y": 0},
            "options": {
                "mode": "markdown",
                "content": (
                    "**Catalogue application health.** Metrics come from the catalogue ServiceMonitor "
                    "(`/metrics` on port 8002). `/health` and `/metrics` are excluded from HTTP counters. "
                    "Red panels are scrape failures, 5xx responses, or pods that are not ready."
                ),
            },
        }
    )
    pid += 1

    panels.append(row(pid, "Health at a glance", 3))
    pid += 1
    panels.append(
        stat(
            pid,
            "Scrape targets up",
            f'sum(up{{{SEL}}}) or vector(0)',
            0,
            4,
            thresholds=thresh(("red", None), ("green", 1)),
            description="Catalogue ServiceMonitor targets Prometheus can scrape.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Targets down",
            f'count(up{{{SEL}}} == 0) or vector(0)',
            4,
            4,
            thresholds=thresh(("green", None), ("red", 1)),
            description="Catalogue targets that failed the last scrape.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Request rate",
            f'sum(rate(http_requests_total{{{SEL}}}[5m])) or vector(0)',
            8,
            4,
            unit="reqps",
            decimals=2,
            thresholds=thresh(("blue", None)),
            description="Catalogue HTTP requests per second, excluding probes and scrapes.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Error rate",
            (
                f'(sum(rate(http_requests_total{{{SEL},status=~"5.."}}[5m])) or vector(0))'
                f' / (sum(rate(http_requests_total{{{SEL}}}[5m])) > 0)'
            ),
            12,
            4,
            unit="percentunit",
            decimals=2,
            thresholds=thresh(("green", None), ("orange", 0.01), ("red", 0.05)),
            description="Share of catalogue requests that returned 5xx.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "p95 latency",
            (
                f'histogram_quantile(0.95, sum by (le) '
                f'(rate(http_request_duration_seconds_bucket{{{SEL}}}[5m])))'
            ),
            16,
            4,
            unit="s",
            decimals=3,
            thresholds=thresh(("green", None), ("orange", 0.5), ("red", 1)),
            description="95th percentile catalogue request latency.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Pods not ready",
            (
                f'count(kube_pod_info{{{POD}}} unless on(namespace,pod) '
                f'(kube_pod_status_ready{{{POD},condition="true"}} == 1)) or vector(0)'
            ),
            20,
            4,
            thresholds=thresh(("green", None), ("red", 1)),
            description="Catalogue pods that exist but are not Ready.",
        )
    )
    pid += 1

    panels.append(row(pid, "Traffic and errors", 8))
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Request rate by route",
            [
                prom(
                    f'sum by (route) (rate(http_requests_total{{{SEL}}}[5m]))',
                    instant=False,
                    legend="{{route}}",
                )
            ],
            0,
            9,
            unit="reqps",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Request rate by status",
            [
                prom(
                    f'sum by (status) (rate(http_requests_total{{{SEL}}}[5m]))',
                    instant=False,
                    legend="{{status}}",
                )
            ],
            12,
            9,
            unit="reqps",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "5xx rate by route",
            [
                prom(
                    f'sum by (route) (rate(http_requests_total{{{SEL},status=~"5.."}}[5m]))',
                    instant=False,
                    legend="{{route}}",
                )
            ],
            0,
            17,
            unit="reqps",
            description="Any sustained 5xx traffic is an anomaly.",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "4xx rate by route",
            [
                prom(
                    f'sum by (route) (rate(http_requests_total{{{SEL},status=~"4.."}}[5m]))',
                    instant=False,
                    legend="{{route}}",
                )
            ],
            12,
            17,
            unit="reqps",
        )
    )
    pid += 1

    panels.append(row(pid, "Latency", 25))
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Latency percentiles",
            [
                prom(
                    f'histogram_quantile(0.50, sum by (le) (rate(http_request_duration_seconds_bucket{{{SEL}}}[5m])))',
                    ref="A",
                    instant=False,
                    legend="p50",
                ),
                prom(
                    f'histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{{{SEL}}}[5m])))',
                    ref="B",
                    instant=False,
                    legend="p95",
                ),
                prom(
                    f'histogram_quantile(0.99, sum by (le) (rate(http_request_duration_seconds_bucket{{{SEL}}}[5m])))',
                    ref="C",
                    instant=False,
                    legend="p99",
                ),
            ],
            0,
            26,
            unit="s",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "p95 latency by route",
            [
                prom(
                    f'histogram_quantile(0.95, sum by (le, route) (rate(http_request_duration_seconds_bucket{{{SEL}}}[5m])))',
                    instant=False,
                    legend="{{route}}",
                )
            ],
            12,
            26,
            unit="s",
        )
    )
    pid += 1

    route_table = {
        "id": pid,
        "type": "table",
        "title": "Routes right now",
        "description": "Current request rate, error rate, and p95 latency for each catalogue route.",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 24, "x": 0, "y": 34},
        "targets": [
            prom(
                f'sum by (route) (rate(http_requests_total{{{SEL}}}[5m]))',
                ref="A",
                instant=True,
                fmt="table",
            ),
            prom(
                f'sum by (route) (rate(http_requests_total{{{SEL},status=~"5.."}}[5m]))',
                ref="B",
                instant=True,
                fmt="table",
            ),
            prom(
                f'histogram_quantile(0.95, sum by (le, route) (rate(http_request_duration_seconds_bucket{{{SEL}}}[5m])))',
                ref="C",
                instant=True,
                fmt="table",
            ),
        ],
        "transformations": [
            {"id": "joinByField", "options": {"byField": "route", "mode": "outer"}},
            {
                "id": "organize",
                "options": {
                    "excludeByName": {
                        "Time": True,
                        "Time 1": True,
                        "Time 2": True,
                        "Time 3": True,
                    },
                    "renameByName": {
                        "route": "Route",
                        "Value #A": "Requests / s",
                        "Value #B": "5xx / s",
                        "Value #C": "p95 latency",
                    },
                    "indexByName": {
                        "route": 0,
                        "Value #A": 1,
                        "Value #B": 2,
                        "Value #C": 3,
                    },
                },
            },
            {"id": "sortBy", "options": {"sort": [{"field": "Requests / s", "desc": True}]}},
        ],
        "fieldConfig": {
            "defaults": {"custom": {"align": "auto", "filterable": True}},
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "Requests / s"},
                    "properties": [{"id": "unit", "value": "reqps"}, {"id": "decimals", "value": 3}],
                },
                {
                    "matcher": {"id": "byName", "options": "5xx / s"},
                    "properties": [
                        {"id": "unit", "value": "reqps"},
                        {"id": "decimals", "value": 3},
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {"id": "thresholds", "value": thresh(("green", None), ("red", 0.001))},
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "p95 latency"},
                    "properties": [
                        {"id": "unit", "value": "s"},
                        {"id": "decimals", "value": 3},
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "thresholds",
                            "value": thresh(("green", None), ("orange", 0.5), ("red", 1)),
                        },
                    ],
                },
            ],
        },
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
    }
    panels.append(route_table)
    pid += 1

    panels.append(row(pid, "Runtime and pods", 42))
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Goroutines",
            [prom(f'go_goroutines{{{SEL}}}', instant=False, legend="{{pod}}")],
            0,
            43,
            w=8,
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Heap in use",
            [prom(f'go_memstats_heap_inuse_bytes{{{SEL}}}', instant=False, legend="{{pod}}")],
            8,
            43,
            w=8,
            unit="bytes",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "GC pause rate",
            [
                prom(
                    f'rate(go_gc_duration_seconds_sum{{{SEL}}}[5m])',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            16,
            43,
            w=8,
            unit="s",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "CPU usage by catalogue pod",
            [
                prom(
                    f'sum by (pod) (rate(container_cpu_usage_seconds_total{{{POD},container!="",container!="POD"}}[5m]))',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            0,
            51,
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Memory working set by catalogue pod",
            [
                prom(
                    f'sum by (pod) (container_memory_working_set_bytes{{{POD},container!="",container!="POD"}})',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            12,
            51,
            unit="bytes",
        )
    )
    pid += 1

    timeline = {
        "id": pid,
        "type": "state-timeline",
        "title": "Catalogue scrape and pod readiness",
        "description": "Top series are scrape targets. Bottom series are pod Ready state.",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 24, "x": 0, "y": 59},
        "targets": [
            prom(f'up{{{SEL}}}', ref="A", instant=False, legend="scrape {{pod}}"),
            prom(
                f'kube_pod_status_ready{{{POD},condition="true"}}',
                ref="B",
                instant=False,
                legend="ready {{pod}}",
            ),
        ],
        "fieldConfig": {
            "defaults": {
                "custom": {"fillOpacity": 80, "lineWidth": 0},
                "mappings": [
                    {"type": "value", "options": {"0": {"text": "Down / not ready", "color": "red"}}},
                    {"type": "value", "options": {"1": {"text": "Up / ready", "color": "green"}}},
                ],
                "thresholds": thresh(("red", None), ("green", 1)),
                "color": {"mode": "thresholds"},
            },
            "overrides": [],
        },
        "options": {
            "mergeValues": True,
            "showValue": "never",
            "alignValue": "left",
            "rowHeight": 0.9,
            "legend": {"displayMode": "list", "placement": "bottom", "showLegend": True},
            "tooltip": {"mode": "single"},
        },
    }
    panels.append(timeline)

    return {
        "uid": "roboshop-catalogue",
        "title": "Roboshop / Catalogue",
        "description": "Application metrics for the catalogue service scraped by its ServiceMonitor.",
        "tags": ["roboshop", "catalogue", "application"],
        "timezone": "browser",
        "editable": True,
        "graphTooltip": 1,
        "schemaVersion": 42,
        "refresh": "30s",
        "time": {"from": "now-1h", "to": "now"},
        "timepicker": {
            "refresh_intervals": ["10s", "30s", "1m", "5m", "15m", "30m", "1h"]
        },
        "fiscalYearStartMonth": 0,
        "liveNow": False,
        "preload": False,
        "annotations": {
            "list": [
                {
                    "builtIn": 1,
                    "datasource": {"type": "grafana", "uid": "-- Grafana --"},
                    "enable": True,
                    "hide": True,
                    "iconColor": "rgba(0, 211, 255, 1)",
                    "name": "Annotations & Alerts",
                    "type": "dashboard",
                }
            ]
        },
        "templating": {
            "list": [
                {
                    "name": "namespace",
                    "label": "Namespace",
                    "type": "query",
                    "datasource": DS,
                    "definition": 'label_values(up{job="catalogue"}, namespace)',
                    "query": {
                        "qryType": 1,
                        "query": 'label_values(up{job="catalogue"}, namespace)',
                        "refId": "PrometheusVariableQueryEditor-VariableQuery",
                    },
                    "current": {"selected": True, "text": "roboshop", "value": "roboshop"},
                    "includeAll": False,
                    "multi": False,
                    "refresh": 2,
                    "sort": 1,
                    "hide": 0,
                }
            ]
        },
        "panels": panels,
    }


def main():
    out = Path(__file__).with_name("catalogue.json")
    dashboard = build()
    out.write_text(json.dumps(dashboard, indent=2) + "\n")
    print(f"wrote {out} ({len(dashboard['panels'])} panels)")


if __name__ == "__main__":
    main()

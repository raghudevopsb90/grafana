#!/usr/bin/env python3
"""Generate the Roboshop namespace overview dashboard."""

from __future__ import annotations

import json
from pathlib import Path

DS = {"type": "prometheus", "uid": "prometheus"}
NS = 'namespace="$namespace"'
POD = f'{NS},pod=~"$workload-.*"'
WL = 'namespace="$namespace",deployment=~"$workload"'
STS = 'namespace="$namespace",statefulset=~"$workload"'

EXPECTED_SERVICES = [
    "frontend",
    "user",
    "catalogue",
    "cart",
    "shipping",
    "payment",
    "ratings",
    "orders",
    "notification",
    "mysql",
    "mongodb",
    "redis",
    "rabbitmq",
]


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
    if fmt:
        target["format"] = fmt
    else:
        target["format"] = "time_series"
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


def timeseries(pid, title, targets, x, y, w=12, h=8, unit="short", description="", fill=15):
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
                    "fillOpacity": fill,
                    "lineWidth": 2,
                    "showPoints": "never",
                    "spanNulls": True,
                    "thresholdsStyle": {"mode": "off"},
                },
                "unit": unit,
                "thresholds": thresh(("green", None)),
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


JUNK_FIELDS = {
    "Time": True,
    "Time 1": True,
    "Time 2": True,
    "Time 3": True,
    "Time 4": True,
    "Time 5": True,
    "Time 6": True,
    "Time 7": True,
    "Time 8": True,
    "__name__": True,
    "__name__ 1": True,
    "__name__ 2": True,
    "__name__ 3": True,
    "__name__ 4": True,
    "condition": True,
    "container": True,
    "container 1": True,
    "container 2": True,
    "container 3": True,
    "container 4": True,
    "container_id": True,
    "endpoint": True,
    "instance": True,
    "job": True,
    "metrics_path": True,
    "namespace": True,
    "service": True,
    "uid": True,
    "created_by_kind": True,
    "created_by_name": True,
    "host_ip": True,
    "host_network": True,
    "pod_ip": True,
    "priority_class": True,
    "reason": True,
    "reason 1": True,
    "deployment": True,
    "statefulset": True,
}


def expected_services_expr():
    parts = [
        f'label_replace(vector(0), "service", "{name}", "", "")'
        for name in EXPECTED_SERVICES
    ]
    return "\nor\n".join(parts)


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
                    "**Roboshop namespace health.** Red and orange panels are anomalies: pods that are not ready, "
                    "CrashLoopBackOff / ImagePullBackOff, restarts, unavailable replicas, and memory near the limit. "
                    "The service map lists the standard Roboshop apps and datastores; **Not deployed** means that "
                    "workload is not in the namespace yet. Metrics come from kube-state-metrics and cAdvisor."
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
            "Pods",
            f'count(kube_pod_info{{{POD}}}) or vector(0)',
            0,
            4,
            thresholds=thresh(("blue", None)),
            description="Pods currently in the selected namespace and workload.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Ready pods",
            f'sum(kube_pod_status_ready{{{POD},condition="true"}}) or vector(0)',
            4,
            4,
            thresholds=thresh(("red", None), ("green", 1)),
            description="Pods whose Ready condition is true.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Not ready",
            (
                f'count(kube_pod_info{{{POD}}} unless on(namespace,pod) '
                f'(kube_pod_status_ready{{{POD},condition="true"}} == 1)) or vector(0)'
            ),
            8,
            4,
            thresholds=thresh(("green", None), ("red", 1)),
            description="Pods that exist but are not Ready. Any value above 0 is an anomaly.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Waiting / crash",
            f'count(kube_pod_container_status_waiting_reason{{{POD}}} == 1) or vector(0)',
            12,
            4,
            thresholds=thresh(("green", None), ("red", 1)),
            description="Containers stuck in CrashLoopBackOff, ImagePullBackOff, or another waiting reason.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Restarts (1h)",
            f'round(sum(increase(kube_pod_container_status_restarts_total{{{POD}}}[1h])) or vector(0))',
            16,
            4,
            decimals=0,
            thresholds=thresh(("green", None), ("orange", 1), ("red", 5)),
            description="Container restarts in the last hour.",
        )
    )
    pid += 1
    panels.append(
        stat(
            pid,
            "Unavailable replicas",
            (
                f'(sum(kube_deployment_status_replicas_unavailable{{{WL}}}) or vector(0))'
                f' + (sum(kube_statefulset_status_replicas_ready{{{STS}}} < bool '
                f'kube_statefulset_replicas{{{STS}}}) or vector(0))'
            ),
            20,
            4,
            thresholds=thresh(("green", None), ("red", 1)),
            description="Deployment replicas that are not available, plus StatefulSets below desired replicas.",
        )
    )
    pid += 1

    panels.append(row(pid, "Anomalies", 8))
    pid += 1

    anomaly_table = {
        "id": pid,
        "type": "table",
        "title": "Pods that need attention",
        "description": "Only pods that are not ready, waiting, restarting, or recently terminated with an error.",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 24, "x": 0, "y": 9},
        "targets": [
            prom(
                f'''label_replace(
  kube_pod_info{{{POD}}} unless on(namespace,pod) (kube_pod_status_ready{{{POD},condition="true"}} == 1),
  "workload", "$1", "created_by_name", "(.+)-[^-]+"
)''',
                ref="A",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_pod_container_status_waiting_reason{{{POD}}} == 1, "waiting_reason", "$1", "reason", "(.*)")',
                ref="B",
                instant=True,
                fmt="table",
            ),
            prom(
                f'kube_pod_container_status_restarts_total{{{POD}}} > 0',
                ref="C",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_pod_container_status_last_terminated_reason{{{POD}}} == 1, "terminated_reason", "$1", "reason", "(.*)")',
                ref="D",
                instant=True,
                fmt="table",
            ),
        ],
        "transformations": [
            {"id": "joinByField", "options": {"byField": "pod", "mode": "outer"}},
            {
                "id": "organize",
                "options": {
                    "excludeByName": {
                        **JUNK_FIELDS,
                        "Value #D": True,
                    },
                    "renameByName": {
                        "pod": "Pod",
                        "workload": "Service",
                        "node": "Node",
                        "waiting_reason": "Waiting reason",
                        "terminated_reason": "Last terminate reason",
                        "Value #A": "Status",
                        "Value #B": "Waiting",
                        "Value #C": "Restarts",
                    },
                },
            },
            {
                "id": "sortBy",
                "options": {"fields": {}, "sort": [{"field": "Pod", "desc": False}]},
            },
        ],
        "fieldConfig": {
            "defaults": {
                "custom": {"align": "auto", "filterable": True, "inspect": False},
                "mappings": [],
                "thresholds": thresh(("green", None), ("red", 1)),
            },
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "Status"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "value",
                                    "options": {"1": {"text": "Not ready", "color": "red"}},
                                }
                            ],
                        },
                        {"id": "thresholds", "value": thresh(("red", None))},
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Waiting"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {"id": "thresholds", "value": thresh(("green", None), ("red", 1))},
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Restarts"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "thresholds",
                            "value": thresh(("green", None), ("orange", 1), ("red", 5)),
                        },
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Waiting reason"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-text"}},
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "regex",
                                    "options": {
                                        "pattern": "CrashLoopBackOff|ImagePullBackOff|ErrImagePull|CreateContainerConfigError|CreateContainerError|InvalidImageName",
                                        "result": {"color": "red", "index": 0, "text": None},
                                    },
                                }
                            ],
                        },
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Last terminate reason"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-text"}},
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "regex",
                                    "options": {
                                        "pattern": ".+",
                                        "result": {"color": "red", "index": 0},
                                    },
                                }
                            ],
                        },
                    ],
                },
            ],
        },
        "options": {
            "showHeader": True,
            "cellHeight": "sm",
            "footer": {"show": False, "reducer": ["sum"], "fields": ""},
        },
    }
    panels.append(anomaly_table)
    pid += 1

    panels.append(row(pid, "All running pods and services", 17))
    pid += 1

    pod_table = {
        "id": pid,
        "type": "table",
        "title": "Every pod in the namespace",
        "description": "Ready=0, restarts, waiting reasons, and memory above 85% of the limit are highlighted.",
        "datasource": DS,
        "gridPos": {"h": 10, "w": 24, "x": 0, "y": 18},
        "targets": [
            prom(
                f'label_replace(kube_pod_info{{{POD}}}, "workload", "$1", "created_by_name", "(.+)-[^-]+")',
                ref="A",
                instant=True,
                fmt="table",
            ),
            prom(
                (
                    f'(kube_pod_status_ready{{{POD},condition="true"}}) '
                    f'or on(pod) (sum by (pod) (kube_pod_info{{{POD}}}) * 0)'
                ),
                ref="B",
                instant=True,
                fmt="table",
            ),
            prom(
                f'kube_pod_status_phase{{{POD}}} == 1',
                ref="C",
                instant=True,
                fmt="table",
            ),
            prom(
                f'sum by (pod) (kube_pod_container_status_restarts_total{{{POD}}})',
                ref="D",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_pod_container_status_waiting_reason{{{POD}}} == 1, "waiting_reason", "$1", "reason", "(.*)")',
                ref="E",
                instant=True,
                fmt="table",
            ),
            prom(
                f'sum by (pod) (rate(container_cpu_usage_seconds_total{{{POD},container!="",container!="POD"}}[5m]))',
                ref="F",
                instant=True,
                fmt="table",
            ),
            prom(
                f'sum by (pod) (container_memory_working_set_bytes{{{POD},container!="",container!="POD"}})',
                ref="G",
                instant=True,
                fmt="table",
            ),
            prom(
                (
                    f'sum by (pod) (container_memory_working_set_bytes{{{POD},container!="",container!="POD"}}) '
                    f'/ on(pod) group_left sum by (pod) (kube_pod_container_resource_limits{{{POD},resource="memory"}})'
                ),
                ref="H",
                instant=True,
                fmt="table",
            ),
        ],
        "transformations": [
            {"id": "joinByField", "options": {"byField": "pod", "mode": "outer"}},
            {
                "id": "organize",
                "options": {
                    "excludeByName": {
                        **JUNK_FIELDS,
                        "Value #A": True,
                        "Value #C": True,
                        "Value #E": True,
                    },
                    "indexByName": {
                        "workload": 0,
                        "pod": 1,
                        "Value #B": 2,
                        "phase": 3,
                        "Value #D": 4,
                        "waiting_reason": 5,
                        "Value #F": 6,
                        "Value #G": 7,
                        "Value #H": 8,
                        "node": 9,
                    },
                    "renameByName": {
                        "workload": "Service",
                        "pod": "Pod",
                        "Value #B": "Ready",
                        "phase": "Phase",
                        "Value #D": "Restarts",
                        "waiting_reason": "Waiting reason",
                        "Value #F": "CPU",
                        "Value #G": "Memory",
                        "Value #H": "Memory / limit",
                        "node": "Node",
                    },
                },
            },
            {"id": "sortBy", "options": {"sort": [{"field": "Service", "desc": False}]}},
        ],
        "fieldConfig": {
            "defaults": {
                "custom": {"align": "auto", "filterable": True},
                "mappings": [],
            },
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "Ready"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "mappings",
                            "value": [
                                {"type": "value", "options": {"0": {"text": "No", "color": "red"}}},
                                {"type": "value", "options": {"1": {"text": "Yes", "color": "green"}}},
                            ],
                        },
                        {"id": "thresholds", "value": thresh(("red", None), ("green", 1))},
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Restarts"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "thresholds",
                            "value": thresh(("green", None), ("orange", 1), ("red", 5)),
                        },
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Waiting reason"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "regex",
                                    "options": {
                                        "pattern": ".+",
                                        "result": {"color": "red", "index": 0},
                                    },
                                }
                            ],
                        },
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "CPU"},
                    "properties": [{"id": "unit", "value": "short"}, {"id": "decimals", "value": 3}],
                },
                {
                    "matcher": {"id": "byName", "options": "Memory"},
                    "properties": [{"id": "unit", "value": "bytes"}],
                },
                {
                    "matcher": {"id": "byName", "options": "Memory / limit"},
                    "properties": [
                        {"id": "unit", "value": "percentunit"},
                        {"id": "custom.cellOptions", "value": {"type": "gauge", "mode": "gradient"}},
                        {
                            "id": "thresholds",
                            "value": thresh(("green", None), ("orange", 0.7), ("red", 0.85)),
                        },
                        {"id": "max", "value": 1},
                        {"id": "min", "value": 0},
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Phase"},
                    "properties": [
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "value",
                                    "options": {
                                        "Running": {"color": "green", "text": "Running"},
                                        "Pending": {"color": "orange", "text": "Pending"},
                                        "Failed": {"color": "red", "text": "Failed"},
                                        "Unknown": {"color": "red", "text": "Unknown"},
                                        "Succeeded": {"color": "blue", "text": "Succeeded"},
                                    },
                                }
                            ],
                        },
                        {"id": "custom.cellOptions", "value": {"type": "color-text"}},
                    ],
                },
            ],
        },
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
    }
    panels.append(pod_table)
    pid += 1

    service_table = {
        "id": pid,
        "type": "table",
        "title": "Workloads",
        "description": "Deployments and StatefulSets. Unavailable replicas above 0 are highlighted.",
        "datasource": DS,
        "gridPos": {"h": 9, "w": 14, "x": 0, "y": 28},
        "targets": [
            prom(
                f'label_replace(kube_deployment_spec_replicas{{{WL}}}, "workload", "$1", "deployment", "(.*)")',
                ref="A",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_deployment_status_replicas_available{{{WL}}}, "workload", "$1", "deployment", "(.*)")',
                ref="B",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_deployment_status_replicas_unavailable{{{WL}}}, "workload", "$1", "deployment", "(.*)")',
                ref="C",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_statefulset_replicas{{{STS}}}, "workload", "$1", "statefulset", "(.*)")',
                ref="D",
                instant=True,
                fmt="table",
            ),
            prom(
                f'label_replace(kube_statefulset_status_replicas_ready{{{STS}}}, "workload", "$1", "statefulset", "(.*)")',
                ref="E",
                instant=True,
                fmt="table",
            ),
        ],
        "transformations": [
            {"id": "joinByField", "options": {"byField": "workload", "mode": "outer"}},
            {
                "id": "organize",
                "options": {
                    "excludeByName": {
                        **JUNK_FIELDS,
                        "pod": True,
                    },
                    "renameByName": {
                        "workload": "Service",
                        "Value #A": "Desired",
                        "Value #B": "Available",
                        "Value #C": "Unavailable",
                        "Value #D": "STS desired",
                        "Value #E": "STS ready",
                    },
                    "indexByName": {
                        "workload": 0,
                        "Value #A": 1,
                        "Value #B": 2,
                        "Value #C": 3,
                        "Value #D": 4,
                        "Value #E": 5,
                    },
                },
            },
            {"id": "sortBy", "options": {"sort": [{"field": "Service", "desc": False}]}},
        ],
        "fieldConfig": {
            "defaults": {"custom": {"align": "auto", "filterable": True}},
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "Unavailable"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {"id": "thresholds", "value": thresh(("green", None), ("red", 1))},
                    ],
                },
                {
                    "matcher": {"id": "byName", "options": "Available"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {"id": "thresholds", "value": thresh(("red", None), ("green", 1))},
                    ],
                },
            ],
        },
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
    }
    panels.append(service_table)
    pid += 1

    expected_table = {
        "id": pid,
        "type": "table",
        "title": "Roboshop service map",
        "description": "Standard Roboshop apps and datastores. Missing workloads show as Not deployed.",
        "datasource": DS,
        "gridPos": {"h": 9, "w": 10, "x": 14, "y": 28},
        "targets": [
            prom(expected_services_expr(), ref="A", instant=True, fmt="table"),
            prom(
                (
                    f'label_replace(kube_deployment_status_replicas_available{{{NS}}}, "service", "$1", "deployment", "(.*)") '
                    f'or label_replace(kube_statefulset_status_replicas_ready{{{NS}}}, "service", "$1", "statefulset", "(.*)")'
                ),
                ref="B",
                instant=True,
                fmt="table",
            ),
        ],
        "transformations": [
            {"id": "joinByField", "options": {"byField": "service", "mode": "outer"}},
            {
                "id": "filterByValue",
                "options": {
                    "filters": [
                        {
                            "fieldName": "service",
                            "config": {
                                "id": "regex",
                                "options": {
                                    "value": "^(frontend|user|catalogue|cart|shipping|payment|ratings|orders|notification|mysql|mongodb|redis|rabbitmq)$"
                                },
                            },
                        }
                    ],
                    "type": "include",
                    "match": "any",
                },
            },
            {
                "id": "organize",
                "options": {
                    "excludeByName": {
                        **{k: v for k, v in JUNK_FIELDS.items() if k != "service"},
                        "Value #A": True,
                        "pod": True,
                    },
                    "renameByName": {"service": "Service", "Value #B": "Ready replicas"},
                    "indexByName": {"service": 0, "Value #B": 1},
                },
            },
            {"id": "sortBy", "options": {"sort": [{"field": "Service", "desc": False}]}},
        ],
        "fieldConfig": {
            "defaults": {"custom": {"align": "auto", "filterable": True}},
            "overrides": [
                {
                    "matcher": {"id": "byName", "options": "Ready replicas"},
                    "properties": [
                        {"id": "custom.cellOptions", "value": {"type": "color-background"}},
                        {
                            "id": "mappings",
                            "value": [
                                {
                                    "type": "special",
                                    "options": {
                                        "match": "null+nan",
                                        "result": {"text": "Not deployed", "color": "orange"},
                                    },
                                }
                            ],
                        },
                        {"id": "thresholds", "value": thresh(("red", None), ("green", 1))},
                    ],
                }
            ],
        },
        "options": {"showHeader": True, "cellHeight": "sm", "footer": {"show": False}},
    }
    panels.append(expected_table)
    pid += 1

    panels.append(row(pid, "Resources and traffic", 37))
    pid += 1

    panels.append(
        timeseries(
            pid,
            "CPU usage by pod",
            [
                prom(
                    f'sum by (pod) (rate(container_cpu_usage_seconds_total{{{POD},container!="",container!="POD"}}[5m]))',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            0,
            38,
            unit="short",
            description="CPU cores used by each pod.",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Memory working set by pod",
            [
                prom(
                    f'sum by (pod) (container_memory_working_set_bytes{{{POD},container!="",container!="POD"}})',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            12,
            38,
            unit="bytes",
            description="Memory working set for each pod.",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Network receive",
            [
                prom(
                    f'sum by (pod) (rate(container_network_receive_bytes_total{{{POD}}}[5m]))',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            0,
            46,
            unit="Bps",
        )
    )
    pid += 1
    panels.append(
        timeseries(
            pid,
            "Network transmit",
            [
                prom(
                    f'sum by (pod) (rate(container_network_transmit_bytes_total{{{POD}}}[5m]))',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            12,
            46,
            unit="Bps",
        )
    )
    pid += 1

    mem_bar = {
        "id": pid,
        "type": "bargauge",
        "title": "Memory vs limit",
        "description": "Orange above 70%, red above 85% of the memory limit.",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 12, "x": 0, "y": 54},
        "targets": [
            prom(
                (
                    f'sum by (pod) (container_memory_working_set_bytes{{{POD},container!="",container!="POD"}}) '
                    f'/ on(pod) group_left sum by (pod) (kube_pod_container_resource_limits{{{POD},resource="memory"}})'
                ),
                instant=True,
                legend="{{pod}}",
            )
        ],
        "fieldConfig": {
            "defaults": {
                "unit": "percentunit",
                "min": 0,
                "max": 1,
                "thresholds": thresh(("green", None), ("orange", 0.7), ("red", 0.85)),
                "color": {"mode": "thresholds"},
            },
            "overrides": [],
        },
        "options": {
            "displayMode": "gradient",
            "orientation": "horizontal",
            "reduceOptions": {"calcs": ["lastNotNull"], "fields": "", "values": False},
            "showUnfilled": True,
            "valueMode": "color",
        },
    }
    panels.append(mem_bar)
    pid += 1

    panels.append(
        timeseries(
            pid,
            "Container restarts",
            [
                prom(
                    f'sum by (pod) (increase(kube_pod_container_status_restarts_total{{{POD}}}[15m]))',
                    instant=False,
                    legend="{{pod}}",
                )
            ],
            12,
            54,
            unit="short",
            description="Restart increases over 15-minute windows. Any sustained rise is an anomaly.",
            fill=25,
        )
    )
    pid += 1

    panels.append(row(pid, "Readiness over time", 62))
    pid += 1

    timeline = {
        "id": pid,
        "type": "state-timeline",
        "title": "Pod ready state",
        "description": "Green is Ready, red is Not ready.",
        "datasource": DS,
        "gridPos": {"h": 8, "w": 24, "x": 0, "y": 63},
        "targets": [
            prom(
                f'kube_pod_status_ready{{{POD},condition="true"}}',
                instant=False,
                legend="{{pod}}",
            )
        ],
        "fieldConfig": {
            "defaults": {
                "custom": {"fillOpacity": 80, "lineWidth": 0},
                "mappings": [
                    {"type": "value", "options": {"0": {"text": "Not ready", "color": "red"}}},
                    {"type": "value", "options": {"1": {"text": "Ready", "color": "green"}}},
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

    dashboard = {
        "uid": "roboshop-overview",
        "title": "Roboshop / Namespace Overview",
        "description": "Health, anomalies, and resource usage for every Roboshop microservice and datastore pod.",
        "tags": ["roboshop", "kubernetes", "eks"],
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
                    "definition": "label_values(kube_pod_info, namespace)",
                    "query": {
                        "qryType": 1,
                        "query": "label_values(kube_pod_info, namespace)",
                        "refId": "PrometheusVariableQueryEditor-VariableQuery",
                    },
                    "current": {"selected": True, "text": "roboshop", "value": "roboshop"},
                    "includeAll": False,
                    "multi": False,
                    "refresh": 2,
                    "sort": 1,
                    "hide": 0,
                },
                {
                    "name": "workload",
                    "label": "Service",
                    "type": "query",
                    "datasource": DS,
                    "definition": 'label_values(kube_deployment_spec_replicas{namespace="$namespace"}, deployment)',
                    "query": {
                        "qryType": 1,
                        "query": 'label_values(kube_deployment_spec_replicas{namespace="$namespace"}, deployment)',
                        "refId": "PrometheusVariableQueryEditor-VariableQuery",
                    },
                    "regex": "",
                    "current": {"selected": True, "text": "All", "value": "$__all"},
                    "includeAll": True,
                    "allValue": ".*",
                    "multi": False,
                    "refresh": 2,
                    "sort": 1,
                    "hide": 0,
                },
            ]
        },
        "panels": panels,
    }
    return dashboard


def main():
    out = Path(__file__).with_name("roboshop-overview.json")
    dashboard = build()
    out.write_text(json.dumps(dashboard, indent=2) + "\n")
    print(f"wrote {out} ({len(dashboard['panels'])} panels)")


if __name__ == "__main__":
    main()

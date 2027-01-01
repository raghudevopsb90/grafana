#!/usr/bin/env bash
# Deploy the Roboshop Grafana dashboard.
#
# Usage:
#   ./deploy-dashboard.sh
#
# Reads the Grafana LoadBalancer URL and admin password from the cluster:
#   kubectl get svc -n monitoring kube-prometheus-stack-grafana
#   kubectl get secret -n monitoring kube-prometheus-stack-grafana
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DASHBOARD_DIR="${DASHBOARD_DIR:-$ROOT/dashboards}"
FOLDER_UID="${FOLDER_UID:-roboshop}"
FOLDER_TITLE="${FOLDER_TITLE:-Roboshop}"
MONITORING_NAMESPACE="${MONITORING_NAMESPACE:-monitoring}"
GRAFANA_SERVICE="${GRAFANA_SERVICE:-kube-prometheus-stack-grafana}"
GRAFANA_SECRET="${GRAFANA_SECRET:-kube-prometheus-stack-grafana}"
GRAFANA_USER="${GRAFANA_USER:-admin}"

usage() {
  cat <<'EOF'
Deploy the Roboshop dashboard to Grafana.

Usage:
  ./deploy-dashboard.sh

The script looks up the Grafana endpoint and admin password from the
monitoring namespace with kubectl, then imports every dashboard JSON
file in the dashboards directory.
EOF
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "error: '$1' is required" >&2
    exit 1
  }
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

if [[ $# -ne 0 ]]; then
  echo "error: this script takes no arguments" >&2
  usage >&2
  exit 1
fi

need_cmd curl
need_cmd python3
need_cmd kubectl
need_cmd base64

shopt -s nullglob
DASHBOARD_FILES=("$DASHBOARD_DIR"/*.json)
if [[ ${#DASHBOARD_FILES[@]} -eq 0 ]]; then
  echo "error: no dashboard JSON files found in $DASHBOARD_DIR" >&2
  exit 1
fi

echo "Looking up Grafana endpoint from service ${GRAFANA_SERVICE} ..."
GRAFANA_HOST="$(kubectl -n "$MONITORING_NAMESPACE" get svc "$GRAFANA_SERVICE" \
  -o jsonpath='{.status.loadBalancer.ingress[0].hostname}')"
if [[ -z "$GRAFANA_HOST" ]]; then
  GRAFANA_HOST="$(kubectl -n "$MONITORING_NAMESPACE" get svc "$GRAFANA_SERVICE" \
    -o jsonpath='{.status.loadBalancer.ingress[0].ip}')"
fi
if [[ -z "$GRAFANA_HOST" ]]; then
  echo "error: service ${GRAFANA_SERVICE} has no LoadBalancer address yet" >&2
  exit 1
fi
GRAFANA_URL="http://${GRAFANA_HOST}"

echo "Reading Grafana admin password from secret ${GRAFANA_SECRET} ..."
GRAFANA_PASSWORD="$(kubectl -n "$MONITORING_NAMESPACE" get secret "$GRAFANA_SECRET" \
  -o jsonpath='{.data.admin-password}' | base64 -d)"
if [[ -z "$GRAFANA_PASSWORD" ]]; then
  echo "error: secret ${GRAFANA_SECRET} has no admin-password" >&2
  exit 1
fi

auth_args=(-u "${GRAFANA_USER}:${GRAFANA_PASSWORD}")

echo "Checking Grafana at ${GRAFANA_URL} ..."
health="$(curl -sS -f --connect-timeout 15 "${GRAFANA_URL}/api/health")"
echo "$health" | python3 -c 'import json,sys; d=json.load(sys.stdin); print("Grafana", d.get("version","unknown"), "is reachable")'

echo "Checking credentials ..."
curl -sS -f "${auth_args[@]}" "${GRAFANA_URL}/api/org" >/dev/null

echo "Ensuring folder '${FOLDER_TITLE}' exists ..."
folder_status="$(curl -sS -o /tmp/grafana-folder.json -w "%{http_code}" "${auth_args[@]}" \
  "${GRAFANA_URL}/api/folders/${FOLDER_UID}")"
if [[ "$folder_status" == "404" ]]; then
  curl -sS -f "${auth_args[@]}" -H "Content-Type: application/json" \
    -X POST "${GRAFANA_URL}/api/folders" \
    -d "{\"uid\":\"${FOLDER_UID}\",\"title\":\"${FOLDER_TITLE}\"}" >/dev/null
  echo "Created folder ${FOLDER_TITLE}"
elif [[ "$folder_status" == "200" ]]; then
  echo "Folder ${FOLDER_TITLE} already exists"
else
  echo "error: could not read folder ${FOLDER_UID} (HTTP ${folder_status})" >&2
  cat /tmp/grafana-folder.json >&2 || true
  exit 1
fi

import_dashboard() {
  local dashboard_file="$1"
  echo "Importing dashboard from ${dashboard_file} ..."
  local payload
  payload="$(python3 - "$dashboard_file" "$FOLDER_UID" <<'PY'
import json, sys
path, folder_uid = sys.argv[1], sys.argv[2]
with open(path) as fh:
    dashboard = json.load(fh)
dashboard.pop("id", None)
print(json.dumps({
    "dashboard": dashboard,
    "folderUid": folder_uid,
    "overwrite": True,
    "message": "Deployed by deploy-dashboard.sh",
}))
PY
)"

  local response
  response="$(curl -sS -f "${auth_args[@]}" -H "Content-Type: application/json" \
    -X POST "${GRAFANA_URL}/api/dashboards/db" \
    -d "$payload")"

  python3 - "$GRAFANA_URL" "$response" <<'PY'
import json, sys
base, raw = sys.argv[1], sys.argv[2]
data = json.loads(raw)
if data.get("status") != "success":
    raise SystemExit(f"import failed: {raw}")
url = data.get("url") or ""
print("Dashboard deployed")
print(f"  uid:     {data.get('uid')}")
print(f"  version: {data.get('version')}")
print(f"  url:     {base}{url}")
PY
}

for dashboard_file in "${DASHBOARD_FILES[@]}"; do
  import_dashboard "$dashboard_file"
done

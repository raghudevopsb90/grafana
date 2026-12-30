#!/usr/bin/env bash
# Deploy the Roboshop Grafana dashboard.
#
# Usage:
#   ./deploy-dashboard.sh
#   ./deploy-dashboard.sh <grafana-endpoint> <username> <password>
#
# Environment variables (used when arguments are omitted):
#   GRAFANA_URL, GRAFANA_USER, GRAFANA_PASSWORD
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DASHBOARD_FILE="${DASHBOARD_FILE:-$ROOT/dashboards/roboshop-overview.json}"
FOLDER_UID="${FOLDER_UID:-roboshop}"
FOLDER_TITLE="${FOLDER_TITLE:-Roboshop}"

usage() {
  cat <<'EOF'
Deploy the Roboshop dashboard to Grafana.

Usage:
  ./deploy-dashboard.sh
  ./deploy-dashboard.sh <grafana-endpoint> <username> <password>

Examples:
  ./deploy-dashboard.sh http://grafana.example.com admin 'secret'
  GRAFANA_URL=http://grafana.example.com GRAFANA_USER=admin GRAFANA_PASSWORD=secret ./deploy-dashboard.sh

If endpoint or credentials are omitted, the script prompts for them.
EOF
}

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || {
    echo "error: '$1' is required" >&2
    exit 1
  }
}

prompt() {
  local label="$1"
  local silent="${2:-}"
  local value=""
  if [[ "$silent" == "silent" ]]; then
    read -r -s -p "$label: " value
    echo >&2
  else
    read -r -p "$label: " value
  fi
  printf '%s' "$value"
}

if [[ "${1:-}" == "-h" || "${1:-}" == "--help" ]]; then
  usage
  exit 0
fi

need_cmd curl
need_cmd python3

GRAFANA_URL="${1:-${GRAFANA_URL:-}}"
GRAFANA_USER="${2:-${GRAFANA_USER:-}}"
GRAFANA_PASSWORD="${3:-${GRAFANA_PASSWORD:-}}"

if [[ -z "$GRAFANA_URL" ]]; then
  GRAFANA_URL="$(prompt "Grafana endpoint")"
fi
if [[ -z "$GRAFANA_USER" ]]; then
  GRAFANA_USER="$(prompt "Grafana username")"
fi
if [[ -z "$GRAFANA_PASSWORD" ]]; then
  GRAFANA_PASSWORD="$(prompt "Grafana password" silent)"
fi

if [[ -z "$GRAFANA_URL" || -z "$GRAFANA_USER" || -z "$GRAFANA_PASSWORD" ]]; then
  echo "error: endpoint, username, and password are required" >&2
  usage >&2
  exit 1
fi

GRAFANA_URL="${GRAFANA_URL%/}"

if [[ ! -f "$DASHBOARD_FILE" ]]; then
  echo "error: dashboard file not found: $DASHBOARD_FILE" >&2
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

echo "Importing dashboard from ${DASHBOARD_FILE} ..."
payload="$(python3 - "$DASHBOARD_FILE" "$FOLDER_UID" <<'PY'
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

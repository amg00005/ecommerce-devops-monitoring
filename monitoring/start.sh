#!/usr/bin/env bash
# ============================================================
# start.sh — Role B one-command setup
# ============================================================
set -euo pipefail

GREEN='\033[0;32m'; BLUE='\033[0;34m'; YELLOW='\033[1;33m'; NC='\033[0m'
log()  { echo -e "${GREEN}[✓]${NC} $*"; }
info() { echo -e "${BLUE}[→]${NC} $*"; }
warn() { echo -e "${YELLOW}[!]${NC} $*"; }

echo ""
echo "  Project Unit 4 — Role B: Telemetry Pipeline Engineer"
echo "  App → Fluent Bit → Elasticsearch/InfluxDB → Kibana/Grafana"
echo ""

# Elasticsearch needs vm.max_map_count >= 262144
CURRENT_MAP=$(cat /proc/sys/vm/max_map_count 2>/dev/null || echo 0)
if [ "${CURRENT_MAP}" -lt 262144 ]; then
    warn "Setting vm.max_map_count (required by Elasticsearch)..."
    sudo sysctl -w vm.max_map_count=262144 || warn "Failed — Elasticsearch may not start. Run: sudo sysctl -w vm.max_map_count=262144"
fi

info "Starting all containers..."
docker compose up -d --build

# Helper: wait for a service URL
wait_for() {
    local name="$1" url="$2" max="${3:-40}"
    printf "  Waiting for %s" "${name}"
    for i in $(seq 1 "${max}"); do
        curl -sf "${url}" >/dev/null 2>&1 && { echo " ✓"; return 0; }
        printf "."; sleep 3
    done
    echo " ✗ (timeout)"
    return 1
}

echo ""
info "Waiting for services to be healthy..."
wait_for "App"           "http://localhost:8000/health"
wait_for "Elasticsearch" "http://localhost:9200/_cluster/health"
wait_for "Kibana"        "http://localhost:5601/api/status" 50
wait_for "InfluxDB"      "http://localhost:8086/health"
wait_for "Grafana"       "http://localhost:3000/api/health"

echo ""
info "Configuring Pipeline A (Elasticsearch + Kibana)..."
bash pipeline-a/setup-elasticsearch.sh
bash pipeline-a/setup-kibana.sh

echo ""
info "Configuring Pipeline B (Grafana alerts)..."
sleep 5
bash pipeline-b/setup-grafana-alerts.sh

echo ""
echo "  ┌─────────────────────────────────────────────────────┐"
echo "  │           All services ready!                        │"
echo "  ├─────────────────────────────────────────────────────┤"
echo "  │  App          http://localhost:8000/docs             │"
echo "  │  Kibana        http://localhost:5601                 │"
echo "  │  Grafana       http://localhost:3000  (admin/admin)  │"
echo "  │  Elasticsearch http://localhost:9200                 │"
echo "  │  InfluxDB      http://localhost:8086                 │"
echo "  │  Fluent Bit    http://localhost:2020/api/v1/metrics  │"
echo "  └─────────────────────────────────────────────────────┘"
echo ""
echo "  Load tests (from project root, where locustfile.py is):"
echo "    locust -f locustfile.py --host=http://localhost:8000"
echo ""
echo "  Stop everything:  docker compose down"
echo "  Delete all data:  docker compose down -v"
echo ""

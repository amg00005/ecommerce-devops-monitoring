#!/usr/bin/env bash
# ============================================================
# pipeline-b/setup-grafana-alerts.sh
# Role B — Telemetry Pipeline Engineer
#
# Creates 2 metric-based Grafana alerts:
#   1. P95 latency > 500ms for 2 minutes  → WARNING
#   2. Payment errors > 0.5/sec           → CRITICAL
#
# Usage:
#   bash pipeline-b/setup-grafana-alerts.sh
# ============================================================
set -euo pipefail

GRAFANA="http://localhost:3000"
AUTH="admin:admin"
H=(-H "Content-Type: application/json" -H "X-Disable-Provenance: true")

echo "⏳ Waiting for Grafana..."
until curl -sf -u "${AUTH}" "${GRAFANA}/api/health" | grep -q 'database' 2>/dev/null; do sleep 3; done
echo "✅ Grafana ready"

# Get InfluxDB datasource UID
DS_UID=$(curl -sf -u "${AUTH}" "${GRAFANA}/api/datasources/name/InfluxDB" \
  | python3 -c "import sys,json; print(json.load(sys.stdin)['uid'])" 2>/dev/null || echo "influxdb")
echo "   InfluxDB datasource UID: ${DS_UID}"

# Create alert folder
FOLDER=$(curl -sf -u "${AUTH}" -X POST "${GRAFANA}/api/folders" \
  -H "Content-Type: application/json" \
  -d '{"title":"E-Commerce Alerts","uid":"ecommerce-alerts"}' \
  | python3 -c "import sys,json; print(json.load(sys.stdin).get('uid','ecommerce-alerts'))" 2>/dev/null || echo "ecommerce-alerts")
echo "   Alert folder UID: ${FOLDER}"

# ── Alert 1: High P95 Latency ─────────────────────────────────
echo "→ Creating alert: P95 latency > 500ms..."
curl -sf -u "${AUTH}" -X POST "${GRAFANA}/api/v1/provisioning/alert-rules" \
  "${H[@]}" -d "{
  \"title\": \"High P95 Latency\",
  \"uid\": \"alert-latency-p95\",
  \"folderUID\": \"${FOLDER}\",
  \"ruleGroup\": \"ecommerce-slo\",
  \"for\": \"2m\",
  \"condition\": \"C\",
  \"data\": [
    {
      \"refId\": \"A\",
      \"relativeTimeRange\": { \"from\": 300, \"to\": 0 },
      \"datasourceUid\": \"${DS_UID}\",
      \"model\": {
        \"refId\": \"A\",
        \"query\": \"from(bucket: \\\"metrics\\\")\\n  |> range(start: -5m)\\n  |> filter(fn: (r) => r._measurement == \\\"http_request_duration_seconds\\\" and r._field == \\\"0.95\\\")\\n  |> map(fn: (r) => ({ r with _value: r._value * 1000.0 }))\\n  |> mean()\\n  |> yield(name: \\\"p95_ms\\\")\"
      }
    },
    {
      \"refId\": \"C\",
      \"relativeTimeRange\": { \"from\": 0, \"to\": 0 },
      \"datasourceUid\": \"-100\",
      \"model\": {
        \"refId\": \"C\",
        \"type\": \"classic_conditions\",
        \"conditions\": [{
          \"type\": \"query\",
          \"evaluator\": { \"type\": \"gt\", \"params\": [500] },
          \"operator\": { \"type\": \"and\" },
          \"query\": { \"params\": [\"A\"] },
          \"reducer\": { \"type\": \"last\", \"params\": [] }
        }]
      }
    }
  ],
  \"noDataState\": \"NoData\",
  \"execErrState\": \"Error\",
  \"labels\": { \"severity\": \"warning\", \"pipeline\": \"pipeline-b\" },
  \"annotations\": {
    \"summary\": \"P95 latency exceeded 500ms\",
    \"description\": \"P95 request latency > 500ms for 2 consecutive minutes. Check for slow payments or DB contention.\"
  }
}" | python3 -m json.tool 2>/dev/null
echo ""

# ── Alert 2: Payment Error Rate ───────────────────────────────
echo "→ Creating alert: payment errors > 0.5/sec..."
curl -sf -u "${AUTH}" -X POST "${GRAFANA}/api/v1/provisioning/alert-rules" \
  "${H[@]}" -d "{
  \"title\": \"Payment Error Rate Critical\",
  \"uid\": \"alert-payment-errors\",
  \"folderUID\": \"${FOLDER}\",
  \"ruleGroup\": \"ecommerce-slo\",
  \"for\": \"1m\",
  \"condition\": \"C\",
  \"data\": [
    {
      \"refId\": \"A\",
      \"relativeTimeRange\": { \"from\": 180, \"to\": 0 },
      \"datasourceUid\": \"${DS_UID}\",
      \"model\": {
        \"refId\": \"A\",
        \"query\": \"from(bucket: \\\"metrics\\\")\\n  |> range(start: -3m)\\n  |> filter(fn: (r) => r._measurement == \\\"payment_errors_total\\\" and r._field == \\\"counter\\\")\\n  |> derivative(unit: 1s, nonNegative: true)\\n  |> mean()\\n  |> yield(name: \\\"error_rate\\\")\"
      }
    },
    {
      \"refId\": \"C\",
      \"relativeTimeRange\": { \"from\": 0, \"to\": 0 },
      \"datasourceUid\": \"-100\",
      \"model\": {
        \"refId\": \"C\",
        \"type\": \"classic_conditions\",
        \"conditions\": [{
          \"type\": \"query\",
          \"evaluator\": { \"type\": \"gt\", \"params\": [0.5] },
          \"operator\": { \"type\": \"and\" },
          \"query\": { \"params\": [\"A\"] },
          \"reducer\": { \"type\": \"last\", \"params\": [] }
        }]
      }
    }
  ],
  \"noDataState\": \"OK\",
  \"execErrState\": \"Error\",
  \"labels\": { \"severity\": \"critical\", \"pipeline\": \"pipeline-b\" },
  \"annotations\": {
    \"summary\": \"High payment error rate\",
    \"description\": \"Payment errors exceed 0.5/sec. Check gateway timeouts (4%) and fraud detection triggers (2%).\"
  }
}" | python3 -m json.tool 2>/dev/null
echo ""

echo "✅ Grafana alerts ready"
echo "   Alerts: ${GRAFANA}/alerting/list"

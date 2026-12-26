#!/usr/bin/env bash
# ============================================================
# pipeline-a/setup-kibana.sh
# Role B — Telemetry Pipeline Engineer
#
# Creates via Kibana API:
#   - Data view (index pattern)
#   - 3 visualizations
#   - 1 dashboard
#   - 1 alert rule: ERROR spike > 10/min
#
# Usage:
#   bash pipeline-a/setup-kibana.sh
# ============================================================
set -euo pipefail

KIBANA="http://localhost:5601"
H=(-H "kbn-xsrf: true" -H "Content-Type: application/json")

echo "⏳ Waiting for Kibana..."
until curl -sf "${KIBANA}/api/status" | grep -q '"level":"available"' 2>/dev/null; do sleep 3; done
echo "✅ Kibana ready"

# ── 1. Data View ──────────────────────────────────────────────
echo "→ Creating data view..."
curl -sf -X POST "${KIBANA}/api/data_views/data_view" "${H[@]}" -d '
{
  "data_view": {
    "id": "ecommerce-dv",
    "title": "ecommerce-logs-*",
    "name": "E-Commerce Logs",
    "timeFieldName": "timestamp"
  }
}' | python3 -m json.tool 2>/dev/null || echo "  (data view may already exist)"
echo ""

# ── 2. Saved Objects: 3 visualizations + 1 dashboard ──────────
echo "→ Importing visualizations and dashboard..."
curl -sf -X POST "${KIBANA}/api/saved_objects/_import?overwrite=true" \
  -H "kbn-xsrf: true" \
  -F "file=@-" <<'NDJSON'
{"type":"visualization","id":"viz-log-severity","attributes":{"title":"1. Log Severity Distribution","visState":"{\"title\":\"Log Severity Distribution\",\"type\":\"pie\",\"aggs\":[{\"id\":\"1\",\"enabled\":true,\"type\":\"count\",\"schema\":\"metric\",\"params\":{}},{\"id\":\"2\",\"enabled\":true,\"type\":\"terms\",\"schema\":\"segment\",\"params\":{\"field\":\"level.keyword\",\"size\":5,\"order\":\"desc\",\"orderBy\":\"1\"}}],\"params\":{\"type\":\"pie\",\"addTooltip\":true,\"addLegend\":true,\"legendPosition\":\"right\",\"isDonut\":true}}","uiStateJSON":"{}","description":"Ratio of INFO / WARN / ERROR log records","version":1,"kibanaSavedObjectMeta":{"searchSourceJSON":"{\"index\":\"ecommerce-dv\",\"query\":{\"query\":\"\",\"language\":\"kuery\"},\"filter\":[]}"}},"references":[{"name":"kibanaSavedObjectMeta.searchSourceJSON.index","type":"index-pattern","id":"ecommerce-dv"}],"migrationVersion":{"visualization":"7.14.0"}}
{"type":"visualization","id":"viz-requests-histogram","attributes":{"title":"2. HTTP Requests Over Time","visState":"{\"title\":\"HTTP Requests Over Time\",\"type\":\"histogram\",\"aggs\":[{\"id\":\"1\",\"enabled\":true,\"type\":\"count\",\"schema\":\"metric\",\"params\":{}},{\"id\":\"2\",\"enabled\":true,\"type\":\"date_histogram\",\"schema\":\"segment\",\"params\":{\"field\":\"timestamp\",\"useNormalizedEsInterval\":true,\"interval\":\"auto\",\"drop_partials\":false,\"min_doc_count\":1,\"extended_bounds\":{}}}],\"params\":{\"type\":\"histogram\",\"grid\":{\"categoryLines\":false},\"categoryAxes\":[{\"id\":\"CategoryAxis-1\",\"type\":\"category\",\"position\":\"bottom\",\"show\":true,\"style\":{},\"scale\":{\"type\":\"linear\"},\"labels\":{\"show\":true,\"filter\":true,\"truncate\":100},\"title\":{}}],\"valueAxes\":[{\"id\":\"ValueAxis-1\",\"name\":\"LeftAxis-1\",\"type\":\"value\",\"position\":\"left\",\"show\":true,\"style\":{},\"scale\":{\"type\":\"linear\",\"mode\":\"normal\"},\"labels\":{\"show\":true,\"rotate\":0,\"filter\":false,\"truncate\":100},\"title\":{\"text\":\"Request Count\"}}],\"seriesParams\":[{\"show\":true,\"type\":\"histogram\",\"mode\":\"stacked\",\"data\":{\"label\":\"Count\",\"id\":\"1\"},\"valueAxis\":\"ValueAxis-1\",\"drawLinesBetweenPoints\":true,\"lineWidth\":2,\"showCircles\":true}],\"addTooltip\":true,\"addLegend\":true,\"legendPosition\":\"right\",\"times\":[],\"addTimeMarker\":false,\"thresholdLine\":{\"show\":false,\"value\":10,\"width\":1,\"style\":\"full\",\"color\":\"#E7664C\"},\"labels\":{}}}","uiStateJSON":"{}","description":"Request volume over time — shows load test ramp-up","version":1,"kibanaSavedObjectMeta":{"searchSourceJSON":"{\"index\":\"ecommerce-dv\",\"query\":{\"query\":\"\",\"language\":\"kuery\"},\"filter\":[]}"}},"references":[{"name":"kibanaSavedObjectMeta.searchSourceJSON.index","type":"index-pattern","id":"ecommerce-dv"}],"migrationVersion":{"visualization":"7.14.0"}}
{"type":"visualization","id":"viz-error-rate","attributes":{"title":"3. Error Rate per Second","visState":"{\"title\":\"Error Rate per Second\",\"type\":\"histogram\",\"aggs\":[{\"id\":\"1\",\"enabled\":true,\"type\":\"count\",\"schema\":\"metric\",\"params\":{}},{\"id\":\"2\",\"enabled\":true,\"type\":\"date_histogram\",\"schema\":\"segment\",\"params\":{\"field\":\"timestamp\",\"useNormalizedEsInterval\":true,\"interval\":\"auto\",\"drop_partials\":false,\"min_doc_count\":0,\"extended_bounds\":{}}},{\"id\":\"3\",\"enabled\":true,\"type\":\"filters\",\"schema\":\"group\",\"params\":{\"filters\":[{\"input\":{\"query\":\"level.keyword: ERROR\",\"language\":\"kuery\"},\"label\":\"ERROR\"},{\"input\":{\"query\":\"level.keyword: WARNING\",\"language\":\"kuery\"},\"label\":\"WARNING\"}]}}],\"params\":{\"type\":\"histogram\",\"addLegend\":true,\"addTooltip\":true,\"legendPosition\":\"right\"}}","uiStateJSON":"{}","description":"ERROR and WARNING log events per time bucket","version":1,"kibanaSavedObjectMeta":{"searchSourceJSON":"{\"index\":\"ecommerce-dv\",\"query\":{\"query\":\"level.keyword: ERROR OR level.keyword: WARNING\",\"language\":\"kuery\"},\"filter\":[]}"}},"references":[{"name":"kibanaSavedObjectMeta.searchSourceJSON.index","type":"index-pattern","id":"ecommerce-dv"}],"migrationVersion":{"visualization":"7.14.0"}}
{"type":"dashboard","id":"ecommerce-main","attributes":{"title":"E-Commerce Log Monitoring (Pipeline A)","description":"Role B — Kibana dashboard for benchmark analysis","panelsJSON":"[{\"version\":\"8.12.0\",\"gridData\":{\"x\":0,\"y\":0,\"w\":16,\"h\":14,\"i\":\"p1\"},\"panelIndex\":\"p1\",\"embeddableConfig\":{\"enhancements\":{}},\"panelRefName\":\"panel_0\"},{\"version\":\"8.12.0\",\"gridData\":{\"x\":16,\"y\":0,\"w\":32,\"h\":14,\"i\":\"p2\"},\"panelIndex\":\"p2\",\"embeddableConfig\":{\"enhancements\":{}},\"panelRefName\":\"panel_1\"},{\"version\":\"8.12.0\",\"gridData\":{\"x\":0,\"y\":14,\"w\":48,\"h\":14,\"i\":\"p3\"},\"panelIndex\":\"p3\",\"embeddableConfig\":{\"enhancements\":{}},\"panelRefName\":\"panel_2\"}]","optionsJSON":"{\"useMargins\":true,\"syncColors\":false,\"hidePanelTitles\":false}","timeRestore":false,"version":1,"kibanaSavedObjectMeta":{"searchSourceJSON":"{\"query\":{\"language\":\"kuery\",\"query\":\"\"},\"filter\":[]}"}},"references":[{"name":"panel_0","type":"visualization","id":"viz-log-severity"},{"name":"panel_1","type":"visualization","id":"viz-requests-histogram"},{"name":"panel_2","type":"visualization","id":"viz-error-rate"}],"migrationVersion":{"dashboard":"7.14.0"}}
NDJSON
echo ""

# ── 3. Alert Rule: ERROR spike ─────────────────────────────────
echo "→ Creating alert: ERROR spike > 10 in 1 minute..."
curl -sf -X POST "${KIBANA}/api/alerting/rule" "${H[@]}" -d '
{
  "name": "ERROR Log Spike — Pipeline A",
  "tags": ["pipeline-a", "logs", "errors"],
  "rule_type_id": ".es-query",
  "consumer": "alerts",
  "schedule": { "interval": "1m" },
  "params": {
    "index": ["ecommerce-logs-*"],
    "timeField": "timestamp",
    "esQuery": "{\"query\":{\"term\":{\"level.keyword\":\"ERROR\"}}}",
    "size": 0,
    "threshold": [10],
    "thresholdComparator": ">",
    "timeWindowSize": 1,
    "timeWindowUnit": "m",
    "searchType": "esQuery",
    "excludeHitsFromPreviousRun": true
  },
  "actions": []
}' | python3 -m json.tool 2>/dev/null
echo ""

echo "✅ Kibana Pipeline A ready"
echo "   Dashboard : ${KIBANA}/app/dashboards"
echo "   Alerts    : ${KIBANA}/app/management/insightsAndAlerting/triggersActions/rules"

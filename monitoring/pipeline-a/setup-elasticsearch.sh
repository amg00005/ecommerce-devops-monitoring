#!/usr/bin/env bash
# ============================================================
# pipeline-a/setup-elasticsearch.sh
# Role B — Telemetry Pipeline Engineer
#
# Configures Elasticsearch ONCE after it starts:
#   1. ILM policy  (rollover daily, delete after 7 days)
#   2. Index template (field mappings for ecommerce-logs-*)
#   3. Bootstrap index with write alias
#
# Usage:
#   bash pipeline-a/setup-elasticsearch.sh
# ============================================================
set -euo pipefail

ES="http://localhost:9200"

echo "⏳ Waiting for Elasticsearch..."
until curl -sf "${ES}/_cluster/health" >/dev/null 2>&1; do sleep 2; done
echo "✅ Elasticsearch ready"

# ── 1. ILM Policy ─────────────────────────────────────────────
echo "→ Creating ILM policy..."
curl -sf -X PUT "${ES}/_ilm/policy/ecommerce-logs-policy" \
  -H "Content-Type: application/json" -d '
{
  "policy": {
    "phases": {
      "hot": {
        "min_age": "0ms",
        "actions": {
          "rollover": { "max_size": "5gb", "max_age": "1d", "max_docs": 5000000 },
          "set_priority": { "priority": 100 }
        }
      },
      "warm": {
        "min_age": "1d",
        "actions": {
          "forcemerge": { "max_num_segments": 1 },
          "set_priority": { "priority": 50 }
        }
      },
      "delete": {
        "min_age": "7d",
        "actions": { "delete": {} }
      }
    }
  }
}' | python3 -m json.tool
echo ""

# ── 2. Index Template with explicit field mappings ─────────────
echo "→ Creating index template..."
curl -sf -X PUT "${ES}/_index_template/ecommerce-logs-template" \
  -H "Content-Type: application/json" -d '
{
  "index_patterns": ["ecommerce-logs-*"],
  "priority": 500,
  "template": {
    "settings": {
      "number_of_shards": 1,
      "number_of_replicas": 0,
      "index.lifecycle.name": "ecommerce-logs-policy",
      "index.lifecycle.rollover_alias": "ecommerce-logs",
      "index.refresh_interval": "5s",
      "index.codec": "best_compression"
    },
    "mappings": {
      "properties": {
        "timestamp":   { "type": "date", "format": "strict_date_optional_time||epoch_millis" },
        "level":       { "type": "keyword" },
        "service":     { "type": "keyword" },
        "module":      { "type": "keyword" },
        "message":     { "type": "text", "fields": { "keyword": { "type": "keyword", "ignore_above": 512 } } },
        "endpoint":    { "type": "keyword" },
        "method":      { "type": "keyword" },
        "status":      { "type": "integer" },
        "duration_ms": { "type": "float" },
        "order_id":    { "type": "long" },
        "product_id":  { "type": "integer" },
        "error_type":  { "type": "keyword" },
        "reason":      { "type": "keyword" },
        "amount":      { "type": "float" },
        "pipeline":    { "type": "keyword" },
        "flb_host":    { "type": "keyword" }
      }
    }
  }
}' | python3 -m json.tool
echo ""

# ── 3. Bootstrap index + write alias ──────────────────────────
echo "→ Creating bootstrap index..."
curl -sf -X PUT "${ES}/ecommerce-logs-000001" \
  -H "Content-Type: application/json" -d '
{
  "aliases": {
    "ecommerce-logs": { "is_write_index": true }
  }
}' | python3 -m json.tool
echo ""

echo "✅ Elasticsearch Pipeline A ready"
echo "   Index alias : ecommerce-logs"
echo "   ILM policy  : ecommerce-logs-policy"
echo "   Kibana      : http://localhost:5601"

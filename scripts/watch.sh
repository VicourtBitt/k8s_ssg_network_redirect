#!/usr/bin/env bash
# Print, every second, what a customer gets and where the Service routes.
set -uo pipefail
NS="${NS:-storefront}"
URL="${URL:-http://localhost:8080/}"
while true; do
  headers=$(curl -s -o /dev/null -D - "$URL")
  code=$(printf '%s' "$headers" | head -1 | awk '{print $2}')
  mode=$(printf '%s' "$headers" | grep -i '^x-storefront-mode' | awk '{print $2}' | tr -d '\r')
  role=$(kubectl -n "$NS" get svc storefront -o jsonpath='{.spec.selector.storefront\.io/role}')
  printf '%s  HTTP %s  served-by=%-6s  %s\n' "$(date +%T)" "${code:-ERR}" "$role" "${mode:-cms}"
  sleep 1
done

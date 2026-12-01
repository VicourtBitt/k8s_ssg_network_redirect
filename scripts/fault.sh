#!/usr/bin/env bash
# Toggle the CMS outage simulation.
#   scripts/fault.sh on ["reason"]   every page returns 500
#   scripts/fault.sh off             back to normal
#   scripts/fault.sh status
#   scripts/fault.sh unset-config    remove a core setting (500 while pods stay Ready)
#   scripts/fault.sh restore-config
set -euo pipefail
NS="${NS:-storefront}"
ACTION="${1:-status}"
REASON="${2:-forced outage}"

call_admin() {
  kubectl -n "$NS" exec deploy/cms -- python -c "
import json, sys, urllib.request
req = urllib.request.Request('http://localhost:8000/admin/fault', method=sys.argv[1],
                             data=json.dumps({'reason': sys.argv[2]}).encode(),
                             headers={'Content-Type': 'application/json'})
print(urllib.request.urlopen(req).read().decode())" "$1" "$REASON"
}

case "$ACTION" in
  on)     call_admin POST ;;
  off)    call_admin DELETE ;;
  status) call_admin GET ;;
  unset-config)
    kubectl -n "$NS" patch configmap cms-config --type json -p '[{"op":"remove","path":"/data/CMS_DATABASE_URL"}]'
    kubectl -n "$NS" rollout restart deploy/cms ;;
  restore-config)
    kubectl -n "$NS" patch configmap cms-config -p '{"data":{"CMS_DATABASE_URL":"postgres://cms@db/cms"}}'
    kubectl -n "$NS" rollout restart deploy/cms ;;
  *) echo "usage: $0 on|off|status|unset-config|restore-config" >&2; exit 1 ;;
esac

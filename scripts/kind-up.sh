#!/usr/bin/env bash
# Create a kind cluster, load the images and deploy the stack.
# Storefront ends up on http://localhost:8080
set -euo pipefail
cd "$(dirname "$0")/.."
CLUSTER="${CLUSTER:-storefront}"
IMAGES=(storefront/cms:dev storefront/ssg:dev storefront/failover-controller:dev
        mirror.gcr.io/library/elasticsearch:8.15.3 mirror.gcr.io/library/nginx:1.27-alpine)

kind get clusters | grep -qx "$CLUSTER" || kind create cluster --name "$CLUSTER" --config kind-config.yaml
scripts/build-images.sh
for image in "${IMAGES[@]}"; do
  docker image inspect "$image" >/dev/null 2>&1 || docker pull "$image"
  kind load docker-image --name "$CLUSTER" "$image"
done
kubectl apply -k k8s
kubectl -n storefront wait --for=condition=available deploy/elasticsearch deploy/cms deploy/failover-controller --timeout=300s
kubectl -n storefront wait --for=condition=complete job/catalog-sync --timeout=300s
echo "storefront ready on http://localhost:8080"

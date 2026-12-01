#!/usr/bin/env bash
# Build the three POC images with the tags used in k8s/.
set -euo pipefail
cd "$(dirname "$0")/.."
docker build -t storefront/cms:dev cms
docker build -t storefront/ssg:dev ssg
docker build -t storefront/failover-controller:dev controller

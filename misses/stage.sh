#!/usr/bin/env bash
# From misses/. Put a new release beside the running one, with no traffic.
# Settings, secrets and who may call stay as they are.
set -euo pipefail
project=$1
tag=$2
region=us-central1
image="$region-docker.pkg.dev/$project/tintype/misses:$tag"
gc() { gcloud --project="$project" --quiet "$@"; }
gc builds submit . --region="$region" --tag="$image" --suppress-logs
digest=$(gc artifacts docker images describe "$image" --format='value(image_summary.digest)')
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
image="$region-docker.pkg.dev/$project/tintype/misses@$digest"
for service in tintype-misses tintype-misses-export; do
    gc run services update "$service" --region="$region" --image="$image" --no-traffic --tag=next
    gc run services describe "$service" --region="$region" --format='json(status.traffic)'
done

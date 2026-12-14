#!/usr/bin/env bash
# From misses/, for a new installation only. This closes the service to anonymous
# callers, so it would cut off a live one. Use stage.sh there.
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
echo "Deploying $image"
gc run deploy tintype-misses --image="$image" --region="$region" \
   --service-account="tintype-misses@$project.iam.gserviceaccount.com" --cpu=1 --memory=512Mi \
   --max-instances=1 --min-instances=0 --concurrency=4 --timeout=60 --no-allow-unauthenticated \
   --set-secrets=NETWORK_SECRET=tintype-misses-network:1 \
   --set-env-vars="ROLE=public,GOOGLE_CLOUD_PROJECT=$project,SITE_ORIGIN=https://cheesejaguar.github.io,IMAGES_ENABLED=false,FEEDBACK_ENABLED=true"

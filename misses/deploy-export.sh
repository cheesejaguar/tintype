#!/usr/bin/env bash
# The controller calls this authenticated service using its operator's Google identity.
set -euo pipefail
project=$1
digest=$2
[[ "$digest" =~ ^sha256:[0-9a-f]{64}$ ]]
account="tintype-misses-export@$project.iam.gserviceaccount.com"
gc() { gcloud --project="$project" --quiet "$@"; }
if ! gc iam service-accounts describe "$account" --format='value(email)' >/dev/null 2>&1; then
    gc iam service-accounts create tintype-misses-export --display-name="Tintype approved export"
    sleep 15
fi
gc projects add-iam-policy-binding "$project" --member="serviceAccount:$account" \
    --role=roles/datastore.viewer --condition="expression=resource.name == 'projects/$project/databases/tintype-misses',title=TintypeMissesOnly" --format=none
if ! gc secrets describe tintype-misses-export-hmac --format='value(name)' >/dev/null 2>&1; then
    openssl rand -hex 32 | tr -d '\n' | gc secrets create tintype-misses-export-hmac --data-file=- --replication-policy=user-managed --locations=us-central1
fi
gc secrets add-iam-policy-binding tintype-misses-export-hmac --member="serviceAccount:$account" \
    --role=roles/secretmanager.secretAccessor --format=none
gc run deploy tintype-misses-export --region=us-central1 \
    --image="us-central1-docker.pkg.dev/$project/tintype/misses@$digest" \
    --service-account="$account" --cpu=1 --memory=512Mi --timeout=60 --concurrency=2 \
    --min-instances=0 --max-instances=1 --no-allow-unauthenticated --invoker-iam-check \
    --set-secrets=EXPORT_SECRET=tintype-misses-export-hmac:1 \
    --set-env-vars="ROLE=export,GOOGLE_CLOUD_PROJECT=$project"

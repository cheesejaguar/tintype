#!/usr/bin/env bash
# Idempotent phase 1 setup. No bucket, photo permission or partner credentials.
set -euo pipefail
project=$1
account="tintype-misses@$project.iam.gserviceaccount.com"
gc() { gcloud --project="$project" --quiet "$@"; }
if ! gc firestore databases describe --database=tintype-misses --format='value(name)' >/dev/null 2>&1; then
    gc firestore databases create --database=tintype-misses --location=us-central1 --type=firestore-native
fi
for table in networks usage tickets; do
    if gc firestore fields ttls list --database=tintype-misses --format="value(name)" | grep -q "/collectionGroups/$table/fields/expires"; then continue; fi
    gc firestore fields ttls update expires --collection-group="$table" --database=tintype-misses --enable-ttl --async
done
if ! gc iam service-accounts describe "$account" --format='value(email)' >/dev/null 2>&1; then
    gc iam service-accounts create tintype-misses --display-name="Tintype feedback intake"
    sleep 15
fi
gc projects add-iam-policy-binding "$project" --member="serviceAccount:$account" \
  --role=roles/datastore.user --condition="expression=resource.name == 'projects/$project/databases/tintype-misses',title=TintypeMissesOnly" --format=none
if ! gc secrets describe tintype-misses-network --format='value(name)' >/dev/null 2>&1; then
    openssl rand -hex 32 | tr -d '\n' | gc secrets create tintype-misses-network --data-file=- --replication-policy=user-managed --locations=us-central1
fi
gc secrets add-iam-policy-binding tintype-misses-network --member="serviceAccount:$account" \
   --role=roles/secretmanager.secretAccessor --format=none
# Leave the application's diagnostic events and provider audit logs active.
if ! gc logging sinks describe _Default --format="value(exclusions[].name)" | grep -qw tintype-misses-requests; then
    gc logging sinks update _Default --add-exclusion='name=tintype-misses-requests,filter=resource.type="cloud_run_revision" AND log_id("run.googleapis.com/requests") AND resource.labels.service_name="tintype-misses"'
fi
gc logging sinks describe _Default --format="json(exclusions)" | python3 -c '
import json,sys
wanted = """resource.type="cloud_run_revision" AND log_id("run.googleapis.com/requests") AND resource.labels.service_name="tintype-misses" """
if not any(e["filter"].strip()==wanted.strip() and not e.get("disabled") for e in json.load(sys.stdin)["exclusions"]):
    sys.exit("Missing Cloud Run privacy exclusion")
'

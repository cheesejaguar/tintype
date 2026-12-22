#!/usr/bin/env bash
# Run from the root of a clean native Linux checkout. Only explicitly named
# public files can enter the Docker build context.
set -euo pipefail
stage=$(mktemp -d)
trap 'rm -rf -- "$stage"' EXIT
release=ac38f1e40b44b738cbc704839868bc3ce4598395
git diff --quiet "$release" HEAD -- models/
git diff --quiet HEAD -- models/ Cargo.toml Cargo.lock src/ deploy/photo/Dockerfile
mkdir "$stage/models"
for f in LICENSE-MIT LICENSE-APACHE NOTICE.md models/{LICENSE.md,tintype.json,tintype.safetensors,commfor-384.safetensors}; do
  test -f "$f" && test ! -L "$f" || exit 1
  git show "HEAD:$f" > "$stage/$f"
done
git show HEAD:deploy/photo/Dockerfile > "$stage/Dockerfile"
(
  cd "$stage"
  sha256sum --check <<'CHECK'
1187032f067cba5543743109bf3cb0f0f6c10666d5f715715bfff5aec16c62d3  models/tintype.safetensors
d9eab690fc19204811e65db8e6de55902c05bd2d98ffc64b731263d4fd78fe04  models/tintype.json
b89f36275f3bf5e2b040eee36597a8f19db051bff9a473a9cf7b2466284fb387  models/commfor-384.safetensors
CHECK
)
CARGO_PROFILE_RELEASE_STRIP=symbols cargo build --release --locked --bin tintype-photo
cp "${CARGO_TARGET_DIR:-target}/release/tintype-photo" "$stage/"
# Reject developer paths and high confidence key markers without printing matched bytes.
if LC_ALL=C grep -aEq '(/Users/[^/]+/|BEGIN ([A-Z0-9]+ )?PRIVATE KEY|gh[pousr]_[a-zA-Z0-9]{36}|AKIA[A-Z0-9]{16}|AIza[0-9A-Za-z_-]{35})' "$stage/tintype-photo"; then
  echo "Unexpected sensitive marker in compiled artifact" >&2
  exit 1
fi
docker build --provenance=false --label "org.opencontainers.image.revision=$(git rev-parse HEAD)" \
  --label "org.opencontainers.image.version=v0.6.0-photo.1" -t tintype-photo:ci "$stage"
docker inspect --type image tintype-photo:ci | jq -e '
  .[0].Config | .User == "65532:65532" and .Entrypoint == ["/tintype-photo"] and
  (.Env | all(test("^(PATH|SSL_CERT_FILE|RAYON_NUM_THREADS|TINTYPE_DIRECT_WEIGHTS|TINTYPE_PARALLEL_LOAD|LANG|TZ)=")))'
# Inspect the final filesystem without requiring a shell inside the image.
id=$(docker create tintype-photo:ci)
trap 'docker rm "$id" >/dev/null; rm -rf -- "$stage"' EXIT
docker export "$id" | tar -tf - > "$stage/inventory"
! grep -Eq '(^|/)(\.git|\.env|\.aws|\.config/gcloud|id_rsa|cargo|rustc|sh|bash|curl)(/|$)' "$stage/inventory" || exit 1
diff -u <(find "$stage/models" -type f -printf 'models/%f\n' | sort) <(grep -E '^models/.+' "$stage/inventory" | sort)
for name in models/{LICENSE.md,tintype.json,tintype.safetensors,commfor-384.safetensors} tintype-photo; do
  docker cp "$id:/$name" - | tar -xO | cmp "$stage/$name" -
done
docker image inspect --format 'Runtime image {{.Os}}/{{.Architecture}} size={{.Size}} bytes' tintype-photo:ci

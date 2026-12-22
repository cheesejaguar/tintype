#!/usr/bin/env bash
# Run only in the read-only Linux verification job. Never emit secret matches.
set -euo pipefail
case "$(uname -m)" in
  x86_64) cpu=64bit; hash=c9504e6ff8184b91e8e7266c84ad8538f76347f1e5488e07cb083855883cd9a6 ;;
  aarch64) cpu=ARM64; hash=fd74c0251b136a68532f1cdbe38c3a52c2da1b4f11b0b81f643babfbc36ca595 ;;
  *) exit 1 ;;
esac
temp=$(mktemp -d)
trap 'rm -rf -- "$temp"' EXIT
curl -fsSL --retry 3 -o "$temp/trivy.tgz" "https://github.com/aquasecurity/trivy/releases/download/v0.77.0/trivy_0.77.0_Linux-$cpu.tar.gz"
echo "$hash  $temp/trivy.tgz" | sha256sum -c
tar -xzf "$temp/trivy.tgz" -C "$temp" trivy
scan=("$temp/trivy" --quiet)
"${scan[@]}" image --image-src docker --scanners vuln,secret --format json -o "$temp/image.json" tintype-photo:ci
mkdir "$temp/deps"
cp Cargo.lock Cargo.toml "$temp/deps/"
"${scan[@]}" fs --scanners vuln --format json -o "$temp/deps.json" "$temp/deps"
for report in "$temp/image.json" "$temp/deps.json"; do
  jq '[.Results[]?.Vulnerabilities[]?] | group_by(.Severity) | map({severity: .[0].Severity, count:length})' "$report"
  jq -r '.Results[]?.Vulnerabilities[]? | select(.Severity=="HIGH" or .Severity=="CRITICAL") |
    [.VulnerabilityID,.PkgName,.InstalledVersion,.FixedVersion,.Severity]|@tsv' "$report"
  jq -e '([.Results[]?.Secrets[]?] | length == 0) and
    ([.Results[]?.Vulnerabilities[]? | select(.Severity=="CRITICAL" or
    (.Severity=="HIGH" and ((.FixedVersion // "") | length>0)))] | length == 0)' "$report"
done
jq -e 'any(.Results[]?; .Class=="os-pkgs")' "$temp/image.json"
jq -e 'any(.Results[]?; .Type=="cargo")' "$temp/deps.json"
"${scan[@]}" image --image-src docker --format cyclonedx --output "sbom-$(uname -m).json" tintype-photo:ci

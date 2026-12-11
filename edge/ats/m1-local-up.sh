#!/usr/bin/env bash
set -euo pipefail
umask 077

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.." && pwd)
cd "$root"
if [[ $(uname -s) != Linux || $(uname -m) != x86_64 || $EUID == 0 ]]; then
    echo "Run as a non-root Linux amd64 user (WSL Ubuntu is supported)." >&2
    exit 1
fi

python=${PYTHON:-python3}
maven=${MVN:-mvn}
for command in java javac "$maven" "$python" traffic_server sha256sum tar; do
    command -v "$command" >/dev/null || { echo "Missing dependency: $command" >&2; exit 1; }
done
"$python" -c 'import yaml, jsonschema, referencing'
traffic_server -V
dpkg-query -W trafficserver
"$maven" --version

scratch=$(mktemp -d)
trap 'rm -rf -- "$scratch"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
archive=${M1_OPENLIST_ARCHIVE:-"$scratch/openlist.tar.gz"}
if [[ -z ${M1_OPENLIST_ARCHIVE:-} ]]; then
    curl --fail --silent --show-error --location --proto '=https' --max-time 180 \
        https://github.com/OpenListTeam/OpenList/releases/download/v4.2.6/openlist-linux-amd64.tar.gz \
        --output "$archive"
fi
printf '%s  %s\n' '2f2a5008efe45895292018479cb05556c83e828c3eed68a8b8cd3d35e82f03cb' "$archive" |
    sha256sum --check
tar --extract --to-stdout --gzip --file "$archive" openlist > "$scratch/openlist"
chmod 700 "$scratch/openlist"
"$scratch/openlist" version
"$maven" --batch-mode --no-transfer-progress -f backend/pom.xml package
M1_OPENLIST_BINARY="$scratch/openlist" "$python" -B tests/e2e/m1/test_ats_playback.py

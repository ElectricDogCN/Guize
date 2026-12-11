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
profile=memory
scenario=test_ats_playback.py
case "${1:-}" in
    '') ;;
    --postgres) profile=postgres ;;
    --rollback-drill)
        profile=postgres
        scenario=test_rollback_playback.py
        ;;
    --fault-drill)
        profile=postgres
        scenario=test_source_faults_and_cache.py
        command -v ss >/dev/null || { echo "Missing dependency: ss" >&2; exit 1; }
        ;;
    *) echo "Usage: bash edge/ats/m1-local-up.sh [--postgres|--fault-drill|--rollback-drill]" >&2; exit 2 ;;
esac
if [[ $# -gt 1 ]]; then
    echo "Usage: bash edge/ats/m1-local-up.sh [--postgres|--fault-drill|--rollback-drill]" >&2
    exit 2
fi
for command in java javac "$maven" "$python" traffic_server sha256sum tar; do
    command -v "$command" >/dev/null || { echo "Missing dependency: $command" >&2; exit 1; }
done
"$python" -c 'import yaml, jsonschema, referencing'
traffic_server -V
dpkg-query -W trafficserver
"$maven" --version

scratch=$(mktemp -d /tmp/guize-m1.XXXXXXXX)
pg_bin=
cleanup() {
    if [[ -n $pg_bin && -s $scratch/pg/postmaster.pid ]]; then
        if ! "$pg_bin/pg_ctl" -w -D "$scratch/pg" -m fast stop; then
            echo "Could not stop the local PostgreSQL instance in $scratch/pg" >&2
            return 1
        fi
    fi
    rm -rf -- "$scratch"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ $profile == postgres ]]; then
    pg_bin=${M1_PG_BIN:-$(pg_config --bindir)}
    executables=(initdb pg_ctl createdb psql postgres)
    databases=(m1_test m1_playback)
    if [[ $scenario == test_rollback_playback.py ]]; then
        executables+=(pg_dump pg_restore)
        databases+=(m1_schema m1_schema_restored m1_playback_restored)
        export M1_PG_MIGRATION_DRILL=1
    fi
    for executable in "${executables[@]}"; do
        [[ -x $pg_bin/$executable ]] || { echo "Missing PostgreSQL binary: $pg_bin/$executable" >&2; exit 1; }
    done
    "$pg_bin/postgres" --version
    pg_port=$("$python" -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')
    export GUIZE_M1_PG_USER=m1_local
    export GUIZE_M1_PG_PASSWORD_FILE="$scratch/pg-password"
    export GUIZE_M1_PG_SIGNING_KEY_FILE="$scratch/signing-key"
    "$python" -c 'import secrets; print(secrets.token_urlsafe(32))' > "$GUIZE_M1_PG_PASSWORD_FILE"
    "$python" -c 'import secrets, sys; sys.stdout.buffer.write(secrets.token_bytes(32))' > "$GUIZE_M1_PG_SIGNING_KEY_FILE"
    initdb_args=()
    if [[ -n ${M1_PG_SHARE:-} ]]; then
        initdb_args=(-L "$M1_PG_SHARE")
    fi
    "$pg_bin/initdb" -D "$scratch/pg" "${initdb_args[@]}" --no-locale --encoding=UTF8 --no-instructions \
        --username="$GUIZE_M1_PG_USER" --auth-local=trust --auth-host=scram-sha-256 \
        --pwfile="$GUIZE_M1_PG_PASSWORD_FILE"
    "$pg_bin/pg_ctl" -w -D "$scratch/pg" -l "$scratch/postgres.log" \
        -o "-h 127.0.0.1 -p $pg_port -k $scratch" start
    for database in "${databases[@]}"; do
        "$pg_bin/createdb" --host="$scratch" --port="$pg_port" --username="$GUIZE_M1_PG_USER" "$database"
    done
    export M1_PG_BIN="$pg_bin" M1_PG_SOCKET="$scratch" M1_PG_PORT="$pg_port"
    export GUIZE_M1_PG_TEST_URL="jdbc:postgresql://127.0.0.1:$pg_port/m1_test"
    export GUIZE_M1_PG_JDBC_URL="jdbc:postgresql://127.0.0.1:$pg_port/m1_playback"
fi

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
M1_APP_PROFILE="$profile" M1_OPENLIST_BINARY="$scratch/openlist" "$python" -B tests/e2e/m1/"$scenario"
if [[ $profile == postgres && $scenario == test_ats_playback.py ]]; then
    pg_state=$("$pg_bin/psql" -X -At -v ON_ERROR_STOP=1 --host="$scratch" --port="$pg_port" \
        --username="$GUIZE_M1_PG_USER" m1_playback <<'SQL'
SELECT version, (SELECT count(*) FROM source.data_sources),
       (SELECT count(*) FROM asset.asset_versions),
       (SELECT count(*) FROM asset.playback_plans),
       (SELECT count(*) FROM asset.playback_plans WHERE revoked)
FROM public.flyway_schema_history WHERE version = '13' AND success;
SQL
    )
    echo "PostgreSQL migration|sources|versions|plans|revoked: $pg_state"
    [[ $pg_state == '13|1|1|2|1' ]]
fi

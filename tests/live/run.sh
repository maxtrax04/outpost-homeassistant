#!/usr/bin/env bash
# Checks the integration in a real Home Assistant, reading a real Outpost with sample data.
#   tests/live/run.sh [Home Assistant version, default stable]
# OUTPOST_IMAGE picks the Outpost image. Needs Docker; everything it starts is removed again.
set -euo pipefail
export MSYS_NO_PATHCONV=1
cd "$(dirname "$0")/../.."

image="ghcr.io/home-assistant/home-assistant:${1:-stable}"
outpost="${OUTPOST_IMAGE:-ghcr.io/maxtrax04/outpost:latest}"
name="outpost-check-$$"

cleanup() {
    status=$?
    if [ "$status" -ne 0 ]; then docker logs "$name-ha" 2>&1 | tail -40 || true; fi
    docker rm -f "$name-ha" "$name-src" > /dev/null 2>&1 || true
    docker network rm "$name" > /dev/null 2>&1 || true
}
trap cleanup EXIT

# A local copy of a moving tag such as latest can be months old
docker pull -q "$image"
if [ -z "${OUTPOST_IMAGE:-}" ]; then docker pull -q "$outpost"; fi

docker network create "$name" > /dev/null
docker run -d --name "$name-src" --network "$name" --network-alias outpost.test \
    -e OUTPOST_PROVIDER=mock -e OUTPOST_MOCK_ALERTS=true "$outpost" > /dev/null
docker create --name "$name-ha" --network "$name" "$image" > /dev/null
docker cp custom_components "$name-ha:/config/" > /dev/null
docker cp tests/live/check.py "$name-ha:/check.py" > /dev/null
docker start "$name-ha" > /dev/null

check() { docker exec "$name-ha" python3 /check.py "$1"; }
check add
if docker logs "$name-ha" 2>&1 | grep -E "(ERROR|WARNING).*custom_components[./]outpost"; then
    echo "FAIL the integration logged an error or a warning"
    exit 1
fi
docker stop "$name-src" > /dev/null
check gone
docker start "$name-src" > /dev/null
check back
check manage
echo "All live checks passed on $image"

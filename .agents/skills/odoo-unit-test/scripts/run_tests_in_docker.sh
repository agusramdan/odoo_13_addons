#!/bin/sh
set -eu

SKILL_DIR=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
REPO_DIR=$(git rev-parse --show-toplevel) || { echo 'Run from within a Git worktree.' >&2; exit 2; }
REPO_DIR=$(CDPATH= cd -- "$REPO_DIR" && pwd -P)
IMAGE=${ODOO_UNIT_TEST_IMAGE:-unittest:odoo13-python373}
command -v docker >/dev/null 2>&1 || { echo 'Docker is required; host-Python fallback is disabled.' >&2; exit 2; }
docker info >/dev/null 2>&1 || { echo 'Docker daemon is unavailable.' >&2; exit 2; }

# The hostname may be configured independently of the container ID.
CONTAINER_ID=$(sed -n 's|.*/containers/\([0-9a-f]\{64\}\)/hostname .*|\1|p' /proc/self/mountinfo | head -n 1)
[ -n "$CONTAINER_ID" ] || CONTAINER_ID=$(hostname)
MOUNTS=$(docker inspect "$CONTAINER_ID" --format '{{range .Mounts}}{{if eq .Type "bind"}}{{.Destination}}{{"\t"}}{{.Source}}{{"\n"}}{{end}}{{end}}') || {
  echo 'Cannot inspect the current container mounts.' >&2; exit 2;
}
# Choose the most specific bind mount containing the worktree.
HOST_REPO_DIR=$(printf '%s\n' "$MOUNTS" | awk -F '\t' -v repo="$REPO_DIR" '
  $1 != "" && (repo == $1 || index(repo, $1 "/") == 1 || $1 == "/") && length($1) > best {
    best = length($1); source = $2; destination = $1
  }
  END {
    if (best) {
      suffix = substr(repo, length(destination) + 1)
      if (destination == "/") suffix = repo
      sub(/\/$/, "", source)
      print source suffix
    }
  }')
[ -n "$HOST_REPO_DIR" ] || { echo 'Cannot map the Git worktree to a Docker-host bind mount.' >&2; exit 2; }

# Build the repository's Odoo 13 unittest image from the devcontainer definition.
docker build --tag "$IMAGE" --file "$REPO_DIR/.devcontainer/Dockerfile.unittest" "$REPO_DIR"

PYTHON_VERSION=$(docker run --rm --entrypoint python3 "$IMAGE" --version 2>&1)
[ "$PYTHON_VERSION" = 'Python 3.7.3' ] || {
  echo "Wrong test runtime: expected Python 3.7.3, got $PYTHON_VERSION" >&2
  exit 2
}

COVERAGE=
COVERAGE_MIN=
if [ "${1-}" = "--coverage" ]; then COVERAGE=--coverage; shift; fi
if [ "${1-}" = "--coverage-min" ]; then
  [ "$#" -ge 2 ] || { echo 'Usage: --coverage-min PERCENT' >&2; exit 2; }
  COVERAGE_MIN=$2
  shift 2
fi
if [ "${1-}" = "--addon" ] && [ "$#" -eq 2 ]; then
  ADDON=$(CDPATH= cd -- "$2" && pwd -P)
  case "$ADDON/" in
    "$REPO_DIR/"*) CONTAINER_ADDON=/workspace/${ADDON#"$REPO_DIR"/} ;;
    *) echo 'Addon must be inside the current repository.' >&2; exit 2 ;;
  esac
  set -- ${COVERAGE:+"$COVERAGE"} ${COVERAGE_MIN:+--coverage-min "$COVERAGE_MIN"} --addon "$CONTAINER_ADDON"
elif [ -n "$COVERAGE" ] || [ -n "$COVERAGE_MIN" ]; then
  echo '--coverage options require --addon PATH_TO_ADDON.' >&2
  exit 2
fi


docker run --rm \
  --mount "type=bind,src=$HOST_REPO_DIR,dst=/workspace,readonly" \
  --workdir /workspace \
  "$IMAGE" "$@"

#!/usr/bin/env bash
#
# Install coverage.py and the pytest-cov plugin into the default python3, so
# every Claude Code session on this machine (or cloud container) can measure
# test coverage with `python3 -m coverage ...` and `pytest --cov=...`.
#
# Called by install.sh. Safe to re-run: it skips work that is already done.
# Set SKIP_COVERAGE=1 to skip it, or COVERAGE_VERSION / PYTEST_COV_VERSION to
# pin other versions.
#
# They go into the python3 on PATH because pytest-cov only works from the same
# environment as pytest. A project that runs its tests inside its own
# virtualenv needs them in that environment instead: this does not reach it.
#
# The pinned coverage needs Python 3.11 or newer. On an older python3, or one
# the operating system manages (PEP 668), pip refuses the install; this warns
# and moves on. It never passes --break-system-packages.
#
# It always exits 0: install.sh runs under `set -e`, so a failure here would
# stop the skills themselves from installing.
#
set -uo pipefail

COVERAGE_VERSION="${COVERAGE_VERSION:-7.18.0}"
PYTEST_COV_VERSION="${PYTEST_COV_VERSION:-7.1.0}"

if [ "${SKIP_COVERAGE:-}" = "1" ]; then
  exit 0
fi

if ! command -v python3 >/dev/null 2>&1; then
  echo "warning: python3 not found; skipping coverage setup" >&2
  exit 0
fi

# "<coverage version> <pytest-cov version>", or nothing if either is missing.
installed="$(python3 -c 'import sys, importlib.metadata as m; print(" ".join(m.version(d) for d in sys.argv[1:]))' \
  coverage pytest-cov 2>/dev/null)"
if [ "$installed" = "$COVERAGE_VERSION $PYTEST_COV_VERSION" ]; then
  echo "coverage $COVERAGE_VERSION and pytest-cov $PYTEST_COV_VERSION already installed"
  exit 0
fi

echo "Installing coverage $COVERAGE_VERSION and pytest-cov $PYTEST_COV_VERSION ..."
# One retry and a short timeout: an unreachable index costs a session start
# about half a minute at worst, not pip's default of several.
if ! output="$(python3 -m pip install --quiet --disable-pip-version-check --retries 1 --timeout 15 \
    "coverage==$COVERAGE_VERSION" "pytest-cov==$PYTEST_COV_VERSION" 2>&1)"; then
  # pip's verdict is its last "error:" line: lines after it are hints, and an
  # earlier one can list every release ever published. Cut it short regardless.
  reason="${output##*$'\n'}"
  while IFS= read -r line; do
    case "$line" in
      [Ee][Rr][Rr][Oo][Rr]:*) reason="$line" ;;
    esac
  done <<< "$output"
  echo "warning: pip install coverage==$COVERAGE_VERSION pytest-cov==$PYTEST_COV_VERSION failed" \
    "(set SKIP_COVERAGE=1 to stop trying): ${reason:0:300}" >&2
fi

exit 0

#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")"

PYTHON_BIN="${PYTHON_BIN:-python3.14}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "ERROR: Python 3.14 is required for the p4a develop toolchain used by Android API 36." >&2
  echo "Install Python 3.14 and its venv package, then rerun this script." >&2
  exit 1
fi

if ! command -v java >/dev/null 2>&1; then
  echo "ERROR: Java 17 is required. Install openjdk-17-jdk first." >&2
  exit 1
fi
if ! command -v rustc >/dev/null 2>&1 || ! command -v cargo >/dev/null 2>&1; then
  echo "ERROR: Rust is required. Install it with rustup, then reopen the shell." >&2
  exit 1
fi

if [ ! -d .build-venv ]; then
  "$PYTHON_BIN" -m venv .build-venv
fi
# shellcheck disable=SC1091
source .build-venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install 'git+https://github.com/kivy/buildozer'
python -m pip install legacy-cgi 'Cython==0.29.34'

# First run downloads Android SDK/NDK and may take a while.
buildozer -v android debug

echo
echo "Build completed. APK output: $(pwd)/bin/"

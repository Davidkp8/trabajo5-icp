#!/bin/bash
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BUILD=$ROOT/build
rm -rf "$BUILD" && mkdir -p "$BUILD" "$ROOT/dist"

pip install -q --platform manylinux2014_x86_64 --implementation cp --python-version 3.12 \
  --only-binary=:all: --target "$BUILD" -r "$ROOT/worker/requirements.txt"

cp -r "$DAFIT_DIR/backend" "$BUILD/backend"
rm -rf "$BUILD/backend/.env" "$BUILD/backend/tests"
cp "$ROOT/worker/handler.py" "$ROOT/worker/build_catalog.py" "$BUILD/"

python3 -m venv /tmp/venv-catalog && /tmp/venv-catalog/bin/pip install -q -r "$ROOT/worker/requirements.txt"
(cd "$BUILD" && /tmp/venv-catalog/bin/python build_catalog.py)

cd "$BUILD" && rm -f "$ROOT/dist/lambda.zip" && zip -qr9 "$ROOT/dist/lambda.zip" . -x '*__pycache__*'
echo "dist/lambda.zip creado"

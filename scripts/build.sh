#!/bin/bash
# Crea dist/lambda.zip: dependencias + backend de la app + handler + catálogo en SQLite
# Uso: DAFIT_DIR=/ruta/a/DaFit bash scripts/build.sh
set -e
ROOT=$(cd "$(dirname "$0")/.." && pwd)
BUILD=$ROOT/build
rm -rf "$BUILD" && mkdir -p "$BUILD" "$ROOT/dist"

# Dependencias para el entorno de Lambda (como en la práctica de Lambda)
pip install -q --platform manylinux2014_x86_64 --implementation cp --python-version 3.12 \
  --only-binary=:all: --target "$BUILD" -r "$ROOT/worker/requirements.txt"

# Backend de la aplicación (sin .env ni tests) y handler
cp -r "$DAFIT_DIR/backend" "$BUILD/backend"
rm -rf "$BUILD/backend/.env" "$BUILD/backend/tests"
cp "$ROOT/worker/handler.py" "$ROOT/worker/build_catalog.py" "$BUILD/"

# Catálogo
python3 -m venv /tmp/venv-catalog && /tmp/venv-catalog/bin/pip install -q -r "$ROOT/worker/requirements.txt"
(cd "$BUILD" && /tmp/venv-catalog/bin/python build_catalog.py)

cd "$BUILD" && rm -f "$ROOT/dist/lambda.zip" && zip -qr9 "$ROOT/dist/lambda.zip" . -x '*__pycache__*'
echo "dist/lambda.zip creado"

#!/usr/bin/env bash
# Sayrin PrintX - start from the offline package (Linux / macOS)
DIR="$(cd "$(dirname "$0")" && pwd)"
exec "$DIR/python/bin/python3" -s "$DIR/PrintX.pyw" "$@"

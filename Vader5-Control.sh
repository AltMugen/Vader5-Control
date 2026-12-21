#!/bin/sh
set -eu
cd "$(dirname "$0")"
exec .venv/bin/python -B qt/app.py

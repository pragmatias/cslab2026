#!/bin/sh
# One-time setup of a fresh clone: .env from .env.example, and the folders git does not keep.
set -eu
cd "$(dirname "$0")"
[ -f .env ] || cp .env.example .env
mkdir -p data/raw output

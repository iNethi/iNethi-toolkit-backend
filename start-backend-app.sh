#!/usr/bin/env bash

set -euo pipefail

script_dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"

docker compose \
  --project-directory "$script_dir" \
  -f "$script_dir/docker-compose-prod.yml" \
  up -d --build --no-deps app
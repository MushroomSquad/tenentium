#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
rm -rf internal/engine/testdata/golden/fastapi-multitenant-feature-first
rm -rf internal/engine/testdata/golden/fastapi-nontenant-layer-first
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-multitenant-feature-first \
  --project-name acme --framework fastapi --db sqlalchemy-postgres --tenancy=true \
  --layout feature-first --auth authentik --secrets openbao --temporal=false --entities team
go run ./cmd/generator new --target internal/engine/testdata/golden/fastapi-nontenant-layer-first \
  --project-name acme --framework fastapi --db sqlalchemy-postgres --tenancy=false \
  --layout layer-first --auth self-hosted --secrets none --temporal=false

#!/usr/bin/env bash
set -euo pipefail

root_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

(
  cd "$root_dir/backend"
  python -m compileall -q app
  python -m pytest -q
)

(
  cd "$root_dir/frontend"
  npm ci
  npm run build
)

echo "ProofMesh verification passed."

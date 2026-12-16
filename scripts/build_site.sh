#!/usr/bin/env bash
# Monta o site estático em _site/: frontend + pacote do backend Python (roda no navegador via Pyodide).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/_site"
rm -rf "$OUT"
mkdir -p "$OUT"
cp -r "$ROOT/frontend/." "$OUT/"
touch "$OUT/.nojekyll"
find "$OUT" -name __pycache__ -prune -exec rm -rf {} +
python3 - "$ROOT/backend" "$OUT/py/backend.zip" <<'PY'
import os, sys, zipfile
src, dst = sys.argv[1], sys.argv[2]
os.makedirs(os.path.dirname(dst), exist_ok=True)
with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as z:
    z.write(os.path.join(src, "config.py"), "config.py")
    for base, dirs, files in os.walk(os.path.join(src, "app")):
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for f in sorted(files):
            if f.endswith(".py"):
                p = os.path.join(base, f)
                z.write(p, os.path.relpath(p, src))
print("backend.zip:", os.path.getsize(dst), "bytes")
PY

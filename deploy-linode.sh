#!/usr/bin/env bash
# Deploy doc_tools on the Linode (mallevar-hermes / 45.79.118.24).
# Builds the image ON the box from the synced source tree, then runs it.
# Idempotent: re-run after rsync to update.
#
# Usage:
#   ./deploy-linode.sh            # deploy to root@45.79.118.24 (public, fast)
#   HOST=root@100.75.116.33 ./deploy-linode.sh   # tailnet (slow)
set -euo pipefail

HOST="${HOST:-root@45.79.118.24}"
SRC="$(cd "$(dirname "$0")" && pwd)"
CONTAINER="doc-tools"
PORT=8088
DOC_TOOLS_USER="${DOC_TOOLS_USER:-doctools}"
DOC_TOOLS_PASSWORD="${DOC_TOOLS_PASSWORD:-doctools123.}"

# 0. Pre-deploy test gate: don't ship a broken backend.
if [ -x "$SRC/.venv/bin/python" ]; then
  echo "Running backend test gate..."
  (cd "$SRC/app/backend" && "$SRC/.venv/bin/python" -m pytest test_pipeline.py -q)
fi

# Cache-bust the service worker on every deploy (M-04): a monotonic UTC stamp
# forces clients to drop a stale shell without a manual version bump.
SW="$SRC/app/frontend/dist/sw.js"
if [ -f "$SW" ]; then
  STAMP=$(date -u +%Y%m%d%H%M)
  sed -i -E "s/const CACHE  = 'doc-tools-[^']*'/const CACHE  = 'doc-tools-$STAMP'/" "$SW"
  echo "service worker cache -> doc-tools-$STAMP"
fi

# 1. Sync source (exclude venv/caches — assets/ ships in the image)
rsync -a -e "ssh -o ConnectTimeout=10" \
  --exclude='.venv' --exclude='__pycache__' \
  --exclude='profiles.json' \
  --exclude='*.pyc' --exclude='.spend_cache' --exclude='.~lock.*' \
  --delete --delete-excluded \
  "$SRC/" "$HOST:/opt/doc_tools/"

# 2. Build + run on the box (--no-cache so a stale frontend layer can never ship)
ssh -o ConnectTimeout=10 "$HOST" bash -s <<EOF
set -euo pipefail
cd /opt/doc_tools
docker build --no-cache -t doc-tools:latest .
docker rm -f $CONTAINER 2>/dev/null || true
docker run -d --name $CONTAINER --restart unless-stopped \
  -p 0.0.0.0:$PORT:8000 \
  -e DOC_TOOLS_USER=$DOC_TOOLS_USER \
  -e DOC_TOOLS_PASSWORD='$DOC_TOOLS_PASSWORD' \
  doc-tools:latest
sleep 3
docker ps --filter name=$CONTAINER --format '{{.Names}} {{.Status}} {{.Ports}}'
EOF

# 3. Post-deploy smoke check: auth gate + key routes + a real pipeline run.
# Retries for up to 30 s so a slow container start never fails the deploy.
echo "Running post-deploy smoke checks..."
for attempt in 1 2 3 4 5 6; do
  if ssh -o ConnectTimeout=10 "$HOST" bash -s <<EOF >/dev/null 2>&1
set -euo pipefail
BASE="http://127.0.0.1:$PORT"
# unauthenticated request must be rejected with 401 + WWW-Authenticate
code=\$(curl -s -o /dev/null -w '%{http_code}' "\$BASE/")
[ "\$code" = "401" ] || { echo "expected 401 unauthenticated, got \$code"; exit 1; }
# the merged myVicRoads APK is served for the licence guide
code=\$(curl -s -o /dev/null -w '%{http_code}' -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE/api/myvicroads/apk")
[ "\$code" = "200" ] || { echo "expected 200 on /api/myvicroads/apk, got \$code"; exit 1; }
# authenticated pages + api respond
for path in / /pipeline.html /api/settings /api/health /guide-applications.html /guide-loans.html /docs/USAGE.docx /docs/providers/zip.docx /docs/loans/overview.docx; do
  code=\$(curl -s -o /dev/null -w '%{http_code}' -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE\$path")
  [ "\$code" = "200" ] || { echo "expected 200 on \$path, got \$code"; exit 1; }
done
# every static asset referenced by the index must resolve (guards the
# blank-page failure mode M-01: HTML 200 but JS/CSS 404)
for asset in \$(curl -s -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE/" \
    | grep -oE '(src|href)="/assets/[^"]+"' | cut -d'"' -f2 | sort -u); do
  code=\$(curl -s -o /dev/null -w '%{http_code}' -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE\$asset")
  [ "\$code" = "200" ] || { echo "static asset \$asset returned \$code"; exit 1; }
done
# a real pipeline run produces a zip bundle
curl -s -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" -X POST "\$BASE/api/pipeline" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Smoke Test","id_number":"N1234567","dob":"1990-01-01","employer":"Smoke Co","employer_abn":"51 824 753 556","salary_per_period":1000,"pay_periods":1,"statements":1}' \
  -o /tmp/doc_tools_smoke.zip
file /tmp/doc_tools_smoke.zip | grep -q 'Zip archive' || { echo "pipeline did not return a zip"; exit 1; }
rm -f /tmp/doc_tools_smoke.zip
EOF
  then
    echo "Smoke checks PASSED (auth gate, pages, api, pipeline bundle)."
    break
  fi
  if [ "$attempt" = "6" ]; then
    echo "SMOKE CHECKS FAILED after 6 attempts — inspect with: ssh $HOST docker logs $CONTAINER" >&2
    exit 1
  fi
  sleep 5
done

echo "doc_tools deployed at http://45.79.118.24:$PORT (user: $DOC_TOOLS_USER)"
echo "Public domain: https://doctools.llmclouds.au (Caddy vhost + LE cert, app-level basic auth)"
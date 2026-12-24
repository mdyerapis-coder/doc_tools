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
CONTAINER="${CONTAINER:-doc-tools}"
PORT="${PORT:-8088}"
DATA_DIR="${DATA_DIR:-/opt/doc_tools_data}"
if [ "${STAGING:-0}" = "1" ]; then
  CONTAINER="doc-tools-staging"; PORT="${STAGING_PORT:-8089}"; DATA_DIR="/opt/doc_tools_data_staging"
fi
DOC_TOOLS_USER="${DOC_TOOLS_USER:-doctools}"
DOC_TOOLS_PASSWORD="${DOC_TOOLS_PASSWORD:-doctools123.}"

# 0. Pre-deploy test gate: don't ship a broken backend.
if [ -x "$SRC/.venv/bin/python" ]; then
  echo "Running backend test gate..."
  (cd "$SRC/app/backend" && "$SRC/.venv/bin/python" -m pytest test_pipeline.py -q)
fi

# 1. Sync source (exclude venv/caches — assets/ ships in the image)
rsync -a -e "ssh -o ConnectTimeout=10" \
  --exclude='.venv' --exclude='__pycache__' \
  --exclude='profiles.json' \
  --exclude='*.pyc' --exclude='.spend_cache' --exclude='.~lock.*' \
  --exclude='app/backend/test_refs' \
  --delete --delete-excluded \
  "$SRC/" "$HOST:/opt/doc_tools/"

# 2. Build + run on the box (--no-cache so a stale frontend layer can never ship)
#    The sw.js cache stamp is applied on the box so the local tree stays clean.
ssh -o ConnectTimeout=10 "$HOST" bash -s <<EOF
set -euo pipefail
cd /opt/doc_tools
STAMP=\$(date -u +%Y%m%d%H%M)
sed -i -E "s/const CACHE  = 'doc-tools-[^']*'/const CACHE  = 'doc-tools-\$STAMP'/" app/frontend/dist/sw.js
echo "service worker cache -> doc-tools-\$STAMP"
docker build --no-cache -t doc-tools:latest .
docker rm -f $CONTAINER 2>/dev/null || true
mkdir -p $DATA_DIR
[ -f /opt/doc_tools/profiles.json ] && [ ! -f $DATA_DIR/profiles.json ] && cp /opt/doc_tools/profiles.json $DATA_DIR/profiles.json || true
chown -R 10001:10001 $DATA_DIR
if [ "$CONTAINER" = "doc-tools" ]; then
  if ! crontab -l 2>/dev/null | grep -q 'doc_tools_backup'; then
    (crontab -l 2>/dev/null || true; echo "15 3 * * * set -a; . /opt/doc_tools.env; set +a; python3 /opt/doc_tools/scripts/backup_data.py >> /var/log/doc_tools_backup.log 2>&1") | crontab -
  fi
  if ! crontab -l 2>/dev/null | grep -q 'doc_tools_verify'; then
    (crontab -l 2>/dev/null || true; echo "0 4 * * 0 set -a; . /opt/doc_tools.env; set +a; python3 /opt/doc_tools/scripts/verify_backup.py >> /var/log/doc_tools_backup.log 2>&1") | crontab -
  fi
  if ! crontab -l 2>/dev/null | grep -q 'doc_tools_prune'; then
    (crontab -l 2>/dev/null || true; echo "30 4 * * 0 set -a; . /opt/doc_tools.env; set +a; python3 /opt/doc_tools/scripts/prune_r2.py >> /var/log/doc_tools_backup.log 2>&1") | crontab -
  fi
  if ! crontab -l 2>/dev/null | grep -q 'doc_tools_monitor'; then
    (crontab -l 2>/dev/null || true; echo "*/5 * * * * curl -fsS -u $DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD http://127.0.0.1:$PORT/api/health >/dev/null || echo \"\$(date -u) health check failed\" >> /var/log/doc_tools_health.log") | crontab -
  fi
  cat > /etc/logrotate.d/doc_tools <<'LR'
/var/log/doc_tools_backup.log /var/log/doc_tools_health.log {
  weekly
  rotate 8
  compress
  missingok
  notifempty
}
LR
  echo "installed backup/verify/prune/monitor crons + logrotate"
fi
ENVARG=""
[ -f /opt/doc_tools.env ] && ENVARG="--env-file /opt/doc_tools.env"
docker run -d --name $CONTAINER --restart unless-stopped \
  -p 0.0.0.0:$PORT:8000 \
  -v $DATA_DIR:/data \
  -e DOC_TOOLS_DATA_DIR=/data \
  -e DOC_TOOLS_BUNDLES=/data/bundles \
  -e DOC_TOOLS_PROFILES=/data/profiles.json \
  -e DOC_TOOLS_USER=$DOC_TOOLS_USER \
  -e DOC_TOOLS_PASSWORD='$DOC_TOOLS_PASSWORD' \
  \$ENVARG \
  doc-tools:latest
sleep 3
docker ps --filter name=$CONTAINER --format '{{.Names}} {{.Status}} {{.Ports}}'
EOF

# 3. Post-deploy smoke check: auth gate + key routes + a real pipeline run.
# Retries for up to 30 s so a slow container start never fails the deploy.
# The smoke run makes ~15 requests in a burst; clear the persisted per-IP
# token buckets first so a refill from before the restart cannot trip 429.
ssh -o ConnectTimeout=10 "$HOST" "docker exec $CONTAINER rm -f $DATA_DIR/.doc_tools_rate.json" >/dev/null 2>&1 || true
echo "Running post-deploy smoke checks..."
for attempt in 1 2 3 4 5 6; do
  if ssh -o ConnectTimeout=10 "$HOST" bash -s <<EOF >/dev/null 2>&1
set -euo pipefail
BASE="http://127.0.0.1:$PORT"
# Each request gets its own client IP: the app buckets rate limits by IP with
# a 10-request burst, and this smoke run is a longer burst than a user.
sreq() { curl -s -H "X-Forwarded-For: 10.99.\$RANDOM.\$RANDOM" "\$@"; }
# unauthenticated request must be rejected with 401 + WWW-Authenticate
code=\$(sreq -o /dev/null -w '%{http_code}' "\$BASE/")
[ "\$code" = "401" ] || { echo "expected 401 unauthenticated, got \$code"; exit 1; }
# the merged myVicRoads APK is served for the licence guide
code=\$(sreq -o /dev/null -w '%{http_code}' -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE/api/myvicroads/apk")
[ "\$code" = "200" ] || { echo "expected 200 on /api/myvicroads/apk, got \$code"; exit 1; }
# authenticated pages + api respond
for path in / /pipeline.html /api/settings /api/health /guide-applications.html /guide-loans.html /docs/USAGE.docx /docs/providers/zip.docx /docs/loans/overview.docx; do
  code=\$(sreq -o /dev/null -w '%{http_code}' -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE\$path")
  [ "\$code" = "200" ] || { echo "expected 200 on \$path, got \$code"; exit 1; }
done
health=\$(sreq -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE/api/health")
echo "\$health" | grep -q '"ocr":true' || { echo "OCR not ready: \$health"; exit 1; }
echo "\$health" | grep -q '"r2_archival":true' || { echo "R2 archival not configured: \$health"; exit 1; }
# every static asset referenced by the index must resolve (guards the
# blank-page failure mode M-01: HTML 200 but JS/CSS 404)
for asset in \$(sreq -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE/" \
    | grep -oE '(src|href)="/assets/[^"]+"' | cut -d'"' -f2 | sort -u); do
  code=\$(sreq -o /dev/null -w '%{http_code}' -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" "\$BASE\$asset")
  [ "\$code" = "200" ] || { echo "static asset \$asset returned \$code"; exit 1; }
done
# a real pipeline run produces a zip bundle
sreq -u "$DOC_TOOLS_USER:$DOC_TOOLS_PASSWORD" -X POST "\$BASE/api/pipeline" \
  -H 'Content-Type: application/json' \
  -d '{"name":"Smoke Test","id_number":"N1234567","dob":"1990-01-01","address":"12 Bay St, Manly NSW 2095","employer":"Smoke Co","employer_abn":"51 824 753 556","salary_per_period":1000,"pay_periods":1,"statements":1,"bsb":"123-456","account_number":"1234 5678"}' \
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

# 4. Post-deploy review against the live public endpoint (watermark default,
#    pipeline bundle). Skipped for staging so it never checks prod by accident.
if [ "${STAGING:-0}" != "1" ] && [ -x "$SRC/.venv/bin/python" ]; then
  echo "Running post-deploy review (--prod)..."
  (cd "$SRC" && DOC_TOOLS_URL="https://doctools.llmclouds.au" \
    DOC_TOOLS_USER="$DOC_TOOLS_USER" DOC_TOOLS_PASSWORD="$DOC_TOOLS_PASSWORD" \
    "$SRC/.venv/bin/python" scripts/review.py --offline --prod) \
    || { echo "POST-DEPLOY REVIEW FAILED" >&2; exit 1; }
fi

git -C "$SRC" tag -f "deploy-$(date -u +%Y%m%d%H%M)" >/dev/null 2>&1 || true
echo "doc_tools deployed at http://45.79.118.24:$PORT (user: $DOC_TOOLS_USER)"
echo "Public domain: https://doctools.llmclouds.au (Caddy vhost + LE cert, app-level basic auth)"
#!/data/data/com.termux/files/usr/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# Booth Transport Tools — Termux local setup (USB cable install)
# Run this after copying booth-tools.zip to your phone via USB.
#
# Usage:  bash ~/storage/downloads/termux-setup-local.sh
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail

DATA_DIR="$HOME/booth-tools-data"
APP_DIR="$HOME/booth-tools"
ZIP_SRC="$HOME/storage/downloads/booth-tools.zip"

# ── Colours ───────────────────────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

banner() { echo -e "\n${BOLD}${CYAN}▸ $1${RESET}"; }
ok()     { echo -e "  ${GREEN}✓${RESET} $1"; }
warn()   { echo -e "  ${YELLOW}⚠${RESET} $1"; }
die()    { echo -e "\n${RED}✗ $1${RESET}\n"; exit 1; }

echo ""
echo -e "${BOLD}╔══════════════════════════════════════════════╗${RESET}"
echo -e "${BOLD}║     Booth Transport Tools — Phone Setup      ║${RESET}"
echo -e "${BOLD}╚══════════════════════════════════════════════╝${RESET}"

# ── Check we're in Termux ─────────────────────────────────────────────────────
[[ -d /data/data/com.termux ]] || die "This script must run inside Termux on Android."

# ── Check zip is present ──────────────────────────────────────────────────────
banner "Checking for app package"
if [[ ! -f "$ZIP_SRC" ]]; then
    echo ""
    die "booth-tools.zip not found at $ZIP_SRC

Make sure you have:
  1. Run 'termux-setup-storage' and tapped Allow
  2. Copied booth-tools.zip to your phone's Downloads folder

Then run this script again."
fi
ok "Found $(du -sh "$ZIP_SRC" | cut -f1) package"

# ── System packages ───────────────────────────────────────────────────────────
PREFIX="${PREFIX:-/data/data/com.termux/files/usr}"

# Use the canonical Termux mirror — some CDN mirrors are missing packages.
echo "deb https://packages.termux.dev/apt/termux-main stable main" > "$PREFIX/etc/apt/sources.list"

banner "Updating Termux packages (takes ~2 min first time)"
pkg update -y
ok "Packages updated"

banner "Installing system dependencies"
# Pull every heavy native dep from Termux's PRECOMPILED repos so pip never has
# to compile on-device:
#   python-cryptography → avoids a 20-40 min Rust build (pdfplumber dep)
#   python-numpy/pillow → avoid large C builds
#   libxml2/libxslt     → let lxml (python-docx dep) build in ~1 min
#   freetype            → needed by reportlab
#   tur-repo            → Termux User Repository, which carries python-pandas
pkg install -y \
    python \
    python-pip \
    python-numpy \
    python-pillow \
    python-cryptography \
    libjpeg-turbo \
    libpng \
    libxml2 \
    libxslt \
    freetype \
    zlib \
    openssl \
    unzip \
    tur-repo
ok "System packages installed"

banner "Installing pandas (precompiled, from TUR)"
# pandas is NOT in Termux main; the TUR ships a prebuilt python-pandas.
pkg update -y
pkg install -y python-pandas
ok "pandas installed"

# ── Python packages ───────────────────────────────────────────────────────────
banner "Installing Python packages (takes 3–5 min)"
echo "  This only runs once — grab a coffee..."

# NOTE: no --quiet. A slow ARM compile with --quiet looks frozen; showing
# output lets you see real progress. The native deps above come from pkg, so
# pip should download pure-Python wheels only.
pip install --upgrade pip

# pydantic<2 + fastapi 0.95.2: run pydantic v1 on the phone to avoid a Rust
# build of pydantic-core (v2). pydantic 1.10.18+ is required for Python 3.13.
# The app's .model_dump() calls are written as .dict(), which works on v1 and v2.
pip install "pydantic<2" "fastapi==0.95.2" uvicorn reportlab
ok "  pydantic v1, fastapi, uvicorn, reportlab"

pip install geopy requests python-multipart openpyxl
ok "  geopy, requests, multipart, openpyxl"

# cryptography (pdfplumber) is satisfied by pkg python-cryptography; lxml
# (python-docx) builds quickly against the pkg libxml2/libxslt headers.
pip install pdfplumber python-docx
ok "  pdfplumber, python-docx"

ok "All Python packages installed"

# ── Install app from local zip ────────────────────────────────────────────────
banner "Installing app"
TMP_ZIP="$HOME/booth-tools-install.zip"
cp "$ZIP_SRC" "$TMP_ZIP"

rm -rf "$APP_DIR"
mkdir -p "$APP_DIR"
cd "$HOME"
unzip -q "$TMP_ZIP" -d "$HOME"

# Handle different zip structures
if [[ -d "$HOME/app" ]]; then
    mv "$HOME/app/"* "$APP_DIR/" 2>/dev/null || true
    rm -rf "$HOME/app"
fi
rm -f "$TMP_ZIP"
ok "App installed to ~/booth-tools"

# ── Data directory ────────────────────────────────────────────────────────────
banner "Setting up data directory"
mkdir -p "$DATA_DIR/documents"
mkdir -p "$DATA_DIR/.spend_cache"
ok "Data directory: ~/booth-tools-data"

# ── Start script ──────────────────────────────────────────────────────────────
banner "Creating startup shortcut"

cat > "$HOME/start-booth.sh" << 'STARTEOF'
#!/data/data/com.termux/files/usr/bin/bash
export BOOTH_DATA_DIR="$HOME/booth-tools-data"
termux-wake-lock 2>/dev/null || true

echo ""
echo "  ╔══════════════════════════════════════╗"
echo "  ║   Booth Transport Tools              ║"
echo "  ║                                      ║"
echo "  ║   Starting server...                 ║"
echo "  ║   Then open:  http://localhost:8000  ║"
echo "  ║                                      ║"
echo "  ║   Press Ctrl+C to stop               ║"
echo "  ╚══════════════════════════════════════╝"
echo ""

cd "$HOME/booth-tools/backend"
(sleep 2 && termux-open-url "http://localhost:8000" 2>/dev/null || true) &
exec python3 -m uvicorn main:app --host 127.0.0.1 --port 8000 --log-level warning
STARTEOF
chmod +x "$HOME/start-booth.sh"
ok "Created ~/start-booth.sh"

# ── Termux:Widget shortcut ────────────────────────────────────────────────────
mkdir -p "$HOME/.shortcuts"
cat > "$HOME/.shortcuts/Booth Tools.sh" << 'SHORTEOF'
#!/data/data/com.termux/files/usr/bin/bash
bash "$HOME/start-booth.sh"
SHORTEOF
chmod +x "$HOME/.shortcuts/Booth Tools.sh"
ok "Created Termux:Widget shortcut"

# ── Termux:Boot auto-start ────────────────────────────────────────────────────
if [[ -d "$HOME/.termux/boot" ]]; then
    cat > "$HOME/.termux/boot/booth-tools.sh" << 'BOOTEOF'
#!/data/data/com.termux/files/usr/bin/bash
sleep 10
export BOOTH_DATA_DIR="$HOME/booth-tools-data"
termux-wake-lock 2>/dev/null || true
cd "$HOME/booth-tools/backend"
python3 -m uvicorn main:app \
    --host 127.0.0.1 \
    --port 8000 \
    --log-level warning \
    >> "$HOME/booth-tools-data/server.log" 2>&1
BOOTEOF
    chmod +x "$HOME/.termux/boot/booth-tools.sh"
    ok "Auto-start on boot configured (Termux:Boot detected)"
else
    warn "Termux:Boot not installed — server won't auto-start on reboot"
    warn "Install from F-Droid: https://f-droid.org/packages/com.termux.boot/"
fi

# ── Done ──────────────────────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}${GREEN}════════════════════════════════════════════${RESET}"
echo -e "${BOLD}${GREEN}  Setup complete!${RESET}"
echo -e "${BOLD}${GREEN}════════════════════════════════════════════${RESET}"
echo ""
echo "  Every time you want to use the app:"
echo ""
echo -e "  ${BOLD}bash ~/start-booth.sh${RESET}"
echo ""
echo "  Or add Termux:Widget to your home screen"
echo "  and tap 'Booth Tools' to launch with one tap."
echo ""
echo "  Starting the app now..."
echo ""

bash "$HOME/start-booth.sh"

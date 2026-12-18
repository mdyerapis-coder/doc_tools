#!/data/data/com.termux/files/usr/bin/bash
# Booth Transport Tools — start script (included in the app bundle)
# This is copied to ~/start-booth.sh during setup.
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

════════════════════════════════════════════════════════════════
  BOOTH TRANSPORT TOOLS — DELIVERY PACKAGE
  Version 1.2.0
════════════════════════════════════════════════════════════════

This folder contains installers for every platform.
Pick the one that matches your device.

  PLATFORM       FILE                          GUIDE
  ─────────────────────────────────────────────────────────────
  Windows        booth-tools-windows.zip       README-Windows (inside zip)
  Mac            booth-tools-mac.zip           README-Mac (inside zip)
  Android (APK)  booth-tools.apk               See below
  Android (USB)  booth-tools.zip               See below
  Linux          booth-tools_1.2.0_all.deb     See below
  iPhone/iPad    (no install needed)           README-iOS.txt

────────────────────────────────────────────────────────────────
  WHAT'S IN THIS FOLDER
────────────────────────────────────────────────────────────────

  booth-tools-windows.zip   Windows installer package
  booth-tools-mac.zip       Mac installer package
  booth-tools.apk           Android app (tap to install)
  booth-tools.zip           Android Termux bundle (USB method)
  booth-tools_1.2.0_all.deb Linux desktop installer (.deb)
  termux-setup-local.sh     Android setup script (USB)
  termux-setup.sh           Android setup script (WiFi)
  send-to-phone.sh          USB transfer helper (run on Linux laptop)
  build-for-termux.sh       WiFi transfer helper (run on Linux laptop)
  README.txt                This file
  README-iOS.txt            iPhone/iPad options guide

────────────────────────────────────────────────────────────────
  OPTION 1 — WINDOWS
  File: booth-tools-windows.zip
────────────────────────────────────────────────────────────────

  1. Extract booth-tools-windows.zip
  2. Double-click install.bat (right-click → Run as administrator
     if prompted)
  3. Follow the on-screen steps — installs Python packages and
     creates a Desktop shortcut

  Every time after: double-click "Booth Tools" on your Desktop.
  See README-Windows.txt inside the zip for full details.

────────────────────────────────────────────────────────────────
  OPTION 2 — MAC
  File: booth-tools-mac.zip
────────────────────────────────────────────────────────────────

  1. Extract booth-tools-mac.zip
  2. Double-click install.command
     (if blocked: right-click → Open → Open)
  3. Follow the on-screen steps — installs packages and creates
     a "Booth Tools" shortcut on your Desktop

  Every time after: double-click "Booth Tools" on your Desktop.
  See README-Mac.txt inside the zip for full details.

────────────────────────────────────────────────────────────────
  OPTION 3 — ANDROID APK  (easiest for phone)
  File: booth-tools.apk
────────────────────────────────────────────────────────────────

Prerequisites:
  • Android phone with Termux installed (from F-Droid, NOT Play Store)
    https://f-droid.org/packages/com.termux/
  • Termux must have had booth-tools set up at least once
    (see Option 2 or 3 below)

First-time setup (one-off, do this in Termux):
  1. Open Termux on your phone
  2. Run:
       mkdir -p ~/.termux
       echo 'allow-external-apps = true' >> ~/.termux/termux.properties
  3. Force-stop Termux and reopen it

Install the APK:
  1. Copy booth-tools.apk to your phone
  2. Tap the file to install (allow "Install unknown apps" if prompted)
  3. Find "Booth Tools" in your app drawer and tap it

What happens:
  • App opens, starts the Python server automatically via Termux
  • Loading screen appears for ~3 seconds
  • App opens at http://localhost:8000 in a WebView
  • If server isn't ready, tap Retry

Every time after:
  Just tap the Booth Tools icon — that's it.

────────────────────────────────────────────────────────────────
  OPTION 4 — USB CABLE INSTALL  (no WiFi needed)
  Files: send-to-phone.sh + termux-setup-local.sh
────────────────────────────────────────────────────────────────

Prerequisites:
  • Linux laptop with this folder
  • USB cable
  • Android phone with Termux installed (F-Droid)

Step 1 — Run on your laptop:
  bash send-to-phone.sh

  This copies booth-tools.zip and termux-setup-local.sh to
  your phone's Downloads folder automatically.
  (Uses ADB if USB debugging is on, otherwise prompts for MTP)

Step 2 — Run in Termux on your phone:
  termux-setup-storage
  (tap Allow when prompted)

  bash ~/storage/downloads/termux-setup-local.sh
  (takes 5–10 min first time — installs Python + all packages)

Step 3 — Every time after:
  bash ~/start-booth.sh

  Then open http://localhost:8000 in your browser.
  Or tap the Termux:Widget "Booth Tools" shortcut from your
  home screen.

────────────────────────────────────────────────────────────────
  OPTION 5 — WiFi INSTALL  (laptop and phone on same network)
  Files: build-for-termux.sh + termux-setup.sh
────────────────────────────────────────────────────────────────

Prerequisites:
  • Linux laptop and Android phone on the same WiFi
  • Termux installed on phone (F-Droid)
  • Node.js and npm on laptop

Step 1 — Run on your laptop:
  bash build-for-termux.sh

  Builds the app, starts a local file server, and prints a
  single command to paste into Termux.

Step 2 — Paste the printed command into Termux on your phone:
  (it looks like this — use the actual IP shown on screen)
  curl -fsSL http://192.168.x.x:8787/termux-setup.sh | bash -s http://192.168.x.x:8787

  Keep your laptop terminal open until the phone finishes.

Step 3 — Every time after:
  bash ~/start-booth.sh

────────────────────────────────────────────────────────────────
  OPTION 6 — LINUX DESKTOP  (.deb package)
  File: booth-tools_1.2.0_all.deb
────────────────────────────────────────────────────────────────

Prerequisites:
  • Ubuntu / Debian Linux (or any dpkg-based distro)
  • Node.js, npm, Python 3, pip

Install:
  sudo dpkg -i booth-tools_1.2.0_all.deb

Run:
  booth-tools

  Or find "Booth Transport Tools" in your applications menu.
  Opens at http://localhost:8000 in your default browser.

Uninstall:
  sudo dpkg -r booth-tools

────────────────────────────────────────────────────────────────
  TROUBLESHOOTING
────────────────────────────────────────────────────────────────

APK won't install:
  → Enable "Install from unknown sources" in Android Settings
    → Apps → Special app access → Install unknown apps

APK opens but shows "Server not running":
  → Open Termux and run: bash ~/start-booth.sh
  → Then tap Retry in the app

Termux setup fails on Python packages:
  → Make sure you're using Termux from F-Droid (not Play Store)
  → The Play Store version has outdated packages

App data is stored at:
  ~/booth-tools-data/          (Termux / Android)
  ~/booth-tools-data/          (Linux)
  documents/                   uploaded payslips
  .spend_cache/                saved spend data

────────────────────────────────────────────────────────────────
  BOOTH TRANSPORT TOOLS v1.2.0
  Built for Booth Transport internal use
════════════════════════════════════════════════════════════════

────────────────────────────────────────────────────────────────
  TESTS
────────────────────────────────────────────────────────────────

Backend tests (run from app/backend):
  cd app/backend
  python -m pytest test_pipeline.py -q

GitHub Actions CI (.github/workflows/ci.yml) runs the same test
suite on ubuntu-latest with Python 3.12 on every push and pull
request.

Deploy gate: deploy-linode.sh runs the backend test suite before
rsyncing to the server and exits on failure, so broken code is
never deployed.

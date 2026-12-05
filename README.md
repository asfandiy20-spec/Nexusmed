# NexusMD EMR v5
Offline-first clinic EMR (HTML/JS, IndexedDB) + PWA + Capacitor Android wrapper.

Layout: `index.html`, `css/styles.css`, `js/app.js` (core), `js/extensions.js` (v4+ features), `sw.js`, `manifest.json`, `tests/e2e.py`, `build-apk.sh`.

Run locally: `python3 -m http.server 8080` then open http://localhost:8080
Test: `pip install playwright && playwright install chromium && python3 tests/e2e.py && python3 tests/biometric.py && python3 tests/card.py && python3 tests/roles.py && python3 tests/mobile.py` (card tests also need `opencv-python numpy`)
Biometrics: `js/biometric.js` (WebAuthn in browser/PWA over https or localhost; native prompt in the APK via @aparajita/capacitor-biometric-auth). Enable per user under My Account.
First run: the app shows a setup screen that creates the clinic and its first physician (no default accounts). Only the physician can add staff, assign roles (on recorded competency), disable accounts and reset passwords.

NOT included: server-side auth/sync, clinical sign-off of dosing rules.

Patient ID card: `js/card.js` — CR80 PVC front/back, QR = ≤450-byte readable emergency summary (snapshot; reissue after new visits). `js/qrcode.js` was extended to QR versions 1–40.

Files: js/roles.js (staff, roles, competency, rules sign-off), js/setup.js (first-run wizard, production mode).
NOT included: server backend/sync, Urdu/Pashto UI, SMS gateway, DHIS2 push — see notes in the project summary.
Phone layout: css/styles.css (bottom section) + js/mobile.js — slide-out menu, bottom-sheet dialogs, tables that scroll inside their card.
Safety layer: js/safety.js — real device status, idle auto-lock, privacy shield, duplicate-patient warning, hash-chained audit log. Password policy: passwordProblem() in js/app.js.
Phone/PWA note: biometrics, camera scanning and install-as-app need https:// (or localhost); a file opened from the phone's storage (content://) cannot use them.

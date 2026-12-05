# Putting NexusMD on https (GitHub Pages, free)

1. Create a GitHub account (use a dedicated one for the clinic) and a NEW public repository named e.g. `nexusmd`.
2. Upload everything from this folder to the repository root (index.html, css/, js/, sw.js, manifest.json, icons, .nojekyll).
   On a phone: github.com → repository → Add file → Upload files (the folders css/ and js/ must be uploaded too — easiest from a computer).
3. Settings → Pages → Source: "Deploy from a branch" → Branch: main, folder: / (root) → Save.
4. After about a minute the app is at https://<username>.github.io/nexusmd/
5. On the Android phone, open that address in Chrome → menu ⋮ → "Install app" / "Add to Home screen".

Notes
- Patient data is stored only in each device's browser. Nothing is uploaded to GitHub.
- Browser storage is per web address (origin). Do not publish other sites under the same <username>.github.io.
- Updating: replace the files and bump CACHE in sw.js (e.g. nexusmd-v5-7) so phones fetch the new version.
- Back up before moving to a new address: data does not follow you to a different address.

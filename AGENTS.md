# P-Booth — coding-agent instructions and handoff

Read this file first. The user may provide only the repository link and say "start work". That is sufficient context: continue this project from its current implementation, do not start over or ask the user to repeat information already here. Read README.md, LIGHTROOM.md, config.example.toml and relevant source/tests before edits.

## Mission

Build an event-ready, **local-first automated DSLR photo booth for a college hackathon**, operated by one person (the society's Media Head). The goal is minimum work at the event, not maximum feature count. The operator selects a team, takes landscape group shots, Lightroom applies a preconfigured look and exports edited JPEGs, P-Booth creates branded deliverables, and the team scans one QR to download its gallery. The solution should work without internet and optionally support downloads from different internet networks.

## Known user equipment and constraints

- Canon EOS 1200D, kit lens, USB data cable + planned extension, stationary backdrop and controlled lighting. The camera should shoot **RAW / CR2**, not in-camera JPEG for the primary workflow.
- Windows laptop is the primary host. Python 3.11+ (3.12 recommended), PowerShell and a project-local .venv; Linux/macOS setup also exists.
- Spare **Redmi 4A** Android phone is a dedicated QR/preview screen, not a second workstation. It does not support wireless debugging. Do not require this feature: normal browser Wi-Fi and wired USB debugging/ADB reverse are the accepted methods.
- User already knows basic Python, Git, Docker, backend/cloud, ADB and Lightroom. Prefer straightforward, reproducible steps rather than adding an unnecessary framework, native mobile app, cloud database or paid service.
- Real event name, sponsor logos, Canva assets, registration CSV, venue network/IP, exact Lightroom version and phone OS/browser are not available yet. Use configurable placeholders/synthetic data. Do not assume or invent actual names, sponsors or participants.
- Physical testing, camera connection, Lightroom installation/preset/plugin selection, real paths and phone setup are deferred until after exams. Do not claim they have been physically verified or block software work on them.

## Required behaviour / decisions (preserve these)

1. RAW capture → Lightroom Classic preset (skin tones, WB, exposure, colour correction, lens corrections) → **rendered sRGB JPEGs** → dedicated configurable export inbox. Lightroom edits are non-destructive; never pass CR2 or XMP to Pillow as though edited pixels were available.
2. Lightroom integration is a filesystem interface for now. Document EOS Utility + Lightroom Auto Import as fallback, native tether where supported, optional third-party auto-export plugin and reliable one-click Export with Previous. Do not attempt to manipulate an actual Lightroom catalog or camera on a remote agent environment.
3. Keep clean full-resolution exported JPEG bytes unchanged; create sponsor-branded social post (1080 × 1350), Story (1080 × 1920), optional Hacker Team ID (1600 × 1000, one per session). Landscape photos must stay intact: contain/fill unused area with typography/branding, never stretch, stack people or crop faces. User plans Canva layouts later. Sponsor branding applies only to derivatives, not clean exports.
4. Every team has one unguessable persistent gallery token. Before/after revisits append to the same team gallery. Optional before/after sessions; no live slideshow unless explicitly requested.
5. Operator can import UTF-8 CSV with team_id,team_name, select registered team or scan team check-in code (PBOOTH:TEAM-ID / plain ID). Check-in QR is NOT the download QR. Use examples/teams.csv for synthetic testing, do not require a real CSV.
6. Keep a single explicitly active session, expected JPEG count and stable-file checks. No photo may be published until session is completed. Reject pending stale/extra exports before starting another team; do not auto-route based solely on timing if delayed exports can mix teams.
7. Spare phone shows current finished team's QR + preview, auto-refresh, full-screen mode. It stays read-only in normal operation. If using USB, same display UI over adb reverse; Wi-Fi display does not need ADB. Participant QR must encode the **participant-reachable** origin, not the phone's 127.0.0.1.
8. Default offline LAN delivery from host files. Participants need network reachability to the laptop (same Wi-Fi or routed LAN). To deliver across mobile data/other networks, optionally configure a public HTTPS gallery-only tunnel. No cloud files or hosted DB required. Do not enable a public tunnel automatically; test with synthetic data, use a stable named tunnel for real large events only with organizer consent.
9. Keep periodic automatic backups, including SQLite team tokens, original exported JPEGs and derivatives. Backup should support an external drive; backup on same disk is convenience, not disaster recovery. Protect actual RAWs separately.
10. No manual editing per image: Lightroom preset plus occasional quality review, one export/finish action; automation should do branding, file routing and distribution.

## Architecture and file map

- run.py: entry point, watcher thread, periodic backup, Waitress servers.
- booth.py: config, SQLite state, sessions, registration CSV, stable JPEG importer, duplicate guard, backup, QR generation, Flask HTTP endpoints and access restrictions.
- branding.py: Pillow rendering, fit/contain, logo and event text placement.
- templates/admin.html: local operator UI, CSV import, check-in lookup/QR webcam and session workflow.
- templates/display.html: spare phone preview/QR, polling and fullscreen/wake-lock fallback.
- templates/gallery.html: team-only mobile download gallery; clean/social/story/ID and ZIP.
- templates/base.html and static/style.css: shared offline UI; no CDN or external fonts.
- config.example.toml: non-secret config. config.toml is local, ignored by git.
- requirements.txt: runtime dependencies (Flask, Pillow, qrcode, Waitress, OpenCV headless). requirements-dev.txt adds pytest.
- setup.ps1 / setup.sh: create local .venv, install requirements, copy example config only if missing.
- demo.py: synthetic JPEGs for a no-camera demo.
- examples/teams.csv: synthetic registration fixture.
- tests/test_booth.py: automated behavioural/security tests.
- assets/sponsors/README.md: add approved logos in assets/sponsors/; optional assets/event-logo.png. Branding files are ignored by default.
- README.md: end-to-end setup, operation, network options, restoration and troubleshooting.
- LIGHTROOM.md: manual + optional auto-export integration and physical rehearsal checklist.

### Runtime boundaries

- Operator: http://127.0.0.1:8000 (loopback checks + CSRF for mutation).
- Local screen: http://LAPTOP-LAN-IP:8000/display/SECRET, or http://127.0.0.1:8000/display/SECRET on the USB-forwarded phone.
- Participant links: /g/<random-token> and individual photos/ZIP. The display and gallery use relative local routes; QR uses configured public_url.
- Internet tunnel target: http://127.0.0.1:8001, restricted to GET/HEAD gallery routes and static files. **Never tunnel port 8000** or expose operator/check-in/status/display endpoints publicly.
- display_url is independent of public_url; keep them separate in public mode. QR links are bearer secrets, not authenticated user accounts.
- incoming/ is the disposable Lightroom JPEG export inbox. data/ is the live SQLite/photos/archived exports/staging storage; backup/ is a separate configurable mirror. Never put either output directory inside the inbox. Never modify RAW photos or read actual participants' personal files.
- Do not add uploaded or real event photos, local paths, databases, credentials, tokens, .venv, logs or backups to git. Keep secrets out of UI logs/screenshots and use synthetic demo data.

## Getting started (agent)

1. Inspect branch status and current files first. Preserve user edits; do not force-push or reset unrelated work.
2. Create/use a local venv. On Windows use:
   - py -3 -m venv .venv
   - .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
   - .\.venv\Scripts\python.exe -m pytest -q
   - .\.venv\Scripts\python.exe run.py
   On Linux/macOS: bash setup.sh; .venv/bin/python -m pytest -q; .venv/bin/python run.py.
3. Use a temporary config/data/inbox/backup directory for test runs; avoid participant data. Start a demo team in the operator UI, run demo.py --count 2 with the same --config if applicable, finish once 2/2, visit the display and download ZIP.
4. Inspect the test failures, fix bugs within scope, add regression tests for changes. Test on Windows-compatible paths and use standard-library paths, not shell-specific tricks.
5. Do not add new dependencies without updating requirements.txt/setup docs and verifying the venv. Keep the UI mobile-friendly and offline-capable.
6. Before handing back, run tests, compile Python sources, verify actual HTTP routes if possible, report what was and was not tested. Update README and this status section when functionality changes.

## Baseline status (as of 2026-12-03)

Implemented and committed:
- Flask/Waitress local team galleries and QR delivery; SQLite durable teams/sessions; JPEG polling and stable-file checks; clean, social, story, optional ID render; duplicate guard; before/after labels; ZIP; phone view/QR; fullscreen request with wake-lock when available.
- CSV import and eight team sample, lookup and webcam QR decoding through OpenCV; typed/keyboard scanner alternative.
- Automatic periodic photo and database backups; separate gallery-only internet server; instructions for Wi-Fi, ADB USB and optional Cloudflare Tunnel.
- Baseline: 7 pytest tests passed; live HTTP smoke test confirmed operator page and gallery-only server rejecting root. QR decoding was tested on generated image, not live hardware. Test count may increase; rerun rather than assuming a historical result.

Not yet verified: actual Canon tethering, Lightroom Classic plugin compatibility, RAW → preset → rendered JPEG speed, USB cable, Redmi 4A Chrome/fullscreen/wake lock, physical laptop webcam, participant mobile-data/tunnel downloads, multi-phone load, backup/restore to a physical USB drive. Do not describe these as done.

## Next work queue (when asked to "start work")

Use these priorities as default; if a more specific user task is supplied, follow it.

### P0 — prove the existing end-to-end MVP
- Re-run tests in a clean venv. Verify the operator → CSV → synthetic check-in → 2-shot import → finish → display → individual/ZIP downloads flow, including correct QR contents in LAN and HTTPS modes.
- Exercise session safety, delayed arrivals, invalid files, duplicate export, restart recovery, wrong-team links, and two-team isolation. Correct bugs without weakening safeguards.
- Review local/admin/public endpoint boundaries; ensure the public listener cannot reveal operator state or display token. The trusted ADB display currently forwards the local operator port, so keep ADB limited to the user's own phone; consider read-only forwarding as a small hardening change.
- Verify backup copy + SQLite restore using temp directories; surface failures without dropping photos. Check capacity and handle missing external drive gracefully.
- Make sure the Redmi display renders with a small screen and older browser; prefer compatible JS/CSS and a manual keep-awake fallback. No physical claims without device testing.

### P1 — complete small software improvements
- Add optional Canva artwork template support (not implemented yet). Use configuration specifying template image, canvas dimensions, photograph fit rectangle, text/ID placement and fonts. Support 1080x1350 social, 1080x1920 Story and 1600x1000 ID layouts. Preserve the built-in fallback; validate dimensions and keep full landscape group. Use placeholder/sample templates until real Canva designs arrive; do not invent sponsors or claim actual branded assets.
- Reduce operator steps with imported team selection/confirmation, clear progress and safe cancellation of **empty** sessions (currently absent). Never delete published photos or overwrite a team gallery silently.
- Improve display legibility and QR retry behaviour. Keep normal Wi-Fi and wired USB instructions.
- Add focused automated tests and update docs for each completed item.

### P2 — physical rehearsal (user after exams)
- Test native or EOS Utility tether with Canon 1200D; pick actual Lightroom preset and export path; confirm real edited JPEG arrives automatically or via one shortcut. Test 20+ captures.
- Run the actual Redmi 4A on both Wi-Fi and USB. Windows command: adb -d reverse tcp:8000 tcp:8000; phone opens 127.0.0.1:8000/display/<secret>. No wireless debugging.
- Test participant downloads from the booth LAN, and separately from mobile data through an explicitly configured gallery-only HTTPS tunnel; never expose real photos without consent.
- Load test gallery requests, monitor storage/latency, verify offline fallback, external backups, camera power/cables, recover from restart. Obtain approved real event graphics, CSV and consent policy.
- Only then label the project event-ready.

## Out of scope by default

Facial recognition, individual ID verification, native mobile apps, AI photo editing, cloud databases, subscriptions, public slideshow, social auto-posting, WhatsApp/SMS sending, automatic network exposure or replacing Lightroom. Avoid these unless the user requests them. Focus on reliability, low manual effort and predictable delivery.

## Definition of done

A fresh clone with synthetic data works without hardware, internet, or user-specific credentials after installing dependencies. Tests pass; 2-shot team session produces expected artwork; only approved completed photos are accessible via the correct gallery QR, all formats download, backup restores, and both display connection modes are documented. Any physical or network setup not actually verified remains explicitly pending. Provide clear runnable commands and update the docs; do not leave half-finished code or TODOs masquerading as features.

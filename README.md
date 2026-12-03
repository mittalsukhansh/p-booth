# P-Booth

Local-first, offline-capable hackathon photography booth. Shoot RAW, apply the Develop preset in Lightroom Classic, export JPEGs, and let P-Booth generate clean photographs, social posters and optional Hacker Team IDs. One persistent QR gallery per team. No hosted database or cloud account needed for local mode. Optional internet delivery uses a separate gallery-only server and an externally configured HTTPS tunnel.

## Coding agent handoff

**Starting with an AI coding agent?** Read [AGENTS.md](AGENTS.md) first. It contains the complete project context, architecture, constraints, tested baseline, prioritised next work and acceptance criteria. The repository link plus "start work" is enough.

## Quick start (after exams)

**Requirements:** Windows 10/11 or Linux/macOS, Python 3.11+ (3.12 recommended), Git, a Wi-Fi network or laptop/mobile hotspot. Lightroom Classic and Canon camera are only necessary for real captures; the demo works without either.

### Windows PowerShell

```powershell
git clone https://github.com/mittalsukhansh/p-booth.git
cd p-booth
# If the repo is already cloned, use git pull instead.
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
Copy-Item config.example.toml config.toml
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe run.py
```

Alternatively run `setup.ps1` (if your PowerShell policy permits local scripts). It creates a venv and installs dependencies without needing activation. The venv is never committed. Do not overwrite an existing config during upgrades.

### Linux/macOS

```bash
git clone https://github.com/mittalsukhansh/p-booth.git
cd p-booth
bash setup.sh
.venv/bin/python -m pytest -q
.venv/bin/python run.py
```

## First test — no camera or Lightroom

1. Open http://127.0.0.1:8000 on the laptop. Enter team ID DEMO-01, name Segfault, expected JPEGs 2, and Start session.
2. In a second terminal in the repository, run:

   Windows: ` .\.venv\Scripts\python.exe demo.py --count 2 `

   Linux/macOS: ` .venv/bin/python demo.py --count 2 `

3. Wait until progress is 2/2 and inbox is empty. Click **Finish & show QR**.
4. Open the display link from the operator screen. It shows a branded preview and QR. Open the team's gallery; download an individual image and ZIP.
5. Reopen DEMO-01 with a blank name and label After, export one photo, finish. The old QR now includes both sessions.
6. You may also copy your own **sRGB JPEG** into the inbox after starting a session instead of running the demo.

The synthetic demo does not touch Lightroom or any real photos.

## Connect the spare display phone and participants

1. Create a dedicated private Wi-Fi network/hotspot that allows connected devices to talk to one another. Internet is optional. Avoid a campus guest network with client isolation.
2. On Windows, run `ipconfig`; find the laptop's IPv4 address on that network, e.g. 192.168.137.1. On Linux use `ip -4 addr`; on macOS inspect Wi-Fi network details.
3. Update `config.toml`:

   ```toml
   public_url = "http://192.168.137.1:8000"
   port = 8000
   ```

   Use your actual address, not the example. Restart run.py. The laptop operator continues to use 127.0.0.1.
4. If prompted, allow Python through the firewall on the **private** network only. Never forward the operator port 8000 to the internet.
5. Connect the spare phone, open the display URL shown in the operator console, keep the screen awake and turn up brightness. Treat that display link as private; it changes galleries automatically.
6. Connect a participant phone to the same Wi-Fi. Scan the team QR. Verify both image download and ZIP. The QR contains a link, not the actual photos; HTTP transfers the files across Wi-Fi from the laptop in local mode. For different networks use the optional internet delivery described below. Some phones abandon networks without internet: choose "stay connected" or temporarily disable mobile data if needed.
7. In local mode participants must save the images before disconnecting; no downloads are available away from the booth. A QR remains valid while the laptop uses the same URL/data and is running. If the IP changes, regenerate QRs.

## Spare phone display: Wi-Fi or USB (Android)

The same display page auto-refreshes every second, so no phone app or screen mirroring is needed. Keep the display phone awake and use a stand. Assume the server listens on port 8000.

### Wireless

Join the booth Wi-Fi with the spare phone and open the private display URL in the operator console, for example `http://192.168.137.1:8000/display/ACTUAL_TOKEN`. No USB debugging required; a charger can keep the phone powered.

### Wired Android display (ADB reverse)

1. Install [Android SDK Platform Tools](https://developer.android.com/tools/releases/platform-tools) on the laptop. Enable Developer options and USB debugging on your own spare Android phone.
2. Connect a **data-capable** USB cable, unlock the phone and approve debugging for your trusted laptop.
3. In PowerShell, from the platform-tools directory (or use adb from PATH), run:

   ```powershell
   .\adb.exe devices
   .\adb.exe -d reverse tcp:8000 tcp:8000
   .\adb.exe -d reverse --list
   ```

   The device must show as authorized (device), not unauthorized. Replace the ports if you changed the server port.
4. Copy the display URL from the laptop operator console and change **only its host** to `127.0.0.1`. Open it in the Android phone's browser: `http://127.0.0.1:8000/display/ACTUAL_TOKEN`. Keep the exact real token.
5. Start and finish a synthetic test team. The QR and preview should update over USB, even if Wi-Fi is turned off on the display phone. If the cable disconnects, reconnect and repeat the reverse command as needed; use the Wi-Fi display URL as fallback.
6. After the event, run `adb -d reverse --remove tcp:8000` and disable USB debugging.

**Important:** the team QR encodes `public_url` (the reachable Wi-Fi IP or optional public HTTPS gallery hostname), never the phone's loopback address. Even when the display phone uses USB, participants must join the booth Wi-Fi in local mode; in internet mode they can use their own data or Wi-Fi. The Android reverse tunnel also exposes the loopback operator server to that trusted display phone, so do not grant ADB access to attendees' devices or share the operator/display URL. If the desk phone is an iPhone, use the wireless method (a USB power cable can keep it charged).

ADB reverse is documented by [Android Developers](https://developer.android.com/develop/ui/views/layout/webapps/access-local-server). Physical connectivity and old-phone browser compatibility still need a rehearsal.

## Registration CSV and QR check-in

Import [examples/teams.csv](examples/teams.csv) using the operator's Registrations form. It contains eight fictional teams for testing. For the real event replace it with a UTF-8 CSV using the same headers:

```csv
team_id,team_name
TEAM-001,Segfault
TEAM-002,Packet Pirates
```

Existing identical teams are ignored; a conflicting name or invalid row rejects the batch. The team selector offers imported IDs. Click a team's **Check-in QR** to see its registration QR (payload `PBOOTH:TEAM-001`). This QR is different from the private download QR. Use the operator's Scan with webcam button, point the laptop webcam at the code and approve camera access on localhost. It fills the ID/name; confirm and start. Alternatively use any keyboard-style QR scanner or paste the ID/payload into the registration field. Your actual registration system may encode another format; adapt it to the supported payload before the event. No QR is sent to participants automatically. Webcam frames are decoded locally via OpenCV, not retained or uploaded.

## Fullscreen and Redmi 4A

The spare phone needs only a browser. Tap **Fullscreen / keep awake** on the display page. Older browser versions may not support screen wake lock: enable Android Developer options > Stay awake (while charging) or increase screen timeout, and use a phone stand. Wireless debugging is NOT required for either method: Wi-Fi mode is simply a web page; wired mode uses USB debugging and ADB reverse. The Redmi 4A should be tested with its actual OS/browser and a data-capable USB cable.

## Optional: download from any internet connection

The default LAN mode is offline and fast. For attendees to scan from mobile data or another network, the laptop must have internet and a reachable HTTPS gallery URL. P-Booth now starts a **gallery-only** listener on 127.0.0.1:8001, isolated from operator actions, registration import, and the private display. Never tunnel port 8000.

1. Install [cloudflared](https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/) and start a test tunnel:
   ```powershell
   cloudflared tunnel --url http://127.0.0.1:8001
   ```
2. Copy the HTTPS URL printed by cloudflared. Configure both origins in config.toml:
   ```toml
   public_url = "https://YOUR-TUNNEL-HOST.trycloudflare.com"
   display_url = "http://192.168.137.1:8000"
   port = 8000
   gallery_port = 8001
   ```
   Use your actual laptop LAN address for display_url; the USB display still uses 127.0.0.1:8000 on the phone through ADB.
3. Start or restart P-Booth, leave cloudflared running, generate new QR codes, test using a phone with Wi-Fi disabled and mobile data enabled. Test gallery, individual download and ZIP; confirm the public root and /status do not work.
4. Local fallback: change public_url back to the laptop LAN origin, restart P-Booth and generate fresh QR codes. Existing team tokens are retained, but previously scanned links do not magically change hosts.

A Quick Tunnel is development-only, temporary and has no uptime guarantee. For an actual large event choose a properly configured named tunnel with a stable domain, after a load test. Laptop internet bandwidth determines download speed. The laptop and tunnel must stay running, and shared links are bearer tokens. Obtain consent before exposing participant photos over the internet; stop the tunnel when finished. No tunnel or public hosting is automatically enabled by the app. See [Cloudflare Quick Tunnels](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/).

## Automatic backups

The launcher copies completed outputs, archived export copies and duplicates to the configured backup directory every 30 seconds (configurable), plus a consistent SQLite snapshot including gallery tokens. The operator console shows the latest backup status. The default backup/ is on the same disk; for hardware-failure protection set `backup = "E:/PBoothBackup"` to an attached drive. Use a dedicated directory and don't put it inside data or the inbox. Keep raw camera files backed up separately. To restore, stop the app, retain the existing data directory, copy the backup directory contents into a new data directory and restart with that directory configured. Never run two live instances on the same data.

## Connect Lightroom Classic later

See [LIGHTROOM.md](LIGHTROOM.md) for the precise manual and automatic-export routes. All camera and Lightroom setup is intentionally left for the operator. P-Booth never reads the RAW catalog or attempts to control Lightroom.

Set `inbox` in your config to the Lightroom JPEG **export** destination (not RAW capture directory). Absolute Windows paths should use forward slashes, e.g.:

```toml
inbox = "C:/Hackathon/Exports"
data = "data"
assets = "assets"
```

The inbox must be dedicated to P-Booth and initially empty. The application moves accepted export copies into `data/exports/` after processing; it never modifies the RAW captures. Do not set it to a folder containing originals you need to stay in place.

## Event workflow (one operator)

- Start a session before shooting/exporting; choose the real team ID, name, main/before/after, and expected number of JPEGs.
- Shoot RAW, apply your Lightroom preset, check focus/skin tones/exposure, then export the selected shots. Export exactly the expected number, and wait for Lightroom's queue to drain.
- P-Booth waits for stable files, retains exact clean export bytes, produces a 1080x1350 branded social poster and 1080x1920 Instagram Story for each shot and a 1600x1000 Hacker Team ID from the first shot if enabled.
- Finish only when expected count matches, inbox is empty and Lightroom's export task has completed. The team QR appears on the spare phone. Let attendees scan before starting the next team.
- Switch teams only after all exports have arrived. Never let a previous session's delayed export overlap the next session. The app cannot infer a JPEG's team from the face or file name. It uses the currently active session.
- If there are extra photos, increase the expected count (limit 20) or move unwanted waiting files to a separate holding folder. If an export fails, export a replacement or adjust count. A damaged JPEG remains in the inbox with an error until moved or replaced.
- If Lightroom re-exports exactly the same bytes, the duplicate is archived instead of attaching to a second team. For revised exports, only export the intended final version. Reopen an existing team with the same ID and blank name for optional before/after photos; the same gallery gains the new images.

## Customise branding

Edit event_name and event_tagline in config.toml. Put approved sponsor logos (up to six, sorted by filename) in assets/sponsors/ as PNG/JPEG. Optional event logo: assets/event-logo.png. Prefer transparent PNG with legible light artwork. No graphics are required to run the demo. Landscape photos fit inside the Story without cropping; use the blank space for event and team typography, not distorted or stacked people. Edit branding.py for custom layouts; images are fitted without chopping off individuals. The clean JPEG is the Lightroom render, not the RAW file. Digital IDs are souvenir team cards, not individual identity credentials.

## Storage and architecture

```text
Camera -> Lightroom RAW + preset -> exported JPEG inbox
                                        |
                              background stability poller
                                        |
                        local SQLite & team/shot directories
                                        |
                            Waitress + Flask local server
                              /                     \
                      display phone          token gallery + ZIP
```

```text
data/
  booth.sqlite3         # teams, persistent tokens, sessions and shot records
  photos/TEAM-ID/<shot-id>/{clean.jpg,social.jpg,story.jpg,hacker-id.jpg}
  exports/              # accepted JPEG copies, kept for recovery
  duplicates/           # exact duplicate files, kept for review
  staging/              # temporary outputs (not publicly served)
```

Useful source files: run.py (launcher and watcher), booth.py (state, database and HTTP), branding.py (Pillow artwork), templates/ (operator, phone and participant UI), demo.py (synthetic test JPEGs), tests/ (automated checks).

## Reliability / privacy checklist

- Use a trusted local network only. HTTP has no TLS; a token is an unguessable bearer link, not individual authenticated access. Anyone with a team's link can download that team's completed photos; avoid posting links publicly. Operator actions are loopback-only and use a CSRF token. The display link is secret.
- Only approved team photos should be exported and shared; obtain separate consent for public/social publication. Do not add personal participant data to cards by default.
- Disable laptop sleep, secure the USB extension to prevent trips, take spare camera batteries, and test power/network and sustained exports with 20+ shots before the event.
- If app restarts, active sessions and gallery tokens persist. Check active team and pending files before resuming. Do not run two instances against the same inbox/database.
- Back up config and data after stopping the server, plus original RAWs separately. Keep an agreed retention period and erase event photo data when appropriate. Never commit real photos, config or database to Git.
- If the phone cannot reach the laptop, check same Wi-Fi, firewall, client isolation, correct IP and port. Test URL manually before QR scanning.
- If an unexpected extra file appears with no active session, it stays in inbox. Move it to a holding folder first, or start a fresh session with an empty inbox and then copy it back intentionally.
- If a session has zero shots and must be abandoned, stop the booth and preserve its data; use a dedicated test data directory before real event day. Do not manually edit SQLite during an event. (Session cancellation is not yet supported.)
- This is an MVP: actual Canon/Lightroom compatibility, third-party plugins and phone hotspot behaviour require a physical rehearsal.

## Tests

```bash
python -m pytest -q
```

Run using the project's venv. Tests cover offline session processing, gallery/ZIP/QR delivery, persistent team IDs, exact preservation of clean JPEG bytes, malformed/duplicate exports, stability, access boundaries and session-count guards.


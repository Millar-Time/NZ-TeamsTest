# Step-by-Step Execution Instructions

This document provides the full instructions for running the Teams Lobby Test Rig from start to finish.

---

## Before You Begin

- [ ] Complete all steps in [SETUP.md](SETUP.md)
- [ ] `verify_setup.py` passes with all green checks
- [ ] Python 3.10+ installed
- [ ] You are on a machine with a stable internet connection
- [ ] Allow 4-24 hours after meeting policy changes before testing

---

## Phase 1: Install Dependencies

### 1.1 Create a Virtual Environment

```bash
cd C:\dev\teams-lobby-test-rig
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1

# Windows (CMD)
.\.venv\Scripts\activate.bat
```

### 1.2 Install Python Packages

```bash
pip install -r requirements.txt
```

The `requirements.txt` includes:
- `msal` — Microsoft Authentication Library
- `requests` — HTTP client for Graph API
- `playwright` — Browser automation
- `python-dotenv` — Load `.env` file
- `rich` — Pretty console output and progress bars
- `pytest` — Test runner (optional)

### 1.3 Install Playwright Browsers

```bash
playwright install
```

This downloads Chromium, WebKit, and Firefox binaries (~500MB total). You need:
- **Chromium** — Chrome/Edge equivalent
- **WebKit** — Safari equivalent

---

## Phase 2: Generate 500 Meetings

### 2.1 Run the Meeting Generator

```bash
python generate_meetings.py
```

### 2.2 What It Does

1. Authenticates to Microsoft Graph using client credentials from `.env`
2. Creates 500 online meetings assigned to the service account
3. Spreads them evenly across 3 days:
   - Day 1: Meetings 1-167 (starting tomorrow)
   - Day 2: Meetings 168-334
   - Day 3: Meetings 335-500
4. Each meeting is configured with:
   - Subject: `Lobby Test #{number}`
   - Duration: 30 minutes
   - Lobby bypass: Organizer only (everyone else goes to lobby)
   - Auto-admit: Disabled for anonymous users
5. Writes all meeting data to `meetings.json`

### 2.3 Expected Output

```
🔐 Authenticating to Microsoft Graph...
✅ Token acquired successfully

📅 Generating meetings...
  Day 1 (2026-06-04): ████████████████████ 167/167
  Day 2 (2026-06-05): ████████████████████ 167/167
  Day 3 (2026-06-06): ████████████████████ 166/166

✅ 500 meetings created successfully
📄 Saved to meetings.json
```

### 2.4 Verify

```bash
python -c "import json; data=json.load(open('meetings.json')); print(f'{len(data)} meetings loaded')"
```

> ⚠️ **If it fails partway through:** The script is idempotent — it appends to `meetings.json`. Re-running will skip already-created meetings (matched by subject).

---

## Phase 3: Authenticate the Organizer Session

Before running lobby verification, you need to save the organizer's authenticated browser state.

### 3.1 Run the Auth Helper (One-Time, Interactive)

```bash
python save_organizer_auth.py
```

### 3.2 What Happens

1. Opens a **headed** Chromium browser (you will see it)
2. Navigates to `https://teams.microsoft.com`
3. **You manually sign in** as the organizer account (handle MFA if prompted)
4. Once Teams loads, the script saves the session cookies/state to `organizer_auth.json`
5. Browser closes

```
🌐 Opening browser — please sign into Teams as the organizer...
⏳ Waiting for Teams to load (you may need to handle MFA)...
✅ Session saved to organizer_auth.json
   Valid for approximately 24 hours. Re-run if expired.
```

> 🔁 **Re-run daily** before each test batch if the session expires.

---

## Phase 4: Run the Tests

### 4.1 Full Test Run (All Meetings, All Browsers)

```bash
python run_tests.py
```

### 4.2 Partial Test Run (Recommended for First Time)

```bash
# Test only 5 meetings with just Chromium desktop
python run_tests.py --count 5 --browser chromium

# Test 10 meetings across all browsers
python run_tests.py --count 10 --browser all
```

### 4.3 Command-Line Options

| Flag | Default | Description |
|------|---------|-------------|
| `--count` | 500 | Number of meetings to test |
| `--browser` | all | `chromium`, `webkit`, `mobile_iphone`, `mobile_android`, `all` |
| `--day` | all | Test only meetings for day `1`, `2`, or `3` |
| `--headed` | False | Show browser windows (useful for debugging) |
| `--parallel` | 2 | Number of concurrent browser sessions |
| `--timeout` | 60 | Seconds to wait for lobby verification |
| `--skip-verification` | False | Only test anonymous join, skip organizer lobby check |

### 4.4 What Happens During Each Test

For **each meeting × each browser**:

```
┌─────────────────────────────────────────────────────────────┐
│ 1. [Organizer] Join meeting via authenticated session       │
│ 2. [Organizer] Wait for meeting to be active               │
│ 3. [Anonymous] Open join URL in test browser                │
│ 4. [Anonymous] Click "Continue on this browser"             │
│ 5. [Anonymous] Enter display name on pre-join screen        │
│ 6. [Anonymous] Click "Join now"                             │
│ 7. [Anonymous] Confirm "waiting in lobby" message appears   │
│ 8. [Organizer] Check for lobby notification                 │
│ 9. [Organizer] Verify anonymous user name in lobby list     │
│ 10. [Both] Screenshot captured as evidence                  │
│ 11. [Anonymous] Leave meeting                               │
│ 12. [Organizer] Leave meeting                               │
│ 13. Record result in results.json                           │
└─────────────────────────────────────────────────────────────┘
```

### 4.5 Expected Console Output

```
🧪 Teams Lobby Test Rig — Running 500 meetings × 4 browsers (2000 total tests)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

Day 1 — Chromium Desktop
  Meeting #001: ✅ Joined lobby → ✅ Visible to organizer (2.3s)
  Meeting #002: ✅ Joined lobby → ✅ Visible to organizer (1.8s)
  Meeting #003: ✅ Joined lobby → ❌ NOT visible to organizer ⚠️ DISCREPANCY
  Meeting #004: ✅ Joined lobby → ✅ Visible to organizer (3.1s)
  ...

Day 1 — WebKit (Safari)
  Meeting #001: ✅ Joined lobby → ✅ Visible to organizer (2.7s)
  Meeting #002: ❌ Join failed: "Browser not supported" message
  ...

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
📊 Progress: 847/2000 (42%) | ✅ 831 passed | ❌ 12 failed | ⚠️ 4 discrepancies
```

---

## Phase 5: Review Results

### 5.1 Generate the Report

```bash
python generate_report.py
```

### 5.2 Report Location

- **JSON data:** `results/results.json` (machine-readable, full detail)
- **Summary:** `results/report.md` (human-readable)
- **Screenshots:** `evidence/` folder (one per test case)

### 5.3 Understanding the Report

The report contains:

**Summary Table:**
```
| Browser          | Total | Passed | Failed | Discrepancies | Pass Rate |
|------------------|-------|--------|--------|---------------|-----------|
| Chromium Desktop | 500   | 497    | 2      | 1             | 99.4%     |
| WebKit (Safari)  | 500   | 483    | 15     | 2             | 96.6%     |
| Mobile iPhone    | 500   | 491    | 6      | 3             | 98.2%     |
| Mobile Android   | 500   | 495    | 4      | 1             | 99.0%     |
```

**Failure Categories:**
| Category | Description | Typical Cause |
|----------|-------------|---------------|
| `join_failed` | Could not reach lobby | Teams blocked browser / selector changed |
| `timeout` | Lobby not verified in 60s | Network latency / Teams slow to propagate |
| `discrepancy` | Anonymous in lobby, organizer can't see | **This is what we're testing for** |
| `browser_error` | Playwright crash or page error | Browser compatibility issue |

**Discrepancy Details:**
Each discrepancy is the key finding — it means the anonymous user was told they're "waiting in the lobby" but the organizer couldn't see them. The report includes:
- Meeting ID
- Browser used
- Timestamp
- Screenshot from both sides
- Network conditions at time of test

---

## Phase 6: Cleanup

After testing is complete:

### 6.1 Delete Test Meetings

```bash
python cleanup_meetings.py
```

This deletes all 500 meetings from the service account's calendar.

### 6.2 Security Cleanup

- [ ] Remove Conditional Access exclusion (if created)
- [ ] Delete or rotate the client secret
- [ ] Remove `organizer_auth.json` (contains session tokens)
- [ ] Consider deleting the App Registration if no longer needed

---

## Troubleshooting

See [TROUBLESHOOTING.md](TROUBLESHOOTING.md) for common issues including:
- "Continue on this browser" link not found
- Teams showing "Something went wrong"
- MFA interrupting authenticated session
- Rate limiting during meeting generation
- WebKit/Safari compatibility issues

---

## Running on Different Days

The test is designed to run over 3 consecutive days:

| Day | Action | Command |
|-----|--------|---------|
| Day 0 | Setup + Generate all meetings | `python generate_meetings.py` |
| Day 1 | Test Day 1 meetings | `python run_tests.py --day 1` |
| Day 2 | Test Day 2 meetings | `python run_tests.py --day 2` |
| Day 3 | Test Day 3 meetings + Report | `python run_tests.py --day 3 && python generate_report.py` |

> 💡 **Tip:** Run `--count 5 --headed` first each day to visually confirm the automation is working before launching the full batch.

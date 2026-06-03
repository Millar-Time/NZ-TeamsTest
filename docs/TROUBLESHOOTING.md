# Troubleshooting Guide

Common issues and resolutions when running the Teams Lobby Test Rig.

---

## Meeting Generation Issues

### ❌ `401 Unauthorized` when creating meetings

**Cause:** Token acquisition failed or permissions not granted.

**Fix:**
1. Verify `TENANT_ID`, `CLIENT_ID`, `CLIENT_SECRET` in `.env` are correct
2. Confirm admin consent was granted in Azure Portal → App Registration → API Permissions
3. Check the client secret hasn't expired
4. Run `python verify_setup.py` to diagnose

---

### ❌ `403 Forbidden` on `/users/{id}/onlineMeetings`

**Cause:** `OnlineMeetings.ReadWrite.All` permission not granted or user ID is wrong.

**Fix:**
1. Verify the `USER_ID` in `.env` matches the service account's Object ID (not the app's object ID)
2. Confirm the service account has a Teams license
3. Wait 5-10 minutes after granting permissions — propagation delay

---

### ❌ `429 Too Many Requests`

**Cause:** Graph API rate limit hit.

**Fix:** The script handles this automatically with exponential backoff. If persistent:
1. Reduce request rate: add `--delay 2` flag (2 seconds between requests)
2. Run during off-peak hours
3. Split generation across multiple runs (script is idempotent)

---

## Browser Join Issues

### ❌ "Continue on this browser" link not found

**Cause:** Teams changed the interstitial page layout or selectors.

**Fix:**
1. Run in headed mode: `python run_tests.py --count 1 --headed`
2. Inspect the page manually — look for the current link text/selector
3. Update `selectors.py` with the new selector
4. Common alternatives:
   - `"Join on the web instead"`
   - `"Continue without audio or video"`
   - `a[data-tid='joinOnWeb']`
   - `button:has-text("Continue")`

---

### ❌ "Your browser isn't supported" (WebKit)

**Cause:** Teams may not fully support WebKit/Safari for all features.

**Fix:**
1. This is a **valid test finding** — document it as a browser limitation
2. Try adding a Chrome user-agent override to WebKit context:
   ```python
   context = browser.new_context(
       user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Safari/605.1.15"
   )
   ```
3. If Teams blocks WebKit entirely, note it in the report and skip

---

### ❌ Pre-join screen doesn't load (stuck on spinner)

**Cause:** Network issue, Teams outage, or browser context missing required features.

**Fix:**
1. Check Teams service health: https://status.office365.com
2. Ensure the meeting hasn't expired (check `startDateTime` vs current time)
3. Try increasing the page load timeout:
   ```bash
   python run_tests.py --timeout 120
   ```
4. Check if the meeting requires sign-in (policy misconfiguration)

---

### ❌ Camera/microphone permission popup blocks automation

**Cause:** Browser requesting media device access.

**Fix:** Already handled in config, but verify:
```python
context = browser.new_context(
    permissions=[],  # deny all permissions
    # OR grant them silently:
    permissions=["camera", "microphone"]
)
```

---

## Lobby Verification Issues

### ❌ Organizer session expired / redirect to login

**Cause:** `organizer_auth.json` session cookies expired (typically 24 hours).

**Fix:**
1. Re-run: `python save_organizer_auth.py`
2. Sign in again manually
3. Consider running this at the start of each test day

---

### ❌ Organizer cannot see lobby panel

**Cause:** The People panel or lobby section selector changed.

**Fix:**
1. Run in headed mode with a single meeting to observe the UI
2. Check if Teams redesigned the People panel
3. Alternative selectors for lobby:
   - `[data-tid='lobby-participants-section']`
   - `div[aria-label*='lobby']`
   - `text=Waiting in lobby`
   - `[data-tid='participants-in-lobby']`

---

### ❌ Anonymous user joined but organizer shows "0 in lobby"

**Cause:** This is a **genuine test finding** (discrepancy) OR a timing issue.

**Differentiate:**
1. **Timing:** Increase the verification timeout to 90-120 seconds
2. **Genuine bug:** If the user consistently doesn't appear after 120s, this is what we're testing for — record as a discrepancy
3. **Policy issue:** Verify lobby bypass is set correctly. The anonymous user may have been auto-admitted

---

### ❌ MFA prompt interrupts organizer session

**Cause:** Conditional Access policy requires MFA even with saved session.

**Fix:**
1. Verify CA exclusion from [SETUP.md](SETUP.md) Step 6 is active
2. Use a FIDO2 key or certificate-based auth for the organizer (no interactive MFA)
3. As a workaround, use Graph Bot approach for verification instead

---

## General Issues

### ❌ `playwright install` fails

**Cause:** Network restrictions or missing system dependencies.

**Fix (Windows):**
```bash
# Manual download
playwright install chromium
playwright install webkit

# If behind a proxy
set HTTPS_PROXY=http://your-proxy:8080
playwright install
```

---

### ❌ Tests pass locally but fail in CI/headless mode

**Cause:** Teams may render differently in headless mode or block headless browsers.

**Fix:**
1. Use headed mode for all tests: `--headed`
2. If headless is required, use:
   ```python
   browser = playwright.chromium.launch(
       headless=True,
       args=['--disable-blink-features=AutomationControlled']
   )
   ```
3. Set a realistic viewport and user agent

---

### ❌ Results show many timeouts on a specific day

**Cause:** Possible Teams service degradation or network issues.

**Fix:**
1. Check M365 service health for that timestamp
2. Re-run failed meetings: `python run_tests.py --retry-failed`
3. Note the time-of-day in the report — correlate with service health

---

## Selector Health Check

Before a full test run, validate that all critical selectors still work:

```bash
python run_tests.py --check-selectors
```

Output:
```
Checking selectors against live Teams web...
  ✅ "Continue on this browser" link: FOUND
  ✅ Pre-join name input: FOUND
  ✅ Join button: FOUND
  ✅ Lobby waiting message: FOUND (after join)
  ✅ Organizer lobby panel: FOUND
  ❌ People button: NOT FOUND — selector may have changed

1 selector needs updating. Check selectors.py
```

---

## Getting Help

1. Check the [Teams Developer Documentation](https://learn.microsoft.com/en-us/microsoftteams/platform/)
2. Graph API issues: [Microsoft Graph Explorer](https://developer.microsoft.com/en-us/graph/graph-explorer)
3. Playwright issues: [Playwright Python docs](https://playwright.dev/python/)
4. Teams service health: [Microsoft 365 Status](https://status.office365.com)

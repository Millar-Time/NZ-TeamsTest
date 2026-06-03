# Technical Architecture

This document describes the design decisions and technical architecture of the Teams Lobby Test Rig.

---

## System Architecture

```
┌────────────────────────────────────────────────────────────────────────────┐
│                           TEST ORCHESTRATOR (run_tests.py)                  │
│                                                                            │
│  ┌─────────────────┐    ┌─────────────────────┐    ┌──────────────────┐  │
│  │  Meeting Queue   │    │   Browser Manager    │    │  Result Tracker  │  │
│  │  (meetings.json) │───▶│   (Playwright)       │───▶│  (results.json)  │  │
│  └─────────────────┘    └──────────┬────────────┘    └──────────────────┘  │
│                                    │                                        │
│                         ┌──────────┴────────────┐                          │
│                         │                       │                           │
│                         ▼                       ▼                           │
│              ┌──────────────────┐   ┌──────────────────────┐              │
│              │ Anonymous Context │   │ Organizer Context     │              │
│              │ (no auth)         │   │ (stored session)      │              │
│              │                   │   │                       │              │
│              │ • Open join URL   │   │ • Already in meeting  │              │
│              │ • Enter name      │   │ • Watching lobby list │              │
│              │ • Join → lobby    │   │ • Detect new arrival  │              │
│              │ • Screenshot      │   │ • Screenshot          │              │
│              └──────────────────┘   └──────────────────────┘              │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## Component Design

### 1. Meeting Generator (`generate_meetings.py`)

**Authentication Flow:**
```
App Registration (client_id + client_secret + tenant_id)
        │
        ▼
MSAL ConfidentialClientApplication
        │
        ▼
Token: scope = "https://graph.microsoft.com/.default"
        │
        ▼
POST /users/{userId}/onlineMeetings
```

**Meeting Configuration:**
```json
{
  "subject": "Lobby Test #001",
  "startDateTime": "2026-06-04T09:00:00Z",
  "endDateTime": "2026-06-04T09:30:00Z",
  "lobbyBypassSettings": {
    "scope": "organizer",
    "isDialInBypassEnabled": false
  },
  "autoAdmittedUsers": "organizerAndCoOrganizers",
  "allowedPresenters": "organizer",
  "isEntryExitAnnounced": true
}
```

**Rate Limiting Strategy:**
- Microsoft Graph allows ~2000 requests per 20 seconds for application permissions
- We use a conservative 2 requests/second with exponential backoff on 429 responses
- Total time for 500 meetings: ~5 minutes

---

### 2. Browser Manager (Playwright)

**Browser Context Factory:**

| Config Name | Engine | Viewport | User Agent | Device |
|-------------|--------|----------|------------|--------|
| `chromium_desktop` | Chromium | 1920×1080 | Default | Desktop |
| `webkit_desktop` | WebKit | 1920×1080 | Default | Desktop |
| `mobile_iphone` | Chromium | 390×844 | iPhone 13 | iPhone 13 |
| `mobile_android` | Chromium | 393×851 | Pixel 5 | Pixel 5 |

**Why Chromium for mobile instead of native?**
Teams web join works via browser — the native Teams app uses a different flow entirely. Mobile emulation in Chromium accurately simulates what a user sees when they open a Teams link in their phone's browser.

---

### 3. Anonymous Join Flow

```python
# Simplified pseudocode
async def anonymous_join(page, join_url, display_name):
    await page.goto(join_url)
    
    # Handle "Open Teams?" interstitial
    # Teams shows different prompts depending on browser/OS
    join_web_link = page.locator(
        "text=Continue on this browser, "
        "text=Join on the web instead, "
        "a[data-tid='joinOnWeb']"
    ).first
    await join_web_link.click()
    
    # Pre-join screen
    await page.wait_for_selector("[data-tid='prejoin-display-name-input']")
    await page.fill("[data-tid='prejoin-display-name-input']", display_name)
    
    # Disable camera/mic (avoid permission popups)
    await toggle_off(page, "camera")
    await toggle_off(page, "mic")
    
    # Join
    await page.click("[data-tid='prejoin-join-button']")
    
    # Verify lobby state
    lobby_indicator = await page.wait_for_selector(
        "text=waiting for someone to let you in, "
        "text=Someone in the meeting should let you in soon",
        timeout=30000
    )
    
    return lobby_indicator is not None
```

**Selector Strategy:**
- Prefer `data-tid` attributes (Teams' test IDs — more stable than CSS classes)
- Fallback to text content matching
- Log selector hits/misses for maintenance

---

### 4. Lobby Verification Flow

```python
# Simplified pseudocode
async def verify_lobby_visible(organizer_page, expected_name):
    # Organizer is already in the meeting
    # Watch for lobby notification
    
    # Option 1: Lobby panel in People pane
    people_button = organizer_page.locator("[data-tid='people-button']")
    await people_button.click()
    
    # Look for the anonymous user in the "Waiting in lobby" section
    lobby_section = organizer_page.locator(
        "[data-tid='lobby-participants-section'],"
        "text=Waiting in lobby"
    )
    
    user_in_lobby = await lobby_section.locator(
        f"text={expected_name}"
    ).wait_for(timeout=60000)
    
    # Screenshot as evidence
    await organizer_page.screenshot(path=f"evidence/{meeting_id}_{browser}.png")
    
    return user_in_lobby is not None
```

---

### 5. Parallelism Model

```
┌────────────────────────────────────────────────┐
│          Orchestrator (asyncio)                  │
│                                                  │
│  Worker Pool (default: 2 concurrent sessions)    │
│                                                  │
│  ┌──────────┐  ┌──────────┐                    │
│  │ Worker 1 │  │ Worker 2 │                    │
│  │          │  │          │                    │
│  │ Meeting  │  │ Meeting  │                    │
│  │ #001     │  │ #002     │                    │
│  │ Chrome   │  │ Chrome   │                    │
│  └──────────┘  └──────────┘                    │
│       │              │                           │
│       ▼              ▼                           │
│  ┌──────────┐  ┌──────────┐                    │
│  │ Meeting  │  │ Meeting  │                    │
│  │ #001     │  │ #002     │                    │
│  │ WebKit   │  │ WebKit   │                    │
│  └──────────┘  └──────────┘                    │
└────────────────────────────────────────────────┘
```

**Why only 2 concurrent?**
- Each session needs an organizer context in the meeting
- Too many concurrent meetings with the same organizer may cause issues
- Adjust `--parallel` based on available resources

---

### 6. Result Schema

```json
{
  "test_run_id": "run_20260604_093000",
  "started_at": "2026-06-04T09:30:00Z",
  "completed_at": "2026-06-04T14:22:00Z",
  "config": {
    "total_meetings": 500,
    "browsers": ["chromium_desktop", "webkit_desktop", "mobile_iphone", "mobile_android"],
    "parallel_workers": 2,
    "lobby_timeout_seconds": 60
  },
  "results": [
    {
      "meeting_id": "19:meeting_abc123@thread.v2",
      "join_url": "https://teams.microsoft.com/l/meetup-join/...",
      "browser": "chromium_desktop",
      "display_name": "TestUser_001_chromium",
      "anonymous_join": {
        "success": true,
        "reached_lobby": true,
        "lobby_message": "Someone in the meeting should let you in soon",
        "time_to_lobby_ms": 4200
      },
      "organizer_verification": {
        "success": true,
        "user_visible_in_lobby": true,
        "time_to_appear_ms": 2300,
        "screenshot": "evidence/001_chromium_organizer.png"
      },
      "discrepancy": false,
      "error": null,
      "timestamp": "2026-06-04T09:31:23Z"
    }
  ],
  "summary": {
    "total_tests": 2000,
    "passed": 1982,
    "failed": 14,
    "discrepancies": 4,
    "pass_rate": 0.991
  }
}
```

---

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| Python over TypeScript | Team preference; Playwright Python API is equally capable |
| JSON over SQLite for storage | Simpler to inspect, share, and version control; 500 records is trivial |
| Playwright over Selenium | Native multi-browser, async, better Teams web compat, mobile emulation |
| Client credentials over delegated auth | No user interaction needed for meeting creation; more reliable |
| 2 concurrent workers default | Balance between speed and reliability; avoids organizer session conflicts |
| Screenshots as evidence | Provides human-verifiable proof; useful for stakeholder reporting |
| Headed mode option | Essential for debugging selector issues when Teams UI changes |

---

## Security Considerations

| Item | Handling |
|------|----------|
| Client secret | Stored in `.env`, gitignored, never committed |
| Organizer session state | `organizer_auth.json` gitignored; expires in ~24 hours |
| Organizer password | In `.env` only if needed for automated re-auth |
| Test data | Meeting IDs are non-sensitive; results contain no PII beyond display names we control |
| Screenshots | May contain meeting UI — store locally, don't commit |

---

## Known Limitations

1. **WebKit ≠ real Safari** — Playwright's WebKit is close but not identical to Safari on macOS/iOS. For true Safari testing, consider BrowserStack or a real Mac.

2. **Teams UI is volatile** — Selectors may break with Teams updates. The test rig includes a selector health-check mode (`python run_tests.py --check-selectors`) to validate before a full run.

3. **No true mobile app testing** — This tests the mobile *web* experience. The native Teams app on iOS/Android uses a completely different join flow.

4. **Single organizer bottleneck** — All meetings use one organizer account. If that account hits issues (locked, MFA, license expired), all verification fails.

5. **Time-of-day sensitivity** — Microsoft may have different capacity/behaviour during peak hours. Tests run at consistent times for comparability.

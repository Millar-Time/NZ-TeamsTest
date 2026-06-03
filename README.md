# Teams Lobby Test Rig

Automated testing framework to verify that anonymous users can join Microsoft Teams meetings via browser and appear in the meeting lobby visible to the authenticated organizer.

## What This Tests

- **500 meetings** generated via Microsoft Graph API over 3 days
- **Anonymous browser joins** (no M365 sign-in) across multiple browsers
- **Lobby visibility verification** — proves the anonymous user appears in the organizer's lobby view
- **Discrepancy detection** — flags cases where a user reports "waiting in lobby" but the organizer cannot see them

## Quick Start

```bash
# 1. Clone
git clone https://github.com/Millar-Time/NZ-TeamsTest.git
cd NZ-TeamsTest

# 2. Install dependencies
pip install -r requirements.txt
playwright install

# 3. Configure credentials
cp .env.example .env
# Edit .env with your Azure AD app values

# 4. Generate meetings
python generate_meetings.py

# 5. Run tests
python run_tests.py
```

## Documentation

| Document | Description |
|----------|-------------|
| [SETUP.md](docs/SETUP.md) | Full Azure AD setup walkthrough (app registration, permissions, service account) |
| [INSTRUCTIONS.md](docs/INSTRUCTIONS.md) | Step-by-step execution instructions |
| [ARCHITECTURE.md](docs/ARCHITECTURE.md) | Technical architecture and design decisions |
| [TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common issues and fixes |

## Browser Matrix

| Browser | Emulation | Purpose |
|---------|-----------|---------|
| Chromium (Desktop) | None | Standard Chrome experience |
| WebKit | None | Safari equivalent |
| Chromium (Mobile) | iPhone 13 | iOS mobile Chrome |
| Chromium (Mobile) | Pixel 5 | Android mobile Chrome |

## Results

After a test run, results are written to `results/` with:
- `results.json` — per-meeting, per-browser pass/fail data
- `report.md` — human-readable summary
- `evidence/` — lobby screenshots as proof

## License

Internal use only.

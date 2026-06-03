"""
Teams Lobby Test Rig — Selectors
Centralized CSS/text selectors for Teams web UI.
Update these when Teams changes their interface.
"""

# === Interstitial Page (Open Teams / Join on Web) ===
JOIN_ON_WEB_SELECTORS = [
    "a[data-tid='joinOnWeb']",
    "text=Continue on this browser",
    "text=Join on the web instead",
    "text=Continue without audio or video",
    "button:has-text('Continue')",
    "a:has-text('Join on the web')",
]

# === Pre-Join Screen ===
DISPLAY_NAME_INPUT = [
    "[data-tid='prejoin-display-name-input']",
    "input[placeholder*='name']",
    "input[aria-label*='name']",
    "#prejoin-name-input",
]

JOIN_BUTTON = [
    "[data-tid='prejoin-join-button']",
    "button:has-text('Join now')",
    "button[data-tid='joinButton']",
    "button:has-text('Join')",
]

CAMERA_TOGGLE = [
    "[data-tid='toggle-video']",
    "button[aria-label*='camera']",
    "[data-tid='prejoin-camera-toggle']",
]

MIC_TOGGLE = [
    "[data-tid='toggle-mute']",
    "button[aria-label*='microphone']",
    "[data-tid='prejoin-mic-toggle']",
]

# === Lobby State (Anonymous User Side) ===
LOBBY_WAITING_INDICATORS = [
    "text=Someone in the meeting should let you in soon",
    "text=waiting for someone to let you in",
    "text=You're in the lobby",
    "text=The meeting organizer will let you in soon",
    "[data-tid='lobby-wait-screen']",
    "text=Wait for the organizer",
]

# === Organizer Side — Lobby Visibility ===
PEOPLE_BUTTON = [
    "[data-tid='people-button']",
    "button[aria-label*='People']",
    "button[aria-label*='participants']",
    "#people-button",
]

LOBBY_SECTION = [
    "[data-tid='lobby-participants-section']",
    "[data-tid='participants-in-lobby']",
    "div[aria-label*='lobby']",
    "text=Waiting in lobby",
    "span:has-text('In the lobby')",
]

ADMIT_BUTTON = [
    "[data-tid='lobby-admit-button']",
    "button:has-text('Admit')",
    "button[aria-label*='Admit']",
]

# === Meeting Ended / Error States ===
MEETING_ENDED = [
    "text=This meeting has ended",
    "text=The meeting has ended",
    "[data-tid='meeting-ended']",
]

SOMETHING_WENT_WRONG = [
    "text=Something went wrong",
    "text=We ran into a problem",
    "text=couldn't connect",
]

BROWSER_NOT_SUPPORTED = [
    "text=browser isn't supported",
    "text=browser is not supported",
    "text=Try a different browser",
]

# Azure AD Setup Guide

This guide walks through configuring the Azure AD App Registration and permissions required for the Teams Lobby Test Rig.

---

## Prerequisites

Before starting, ensure you have:
- [ ] Access to the Azure Portal (https://portal.azure.com) with **Global Administrator** or **Application Administrator** role
- [ ] A Microsoft 365 tenant with Teams enabled
- [ ] A service account with a Teams license assigned (e.g., `svc-teamstesting@yourtenant.onmicrosoft.com`)
- [ ] An organizer account for lobby verification (can be the same service account)

---

## Step 1: Create the App Registration

1. Go to **Azure Portal** → **Microsoft Entra ID** → **App registrations**
2. Click **+ New registration**
3. Fill in:
   - **Name:** `Teams Lobby Test Rig`
   - **Supported account types:** "Accounts in this organizational directory only (Single tenant)"
   - **Redirect URI:** Leave blank (not needed for client credentials)
4. Click **Register**
5. On the Overview page, copy and save:
   - **Application (client) ID** → this is your `CLIENT_ID`
   - **Directory (tenant) ID** → this is your `TENANT_ID`

---

## Step 2: Create a Client Secret

1. In your app registration, go to **Certificates & secrets**
2. Click **+ New client secret**
3. Fill in:
   - **Description:** `Test rig secret`
   - **Expires:** 6 months (or appropriate for your test window)
4. Click **Add**
5. **IMMEDIATELY copy the Value** (you won't see it again) → this is your `CLIENT_SECRET`

---

## Step 3: Configure API Permissions

1. In your app registration, go to **API permissions**
2. Click **+ Add a permission** → **Microsoft Graph** → **Application permissions**
3. Add the following permissions:

| Permission | Purpose |
|------------|---------|
| `OnlineMeetings.ReadWrite.All` | Create and manage meetings for any user |
| `User.Read.All` | Look up the service account's user ID |

4. **(Optional — for Graph Bot lobby verification):** Also add:

| Permission | Purpose |
|------------|---------|
| `Calls.JoinGroupCall.All` | Bot joins meetings to observe lobby |
| `Calls.InitiateGroupCall.All` | Bot initiates call participation |

5. Click **Grant admin consent for [your tenant]**
6. Verify all permissions show ✅ "Granted for [tenant]"

### Screenshot Reference
```
API permissions page should look like:
┌───────────────────────────────────────────────────────────┐
│ Permission                      │ Type        │ Status    │
├─────────────────────────────────┼─────────────┼───────────┤
│ OnlineMeetings.ReadWrite.All    │ Application │ ✅ Granted │
│ User.Read.All                   │ Application │ ✅ Granted │
│ Calls.JoinGroupCall.All         │ Application │ ✅ Granted │
│ Calls.InitiateGroupCall.All     │ Application │ ✅ Granted │
└───────────────────────────────────────────────────────────┘
```

---

## Step 4: Configure the Service Account

The service account is the user on whose behalf meetings are created. Graph API requires a real licensed user for `onlineMeetings`.

### 4.1 Create or Identify the Service Account

1. Go to **Microsoft Entra ID** → **Users** → **+ New user**
2. Create:
   - **Username:** `svc-teamstesting@yourtenant.onmicrosoft.com`
   - **Display name:** `Teams Test Service Account`
   - **Password:** Set a strong password, uncheck "require change on first login"
3. Assign a **Microsoft Teams license** (Teams Essentials, M365 Business Basic, or E3/E5)

### 4.2 Get the User ID

You'll need the service account's Object ID (user ID) for Graph API calls.

1. Go to **Microsoft Entra ID** → **Users** → find `svc-teamstesting`
2. Copy the **Object ID** → this is your `USER_ID`

Alternatively, the script will look this up automatically using `User.Read.All`.

---

## Step 5: Configure Meeting Policy (Force Lobby)

To ensure ALL anonymous users go to the lobby (not bypass it), configure the meeting policy:

### Option A: Teams Admin Center (Recommended)

1. Go to **Teams Admin Center** (https://admin.teams.microsoft.com)
2. Navigate to **Meetings** → **Meeting policies**
3. Either edit the **Global** policy or create a new one assigned to the service account
4. Set the following:

| Setting | Value | Why |
|---------|-------|-----|
| Who can bypass the lobby | "Only organizers and co-organizers" | Forces anonymous users to wait |
| People dialing in can bypass the lobby | Off | Ensures phone dial-in also hits lobby |
| Anonymous users can join a meeting | On | **Critical: must be ON** |
| Anonymous users and dial-in callers can start a meeting | Off | Prevents premature starts |

### Option B: PowerShell

```powershell
# Connect to Teams
Install-Module MicrosoftTeams -Force
Connect-MicrosoftTeams

# Update the Global policy (or create a custom one)
Set-CsTeamsMeetingPolicy -Identity Global `
  -AutoAdmittedUsers "OrganizerOnly" `
  -AllowAnonymousUsersToJoinMeeting $true `
  -AllowPSTNUsersToBypassLobby $false
```

> ⚠️ **Important:** Policy changes can take 4-24 hours to propagate. Apply this BEFORE generating meetings.

---

## Step 6: Conditional Access — Exclude Test Machine from MFA (Optional)

If you plan to use Playwright for authenticated lobby verification, you'll want to avoid MFA prompts.

1. Go to **Microsoft Entra ID** → **Security** → **Conditional Access**
2. Create a new policy or modify existing:
   - **Name:** `Exclude Teams Test Rig from MFA`
   - **Users:** Include the organizer/service account
   - **Conditions** → **Locations:** Exclude your test machine's public IP
   - **Grant:** Allow access (without MFA requirement)
3. Enable the policy

> 🔒 **Security Note:** Only exclude specific IPs. Remove this exclusion after testing is complete.

---

## Step 7: Create the `.env` File

In the project root, create `.env` with the values collected above:

```ini
# Azure AD App Registration
TENANT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
CLIENT_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
CLIENT_SECRET=your-client-secret-value

# Service Account (meeting organizer)
USER_ID=xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
USER_EMAIL=svc-teamstesting@yourtenant.onmicrosoft.com

# Organizer credentials (for Playwright authenticated session)
ORGANIZER_EMAIL=svc-teamstesting@yourtenant.onmicrosoft.com
ORGANIZER_PASSWORD=your-organizer-password

# Test Configuration
MEETINGS_PER_DAY=167
TOTAL_MEETINGS=500
TEST_DAYS=3
```

---

## Step 8: Verify Setup

Run the verification script to confirm everything is configured correctly:

```bash
python verify_setup.py
```

Expected output:
```
✅ Authentication successful (token acquired)
✅ User lookup successful (svc-teamstesting, ID: xxxx-xxxx)
✅ Meeting creation test passed (created + deleted test meeting)
✅ All permissions verified
✅ Ready to generate meetings
```

---

## Checklist

| # | Task | Status |
|---|------|--------|
| 1 | App Registration created | ☐ |
| 2 | Client Secret generated and saved | ☐ |
| 3 | API permissions granted + admin consent | ☐ |
| 4 | Service account created with Teams license | ☐ |
| 5 | User Object ID recorded | ☐ |
| 6 | Meeting policy configured (lobby enforced) | ☐ |
| 7 | Conditional Access exclusion set (if needed) | ☐ |
| 8 | `.env` file created | ☐ |
| 9 | `verify_setup.py` passes | ☐ |

---

## Next Step

Once all items are checked, proceed to [INSTRUCTIONS.md](INSTRUCTIONS.md) to generate meetings and run tests.

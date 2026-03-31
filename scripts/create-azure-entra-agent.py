#!/usr/bin/env python3
"""
Azure Entra App Registration Script for LangGraph Agent
========================================================
Creates an App Registration with Client Credentials flow
and Microsoft Graph API permissions.

Prerequisites:
    pip install azure-identity azure-mgmt-authorization msal requests

Usage:
    python create_azure_entra_agent.py
"""

import json
import time
import sys
import requests
from typing import Dict, List
from azure.identity import AzureCliCredential, DeviceCodeCredential
from msal import ConfidentialClientApplication

# ─────────────────────────────────────────────
# CONFIGURATION — Edit these before running
# ─────────────────────────────────────────────
APP_NAME = "LangGraphAgent"          # Display name for your app in Azure Entra
TENANT_ID = "cefa015a-4d03-4300-b332-feac83f9b214"        # Your Azure AD Tenant ID

# Microsoft Graph API permissions (app-only roles).
# Uncomment the ones your LangGraph agent needs.
# Full list: https://learn.microsoft.com/en-us/graph/permissions-reference
GRAPH_PERMISSIONS = [
    # ── User & Group Access ──────────────────────────────
    "User.Read.All",            # Read all users' profiles
    # "Group.Read.All",         # Read all groups
    # "GroupMember.Read.All",   # Read group memberships

    # ── Mail ─────────────────────────────────────────────
    # "Mail.Read",              # Read mail in all mailboxes
    # "Mail.ReadWrite",         # Read and write mail in all mailboxes
    # "Mail.Send",              # Send mail as any user

    # ── Files (SharePoint / OneDrive) ────────────────────
    # "Files.Read.All",         # Read all files
    # "Files.ReadWrite.All",    # Read and write all files
    # "Sites.Read.All",         # Read SharePoint sites

    # ── Calendar ─────────────────────────────────────────
    # "Calendars.Read",         # Read calendars in all mailboxes
    # "Calendars.ReadWrite",    # Read/write calendars

    # ── Teams ─────────────────────────────────────────────
    # "ChannelMessage.Read.All",# Read Teams channel messages
    # "Chat.Read.All",          # Read Teams chats
]


# ─────────────────────────────────────────────
# MICROSOFT GRAPH CONSTANTS
# ─────────────────────────────────────────────
GRAPH_BASE_URL = "https://graph.microsoft.com/v1.0"
GRAPH_APP_ID   = "00000003-0000-0000-c000-000000000000"  # Well-known MS Graph app ID

# Maps permission name → its GUID in Microsoft Graph
# Source: https://learn.microsoft.com/en-us/graph/permissions-reference
GRAPH_PERMISSION_IDS = {
    "User.Read.All":            "df021288-bdef-4463-88db-98f22de89214",
    "Group.Read.All":           "5b567255-7703-4780-807c-7be8301ae99b",
    "GroupMember.Read.All":     "98830695-27a2-44f7-8c18-0c3ebc9698f6",
    "Mail.Read":                "810c84a8-4a9e-49e6-bf7d-12d183f40d01",
    "Mail.ReadWrite":           "e2a3a72e-5f79-4c64-b1b1-878b674786c9",
    "Mail.Send":                "b633e1c5-b582-4048-a93e-9f11b44c7e96",
    "Files.Read.All":           "01d4889c-1287-42c6-ac1f-5d1e02578ef6",
    "Files.ReadWrite.All":      "75359482-378d-4052-8f01-80520e7db3cd",
    "Sites.Read.All":           "332a536c-c7ef-4017-ab91-336970924f0d",
    "Calendars.Read":           "798ee544-9d2d-430c-a058-570e29e34338",
    "Calendars.ReadWrite":      "ef54d2bf-783f-4e0f-bca1-3210c4d8f8fe",
    "ChannelMessage.Read.All":  "7b2449af-6ccd-4f4d-9f78-e550c193f0d1",
    "Chat.Read.All":            "6b7d71aa-70aa-4810-a8d9-5d9fb2830017",
}


# ─────────────────────────────────────────────
# HELPERS
# ─────────────────────────────────────────────
def get_access_token() -> str:
    """
    Authenticate using Azure CLI credentials (run `az login` first).
    Falls back to interactive Device Code if CLI credentials are unavailable.
    """
    print("🔐 Authenticating with Azure...")
    try:
        credential = AzureCliCredential()
        token = credential.get_token("https://graph.microsoft.com/.default")
        print("   ✅ Authenticated via Azure CLI")
        return token.token
    except Exception:
        print("   ⚠️  Azure CLI credentials not found. Falling back to Device Code flow...")
        credential = DeviceCodeCredential(tenant_id=TENANT_ID)
        token = credential.get_token("https://graph.microsoft.com/.default")
        print("   ✅ Authenticated via Device Code")
        return token.token


def graph_request(method: str, path: str, token: str, payload: dict = None) -> dict:
    """Make an authenticated request to Microsoft Graph."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type":  "application/json",
    }
    url = f"{GRAPH_BASE_URL}{path}"
    response = requests.request(method, url, headers=headers, json=payload)

    if not response.ok:
        print(f"\n❌ Graph API error [{response.status_code}] on {method} {path}")
        print(f"   {response.text}")
        sys.exit(1)

    return response.json() if response.content else {}


def resolve_permission_ids(permission_names: List[str]) -> List[Dict]:
    """Convert human-readable permission names to Graph resource access objects."""
    resolved = []
    for name in permission_names:
        guid = GRAPH_PERMISSION_IDS.get(name)
        if not guid:
            print(f"   ⚠️  Unknown permission '{name}' — skipping. Add its GUID to GRAPH_PERMISSION_IDS.")
            continue
        resolved.append({"id": guid, "type": "Role"})  # Role = app-only permission
    return resolved


# ─────────────────────────────────────────────
# MAIN WORKFLOW
# ─────────────────────────────────────────────
def create_app_registration(token: str) -> dict:
    """Step 1: Create the App Registration in Azure Entra."""
    print(f"\n📋 Creating App Registration: '{APP_NAME}'...")

    permission_ids = resolve_permission_ids(GRAPH_PERMISSIONS)

    payload = {
        "displayName": APP_NAME,
        "signInAudience": "AzureADMyOrg",   # Single-tenant (your org only)
        "requiredResourceAccess": [
            {
                "resourceAppId": GRAPH_APP_ID,
                "resourceAccess": permission_ids,
            }
        ] if permission_ids else [],
    }

    app = graph_request("POST", "/applications", token, payload)
    print(f"   ✅ App Registration created")
    print(f"      App (Client) ID : {app['appId']}")
    print(f"      Object ID       : {app['id']}")
    return app


def create_service_principal(token: str, app_id: str) -> dict:
    """Step 2: Create a Service Principal for the app (required for auth & permissions)."""
    print(f"\n⚙️  Creating Service Principal...")

    sp = graph_request("POST", "/servicePrincipals", token, {"appId": app_id})
    print(f"   ✅ Service Principal created")
    print(f"      SP Object ID: {sp['id']}")
    return sp


def create_client_secret(token: str, app_object_id: str) -> str:
    """Step 3: Generate a client secret for Client Credentials flow."""
    print(f"\n🔑 Generating Client Secret (valid 2 years)...")

    payload = {
        "passwordCredential": {
            "displayName": f"{APP_NAME}-secret",
            "endDateTime": "2027-01-01T00:00:00Z",   # Adjust expiry as needed
        }
    }
    result = graph_request(
        "POST", f"/applications/{app_object_id}/addPassword", token, payload
    )
    secret_value = result["secretText"]
    print(f"   ✅ Client Secret generated (save this — it won't be shown again!)")
    return secret_value


def grant_admin_consent(token: str, sp_object_id: str) -> None:
    """
    Step 4: Grant admin consent for all app-only permissions.
    Requires a Global Admin or Privileged Role Administrator account.
    """
    if not GRAPH_PERMISSIONS:
        print("\n⏭️  No permissions configured — skipping admin consent.")
        return

    print(f"\n✅ Granting admin consent for {len(GRAPH_PERMISSIONS)} permission(s)...")

    # Look up the Microsoft Graph service principal in your tenant
    result = graph_request(
        "GET", f"/servicePrincipals?$filter=appId eq '{GRAPH_APP_ID}'", token
    )
    graph_sp_id = result["value"][0]["id"]

    permission_ids = resolve_permission_ids(GRAPH_PERMISSIONS)

    for perm in permission_ids:
        payload = {
            "clientId":    sp_object_id,
            "consentType": "AllPrincipals",
            "resourceId":  graph_sp_id,
            "scope":       "",                # Not used for app-only (Role) grants
            "principalId": None,
            # Use appRoleAssignment instead for app-only roles
        }

    # App-only permissions use appRoleAssignments (not oauth2PermissionGrants)
    for perm in permission_ids:
        role_payload = {
            "principalId": sp_object_id,
            "resourceId":  graph_sp_id,
            "appRoleId":   perm["id"],
        }
        graph_request(
            "POST",
            f"/servicePrincipals/{sp_object_id}/appRoleAssignments",
            token,
            role_payload,
        )
        time.sleep(0.5)  # Avoid throttling

    print(f"   ✅ Admin consent granted for all permissions")


def save_env_file(tenant_id: str, client_id: str, client_secret: str) -> None:
    """Save credentials to a .env file for use in your LangGraph agent."""
    env_content = f"""# Azure Entra credentials for {APP_NAME}
# Generated by create_azure_entra_agent.py
# ⚠️  Never commit this file to source control!

AZURE_TENANT_ID={tenant_id}
AZURE_CLIENT_ID={client_id}
AZURE_CLIENT_SECRET={client_secret}

# Usage in your LangGraph agent:
#   from azure.identity import ClientSecretCredential
#   credential = ClientSecretCredential(
#       tenant_id=os.getenv("AZURE_TENANT_ID"),
#       client_id=os.getenv("AZURE_CLIENT_ID"),
#       client_secret=os.getenv("AZURE_CLIENT_SECRET"),
#   )
"""
    with open(".env.langgraph", "w") as f:
        f.write(env_content)
    print(f"\n📄 Credentials saved to .env.langgraph")


def print_summary(tenant_id: str, client_id: str, client_secret: str, permissions: List[str]) -> None:
    """Print a final summary of what was created."""
    print("\n" + "═" * 55)
    print("  ✅  AZURE ENTRA APP REGISTRATION COMPLETE")
    print("═" * 55)
    print(f"  App Name      : {APP_NAME}")
    print(f"  Tenant ID     : {tenant_id}")
    print(f"  Client ID     : {client_id}")
    print(f"  Client Secret : {client_secret[:6]}{'*' * (len(client_secret) - 6)}")
    print(f"  Auth Flow     : Client Credentials (app-only)")
    print(f"  Permissions   : {', '.join(permissions) if permissions else 'None'}")
    print("═" * 55)
    print("\n  ⚠️  NEXT STEPS:")
    print("  1. Add credentials from .env.langgraph to your agent")
    print("  2. If not a Global Admin, ask an admin to grant consent")
    print("     in Azure Portal → App registrations → API permissions")
    print("  3. Install agent dependencies:")
    print("     pip install azure-identity msal msgraph-sdk")
    print("═" * 55 + "\n")


# ─────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────
def main():
    if TENANT_ID == "YOUR_TENANT_ID":
        print("❌ Please set TENANT_ID in the CONFIGURATION section before running.")
        sys.exit(1)

    token  = get_access_token()
    app    = create_app_registration(token)
    sp     = create_service_principal(token, app["appId"])
    secret = create_client_secret(token, app["id"])

    try:
        grant_admin_consent(token, sp["id"])
    except SystemExit:
        print("   ⚠️  Admin consent failed — you may need a Global Admin to approve")
        print("      in Azure Portal → App Registrations → API permissions → Grant admin consent")

    save_env_file(TENANT_ID, app["appId"], secret)
    print_summary(TENANT_ID, app["appId"], secret, GRAPH_PERMISSIONS)


if __name__ == "__main__":
    main()
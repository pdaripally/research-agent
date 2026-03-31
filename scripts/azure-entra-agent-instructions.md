# Azure Entra App Registration Setup Instructions

This document outlines the step-by-step process executed by the `create-azure-entra-agent.py` script, which automates creating an Azure Entra App Registration for a LangGraph agent with Microsoft Graph API permissions using Client Credentials flow.

## Prerequisites

- Azure CLI installed and logged in (`az login`)
- Python 3.x with required packages: `azure-identity`, `azure-mgmt-authorization`, `msal`, `requests`
- Edit the script's configuration section with your `TENANT_ID` and desired permissions

## Step-by-Step Process

### 1. Configuration Validation
- Checks if `TENANT_ID` is set (not the placeholder "YOUR_TENANT_ID").
- Exits if not configured.

### 2. Authentication
- Attempts authentication using Azure CLI credentials (`az login`).
- Falls back to interactive Device Code flow if CLI fails.
- Obtains access token for Microsoft Graph API.

### 3. Create App Registration
- Sends POST request to `/applications` endpoint.
- Sets display name, sign-in audience (single-tenant), and required resource access for Microsoft Graph permissions.
- Returns app details (App ID, Object ID).

### 4. Create Service Principal
- Sends POST request to `/servicePrincipals` endpoint.
- Creates a service principal for the app (required for authentication and permissions).
- Returns service principal Object ID.

### 5. Generate Client Secret
- Sends POST request to `/applications/{app_object_id}/addPassword`.
- Creates a password credential (client secret) valid for ~2 years.
- Returns the secret value (displayed once).

### 6. Grant Admin Consent
- Looks up Microsoft Graph service principal in the tenant.
- For each configured permission, creates app role assignments via `/servicePrincipals/{sp_id}/appRoleAssignments`.
- Requires Global Admin or Privileged Role Administrator privileges.
- Skips if no permissions are configured.

### 7. Save Credentials
- Writes a `.env.langgraph` file with:
  - `AZURE_TENANT_ID`
  - `AZURE_CLIENT_ID`
  - `AZURE_CLIENT_SECRET`
- Includes usage example for `ClientSecretCredential`.

### 8. Print Summary
- Displays created app details, permissions, and next steps (e.g., grant consent if not admin, install dependencies).

## Notes

- The script handles errors by exiting on Graph API failures.
- Admin consent may fail without Global Admin rights, requiring manual approval in Azure Portal.
- Never commit the generated `.env.langgraph` file to source control.
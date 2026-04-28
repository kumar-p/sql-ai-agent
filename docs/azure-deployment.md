# Azure Deployment Guide

Deploys the SQL Data Agent as an Azure Container App backed by Azure Database for PostgreSQL Flexible Server. Secrets are stored in Azure Key Vault and injected at runtime via Managed Identity — no credentials in environment variables or container images.

## Architecture

```mermaid
graph TB
    subgraph Internet
        User["User (Browser)"]
    end

    subgraph Azure
        subgraph "Container Apps Environment"
            CA["Container App\nsql-data-agent\n:8000"]
        end

        subgraph "Data & Secrets"
            PG["PostgreSQL Flexible Server\n(private endpoint)"]
            KV["Key Vault\n(secrets)"]
            ACR["Container Registry\n(Docker images)"]
            AI["Application Insights\n(telemetry)"]
        end

        MI["User-Assigned\nManaged Identity"]
    end

    LLM["LLM API\n(external)"]

    User -->|HTTPS| CA
    CA -->|Managed Identity| KV
    CA -->|private link| PG
    CA -->|pull image| ACR
    CA -->|OpenTelemetry| AI
    CA -->|HTTPS| LLM
    MI -.->|assigned to| CA
    MI -.->|Key Vault Secrets User| KV
    MI -.->|AcrPull| ACR
```

## Prerequisites

- [Azure CLI](https://learn.microsoft.com/en-us/cli/azure/install-azure-cli) (`az`) — logged in with `az login`
- Docker (to build and push the image)
- An Azure subscription

---

## 1. Set Variables

Define these once — all commands below reference them.

```bash
# Core identifiers
SUBSCRIPTION="<your-subscription-id>"
RESOURCE_GROUP="rg-sql-data-agent"
LOCATION="eastus"               # change to your preferred region

# Container Registry
ACR_NAME="sqlDataAgentAcr"      # globally unique, alphanumeric only
IMAGE_TAG="latest"

# PostgreSQL
PG_SERVER="sql-data-agent-pg"
PG_ADMIN_USER="pgadmin"
PG_ADMIN_PASSWORD="<strong-password>"   # min 8 chars, mixed case + digit + symbol
PG_DATABASE="agentdb"

# Key Vault
KV_NAME="kv-sql-data-agent"     # globally unique, 3-24 chars

# Container Apps
ACA_ENV="sql-data-agent-env"
ACA_APP="sql-data-agent"

# Managed Identity
MI_NAME="id-sql-data-agent"

# Application Insights
AI_NAME="sql-data-agent-ai"

az account set --subscription "$SUBSCRIPTION"
```

---

## 2. Create Resource Group

```bash
az group create \
  --name "$RESOURCE_GROUP" \
  --location "$LOCATION"
```

---

## 3. Container Registry

```bash
az acr create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$ACR_NAME" \
  --sku Basic \
  --admin-enabled false

ACR_LOGIN_SERVER=$(az acr show \
  --name "$ACR_NAME" \
  --query loginServer -o tsv)
```

---

## 4. Build & Push Image

Run from the **repo root** (the Dockerfile uses a multi-stage build that includes the frontend):

```bash
az acr build \
  --registry "$ACR_NAME" \
  --image "sql-data-agent:$IMAGE_TAG" \
  --file backend/Dockerfile \
  .
```

> `az acr build` sends the build context to ACR and builds in the cloud — no local Docker daemon required. Re-run this command for every new release.

---

## 5. PostgreSQL Flexible Server

```bash
az postgres flexible-server create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$PG_SERVER" \
  --location "$LOCATION" \
  --admin-user "$PG_ADMIN_USER" \
  --admin-password "$PG_ADMIN_PASSWORD" \
  --sku-name "Standard_B2s" \
  --tier Burstable \
  --version 16 \
  --storage-size 32 \
  --public-access None        # no public internet access

# Create the application database
az postgres flexible-server db create \
  --resource-group "$RESOURCE_GROUP" \
  --server-name "$PG_SERVER" \
  --database-name "$PG_DATABASE"
```

Note the FQDN for the connection string:

```bash
PG_FQDN=$(az postgres flexible-server show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$PG_SERVER" \
  --query fullyQualifiedDomainName -o tsv)

DATABASE_URL="postgresql://${PG_ADMIN_USER}:${PG_ADMIN_PASSWORD}@${PG_FQDN}/${PG_DATABASE}?sslmode=require"
```

### Seed the database

Connect via the Azure portal's built-in query editor or a bastion host, then run:

```bash
# From scripts/ in the repo
psql "$DATABASE_URL" -f backend/scripts/create_readonly_user.sql
```

---

## 6. Key Vault

```bash
az keyvault create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$KV_NAME" \
  --location "$LOCATION" \
  --enable-rbac-authorization true    # use RBAC, not access policies
```

Store all application secrets. Key Vault secret names map to settings fields with underscores replaced by dashes (e.g. `database_url` → `database-url`):

```bash
az keyvault secret set --vault-name "$KV_NAME" --name "database-url"  --value "$DATABASE_URL"
az keyvault secret set --vault-name "$KV_NAME" --name "llm-api-key"   --value "<your-llm-api-key>"
az keyvault secret set --vault-name "$KV_NAME" --name "llm-model"     --value "gpt-4o"
az keyvault secret set --vault-name "$KV_NAME" --name "api-key"       --value "<strong-api-key-for-http-auth>"

# Optional: set a custom base URL if using a non-OpenAI endpoint
# az keyvault secret set --vault-name "$KV_NAME" --name "llm-base-url" --value "<base-url>"
```

---

## 7. Managed Identity

```bash
az identity create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$MI_NAME"

MI_CLIENT_ID=$(az identity show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$MI_NAME" \
  --query clientId -o tsv)

MI_PRINCIPAL_ID=$(az identity show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$MI_NAME" \
  --query principalId -o tsv)

MI_RESOURCE_ID=$(az identity show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$MI_NAME" \
  --query id -o tsv)
```

Grant the identity **Key Vault Secrets User** (read secrets):

```bash
KV_RESOURCE_ID=$(az keyvault show \
  --name "$KV_NAME" \
  --query id -o tsv)

az role assignment create \
  --role "Key Vault Secrets User" \
  --assignee "$MI_PRINCIPAL_ID" \
  --scope "$KV_RESOURCE_ID"
```

Grant the identity **AcrPull** (pull images):

```bash
ACR_RESOURCE_ID=$(az acr show \
  --name "$ACR_NAME" \
  --query id -o tsv)

az role assignment create \
  --role "AcrPull" \
  --assignee "$MI_PRINCIPAL_ID" \
  --scope "$ACR_RESOURCE_ID"
```

---

## 8. Application Insights

```bash
az monitor app-insights component create \
  --resource-group "$RESOURCE_GROUP" \
  --app "$AI_NAME" \
  --location "$LOCATION" \
  --kind web

AI_CONN_STRING=$(az monitor app-insights component show \
  --resource-group "$RESOURCE_GROUP" \
  --app "$AI_NAME" \
  --query connectionString -o tsv)

# Store in Key Vault
az keyvault secret set \
  --vault-name "$KV_NAME" \
  --name "applicationinsights-connection-string" \
  --value "$AI_CONN_STRING"
```

---

## 9. Container Apps Environment

```bash
az containerapp env create \
  --resource-group "$RESOURCE_GROUP" \
  --name "$ACA_ENV" \
  --location "$LOCATION"
```

---

## 10. Deploy the Container App

The app reads secrets from Key Vault at startup via `SECRET_STORE=azure`. Only non-secret configuration is passed as environment variables.

```bash
az containerapp create \
  --resource-group "$RESOURCE_GROUP" \
  --environment "$ACA_ENV" \
  --name "$ACA_APP" \
  --image "${ACR_LOGIN_SERVER}/sql-data-agent:${IMAGE_TAG}" \
  --registry-server "$ACR_LOGIN_SERVER" \
  --registry-identity "$MI_RESOURCE_ID" \
  --user-assigned "$MI_RESOURCE_ID" \
  --target-port 8000 \
  --ingress external \
  --min-replicas 1 \
  --max-replicas 5 \
  --cpu 1 \
  --memory 2Gi \
  --env-vars \
      SECRET_STORE=azure \
      AZURE_KEY_VAULT_URL="https://${KV_NAME}.vault.azure.net/" \
      AZURE_CLIENT_ID="$MI_CLIENT_ID" \
      OTEL_EXPORTER=azure \
      OTEL_SERVICE_NAME=sql-data-agent

# Retrieve the public URL
APP_URL=$(az containerapp show \
  --resource-group "$RESOURCE_GROUP" \
  --name "$ACA_APP" \
  --query "properties.configuration.ingress.fqdn" -o tsv)

echo "App running at: https://$APP_URL"
```

> `AZURE_CLIENT_ID` tells `DefaultAzureCredential` which user-assigned identity to use, ensuring it does not accidentally pick up a system-assigned identity.

---

## 11. Verify Deployment

```bash
# Health check
curl "https://$APP_URL/health"
# Expected: {"status":"ok"}

# Schema endpoint (requires API key set in Key Vault as 'api-key')
curl -H "X-API-Key: <your-api-key>" "https://$APP_URL/api/schema"

# Query endpoint
curl -X POST "https://$APP_URL/api/query" \
  -H "Content-Type: application/json" \
  -H "X-API-Key: <your-api-key>" \
  -d '{"question": "How many rows are in each table?"}'
```

---

## 12. Update / Redeploy

After pushing a code change, rebuild and restart:

```bash
# Rebuild and push updated image
az acr build \
  --registry "$ACR_NAME" \
  --image "sql-data-agent:$IMAGE_TAG" \
  --file backend/Dockerfile \
  .

# Trigger a new revision in Container Apps
az containerapp update \
  --resource-group "$RESOURCE_GROUP" \
  --name "$ACA_APP" \
  --image "${ACR_LOGIN_SERVER}/sql-data-agent:${IMAGE_TAG}"
```

Use date-stamped tags (e.g. `$(date +%Y%m%d%H%M%S)`) instead of `latest` in production to enable rollback via `az containerapp revision activate`.

---

## Resource Summary

| Resource | Name | Purpose |
|----------|------|---------|
| Resource Group | `rg-sql-data-agent` | Logical container for all resources |
| Container Registry | `sqlDataAgentAcr` | Stores Docker images |
| PostgreSQL Flexible Server | `sql-data-agent-pg` | Application database |
| Key Vault | `kv-sql-data-agent` | Secrets (DB URL, LLM key, API key) |
| Managed Identity | `id-sql-data-agent` | Passwordless access to KV and ACR |
| Container Apps Environment | `sql-data-agent-env` | Networking + logging plane |
| Container App | `sql-data-agent` | Running application |
| Application Insights | `sql-data-agent-ai` | Distributed traces and logs |

## Environment Variables Reference

Only non-secret values are set as environment variables on the Container App. Everything else is pulled from Key Vault at startup.

| Variable | Value | Notes |
|----------|-------|-------|
| `SECRET_STORE` | `azure` | Activates `AzureKeyVaultSecretStore` in `secret_store.py` |
| `AZURE_KEY_VAULT_URL` | `https://<kv-name>.vault.azure.net/` | Vault to read secrets from |
| `AZURE_CLIENT_ID` | `<managed-identity-client-id>` | Pins `DefaultAzureCredential` to the correct identity |
| `OTEL_EXPORTER` | `azure` | Sends telemetry to Application Insights |
| `OTEL_SERVICE_NAME` | `sql-data-agent` | Service name in Application Insights traces |

## Key Vault Secret Reference

| Secret name | Maps to setting | Description |
|-------------|----------------|-------------|
| `database-url` | `database_url` | Full PostgreSQL DSN |
| `llm-api-key` | `llm_api_key` | LLM provider API key |
| `llm-model` | `llm_model` | e.g. `gpt-4o` |
| `llm-base-url` | `llm_base_url` | Optional — non-OpenAI base URL |
| `api-key` | `api_key` | `X-API-Key` value for HTTP auth |
| `applicationinsights-connection-string` | `applicationinsights_connection_string` | Application Insights telemetry |

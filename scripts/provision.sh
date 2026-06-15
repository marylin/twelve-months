#!/usr/bin/env bash
# Budget-capped provisioning for Twelve Months. Run AFTER `az login`.
# Creates ONE resource group with: an AI Services (Foundry) account + 3 small model deployments,
# Azure AI Search (Free), Content Safety (F0), and a $15 budget alert. Cheapest viable config.
# Re-runnable. Writes connection values to ./.env. Tear down with scripts/teardown.sh.
set -euo pipefail

RG="${RG:-rg-twelve-months}"
LOC="${LOC:-eastus2}"
SUFFIX="${SUFFIX:-$RANDOM}"
ACCT="${ACCT:-tmonths${SUFFIX}}"
SEARCH="${SEARCH:-tmonthssearch${SUFFIX}}"
CS="${CS:-tmonthscs${SUFFIX}}"
STORY_MODEL="${FOUNDRY_MODEL_STORYTELLER:-gpt-4.1}"
FAST_MODEL="${FOUNDRY_MODEL_FAST:-gpt-4.1-mini}"
EMBED_MODEL="${FOUNDRY_EMBED_MODEL:-text-embedding-3-small}"

echo "==> Subscription: $(az account show --query name -o tsv)"
echo "==> Region: $LOC   Resource group: $RG"

# fresh subscriptions need resource providers registered before these resource types can be created
echo "==> registering resource providers (one-time per subscription; may take a minute)"
for ns in Microsoft.CognitiveServices Microsoft.Search Microsoft.Consumption; do
  az provider register --namespace "$ns" --wait -o none 2>/dev/null || true
done

az group create -n "$RG" -l "$LOC" -o none
echo "==> Resource group ready"

# --- AI Services (Foundry) account (free to create; pay per token) ---
az cognitiveservices account create -n "$ACCT" -g "$RG" -l "$LOC" \
  --kind AIServices --sku S0 --custom-domain "$ACCT" --yes -o none
AOAI_ENDPOINT="$(az cognitiveservices account show -n "$ACCT" -g "$RG" --query properties.endpoint -o tsv)"
AOAI_KEY="$(az cognitiveservices account keys list -n "$ACCT" -g "$RG" --query key1 -o tsv)"
echo "==> AI Services account ready: $AOAI_ENDPOINT"
# also grant the signed-in user the inference role (in case we switch to Entra auth)
USER_OID="$(az ad signed-in-user show --query id -o tsv 2>/dev/null || true)"
ACCT_ID="$(az cognitiveservices account show -n "$ACCT" -g "$RG" --query id -o tsv)"
[ -n "$USER_OID" ] && az role assignment create --assignee "$USER_OID" \
  --role "Cognitive Services OpenAI User" --scope "$ACCT_ID" -o none 2>/dev/null || true

# --- deploy models, picking a version actually available in this region ---
deploy_model () {
  local depname="$1" modelname="$2" cap="$3"
  local ver
  ver="$(az cognitiveservices account list-models -n "$ACCT" -g "$RG" \
        --query "sort_by([?name=='${modelname}'], &version)[-1].version" -o tsv 2>/dev/null || true)"
  if [ -z "$ver" ]; then echo "!! $modelname not available in $LOC; skipping"; return 1; fi
  echo "==> deploying $depname ($modelname v$ver, cap ${cap}K TPM)"
  az cognitiveservices account deployment create -n "$ACCT" -g "$RG" \
    --deployment-name "$depname" --model-name "$modelname" --model-version "$ver" \
    --model-format OpenAI --sku-name GlobalStandard --sku-capacity "$cap" -o none
}
deploy_model "$FAST_MODEL"  "$FAST_MODEL"  30
deploy_model "$STORY_MODEL" "$STORY_MODEL" 10 || deploy_model "$STORY_MODEL" "gpt-4o" 10
deploy_model "$EMBED_MODEL" "$EMBED_MODEL" 10 || true

# --- Azure AI Search, Free tier ($0; one per subscription) ---
if az search service create -n "$SEARCH" -g "$RG" -l "$LOC" --sku free -o none 2>/dev/null; then
  echo "==> Azure AI Search (Free) ready"
else
  echo "!! Free Search tier unavailable (already used?). Re-run with SEARCH_SKU=basic to use Basic (~\$0.10/hr); tear down same day."
  [ "${SEARCH_SKU:-}" = "basic" ] && az search service create -n "$SEARCH" -g "$RG" -l "$LOC" --sku basic -o none
fi
SEARCH_EP="https://${SEARCH}.search.windows.net"

# --- Content Safety, free tier ---
az cognitiveservices account create -n "$CS" -g "$RG" -l "$LOC" --kind ContentSafety --sku F0 --yes -o none 2>/dev/null \
  && CS_EP="$(az cognitiveservices account show -n "$CS" -g "$RG" --query properties.endpoint -o tsv)" \
  || { echo "!! Content Safety F0 unavailable; input safety will no-op"; CS_EP=""; }

# --- budget alert ($15) ---
SUBID="$(az account show --query id -o tsv)"
az consumption budget create --budget-name tmonths-budget --amount 15 --category Cost \
  --time-grain Monthly --resource-group "$RG" \
  --start-date "$(date +%Y-%m-01)" --end-date "$(date -d '+2 month' +%Y-%m-01 2>/dev/null || echo 2026-08-01)" \
  -o none 2>/dev/null && echo "==> \$15 budget alert set" || echo "!! budget create skipped (set one in portal if wanted)"

# --- write .env ---
cat > .env <<EOF
FOUNDRY_PROJECT_ENDPOINT=
AZURE_OPENAI_ENDPOINT=${AOAI_ENDPOINT}
AZURE_OPENAI_KEY=${AOAI_KEY}
AZURE_OPENAI_API_VERSION=2024-10-21
FOUNDRY_MODEL_STORYTELLER=${STORY_MODEL}
FOUNDRY_MODEL_FAST=${FAST_MODEL}
FOUNDRY_EMBED_MODEL=${EMBED_MODEL}
SEARCH_ENDPOINT=${SEARCH_EP}
SEARCH_INDEX=
FOUNDRY_IQ_KB=
AZURE_CONTENT_SAFETY_ENDPOINT=${CS_EP}
GAME_SEED=demo-1
RG=${RG}
ACCT=${ACCT}
SEARCH=${SEARCH}
EOF
echo "==> wrote .env"
echo "==> DONE. Next: scripts/foundry_iq.sh to build the grounding index."

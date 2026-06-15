#!/usr/bin/env bash
# Delete ALL Twelve Months Azure resources to stop spend. Run after the demo is recorded.
set -euo pipefail
RG="${RG:-rg-twelve-months}"
echo "Deleting resource group $RG (this stops all spend)..."
az group delete -n "$RG" --yes --no-wait
echo "Delete requested. Verify in the portal that $RG is gone."

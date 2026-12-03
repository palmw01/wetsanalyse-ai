#!/usr/bin/env bash
# `az_opnieuw <az-argumenten>`: een az-aanroep die bij een tijdelijke fout tot vier keer opnieuw gaat, met een groeiende
# wachttijd. Tijdelijk is een netwerkfout, een time-out, 429 of een 5xx van Azure: 17 nov 2026 viel de uitrol van
# graph-qa om op "Network is unreachable" naar management.azure.com, terwijl het image al gebouwd was. Elke andere fout
# (een app die niet bestaat, geen rechten, een ongeldig argument) gaat meteen door met de exitcode van az.
#
# Gebruik: `source .github/scripts/az_opnieuw.sh` en dan `az_opnieuw containerapp update ...`. De publish-workflows,
# promote en rollback doen hun login en image-swap zo; `tests/poort/test_uitrolpoort.py` bewaakt dat.
AZ_OPNIEUW_TIJDELIJK='Network is unreachable|ConnectionError|Connection reset|Connection aborted|Max retries exceeded|timed out|Timeout|ServerTimeout|Temporary failure|Name or service not known|TooManyRequests|429|500 |502 |503 |504 |InternalServerError|ServiceUnavailable|GatewayTimeout'

az_opnieuw() {
  local poging uit rc=1
  for poging in 1 2 3 4; do
    uit=$(az "$@" 2>&1) && { [[ -n "$uit" ]] && printf '%s\n' "$uit"; return 0; }
    rc=$?
    if ! grep -qE "$AZ_OPNIEUW_TIJDELIJK" <<<"$uit"; then
      printf '%s\n' "$uit" >&2
      return "$rc"
    fi
    [[ "$poging" -lt 4 ]] || break
    echo "::warning::az $1 $2: tijdelijke fout (poging $poging van 4), opnieuw over $((poging * 15)) s"
    sleep $((poging * 15))
  done
  printf '%s\n' "$uit" >&2
  return "$rc"
}

# `az_lees <az-argumenten>`: een lezende az-aanroep die "bestaat niet" onderscheidt van "ging mis". De uitvoer staat in
# `AZ_UIT` (stdout alleen: een waarschuwing op stderr hoort niet in een secret of image-ref). Uitkomst:
#   0 = gelukt, 1 = bestaat niet (ResourceNotFound, SecretNotFound en dergelijke), 2 = een andere fout, ook na de herhalingen.
# Een tijdelijke fout gaat opnieuw, net als bij `az_opnieuw`. Roep hem aan als `az_lees … || st=$?`, niet binnen `$(…)`:
# daar gaat een fout onder `set -e` verloren. Zonder dit onderscheid gold elke fout als "bestaat niet", en dan sloeg een
# uitrol zich stil over of genereerde een infra-deploy nieuwe secrets (review 28 nov 2026).
AZ_NIET_GEVONDEN='NotFound|[Nn]ot found|could not be found|does not exist'

# AZ_UIT is de uitvoer voor wie az_lees aanroept; shellcheck ziet die lezer niet (SC2034).
# shellcheck disable=SC2034
az_lees() {
  local poging fout
  fout=$(mktemp)
  AZ_UIT=""
  for poging in 1 2 3 4; do
    if AZ_UIT=$(az "$@" 2>"$fout"); then rm -f "$fout"; return 0; fi
    AZ_UIT=""
    if grep -qE "$AZ_NIET_GEVONDEN" "$fout"; then rm -f "$fout"; return 1; fi
    grep -qE "$AZ_OPNIEUW_TIJDELIJK" "$fout" || break
    [[ "$poging" -lt 4 ]] || break
    # Naar stderr: wie `$(az_lees …)` leest, krijgt anders de waarschuwing in de waarde.
    echo "::warning::az $1 $2: tijdelijke fout (poging $poging van 4), opnieuw over $((poging * 15)) s" >&2
    sleep $((poging * 15))
  done
  cat "$fout" >&2
  rm -f "$fout"
  return 2
}

#!/usr/bin/env bash
# `op_digest <image-ref>`: dezelfde image als `<repo>@sha256:…`. Een ref die al op een digest staat, blijft zoals hij is;
# een tag (`:latest`, `:sha-…`) wordt opgezocht in het register. Geeft 1 als dat niet lukt.
#
# Waarom (review ronde 2, 29 nov 2026). `promote.yml` neemt over wat er op acceptatie draait. Na een infra-deploy op een
# verse straat is dat de bicep-default `:latest`, een tag die met elke build van master meeschuift. Promote toetste het
# revisielabel van die tag en zette dezelfde tag op productie: elke herstart van een replica haalde daarna de nieuwste
# master-build op, niet wat getoetst was. En de stap die `prd` zet, sneed `${img%@*}` af en strandde op `…:latest:prd`.
#
# Gebruik: `source .github/scripts/image_digest.sh` en dan `ref=$(op_digest "$image")`.
op_digest() {
  local ref="$1" repo digest
  if [[ "$ref" == *@sha256:* ]]; then
    printf '%s\n' "$ref"
    return 0
  fi
  repo="$ref"
  # De tag staat achter de laatste `:`, maar alleen als daar geen `/` meer na komt (`host:5000/naam` is een poort).
  if [[ "${ref##*/}" == *:* ]]; then repo="${ref%:*}"; fi
  digest=$(docker buildx imagetools inspect "$ref" --format '{{ .Manifest.Digest }}' 2>/dev/null) || return 1
  [[ "$digest" == sha256:* ]] || return 1
  printf '%s@%s\n' "$repo" "$digest"
}

#!/bin/bash
# Meting regie langs het scenario, stap 3: de fasen doorlopen. Per ronde *volgende fase* (het plan van nu) en de
# bevestiging daarvan, met de stand na elke fase. Stopt als er geen knop meer is of na <max> rondes.
# Gebruik: bash lus.sh <werkgebied_id> <gesprek_id> <beginnummer> <max>
wg=$1; gesprek=$2; nr=$3; max=$4
for ((i = 0; i < max; i++)); do
  n=$(printf "%02d" $((nr + 2 * i)))
  node stap.mjs . "$wg" "$gesprek" "$n-plan" 0000000000000000 > "$n-plan.log" 2>&1
  plan=$(node -e "const d=require('./$n-plan.json');process.stdout.write(d.bevestiging&&d.bevestiging.plan_id!=='0000000000000000'?d.bevestiging.plan_id:'')")
  head -c 400 <(sed -n '/--- tekst ---/,$p' "$n-plan.log"); echo
  [ -z "$plan" ] && { echo "geen plan meer na ronde $i"; break; }
  m=$(printf "%02d" $((nr + 2 * i + 1)))
  node stap.mjs . "$wg" "$gesprek" "$m-fase" "$plan" > "$m-fase.log" 2>&1
  node -e "const d=require('./$m-fase.json');console.log('$m', d.seconden+'s', d.tokens+' tokens', d.taken.length+' taken', JSON.stringify(d.stand.onderwerpen.map(o=>o.onderwerp+'='+o.stand)))"
done

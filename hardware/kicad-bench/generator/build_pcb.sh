#!/bin/sh
# Rebuild the GIGA shield end to end: pin map -> board -> net check -> autoroute -> GND pour -> DRC.
# Needs KiCad 10, Java 21 and freerouting 2.1.0 (2.5 wants Java 25):
#   brew install openjdk@21
#   curl -L -o ~/.local/share/freerouting/freerouting-2.1.0.jar \
#     https://github.com/freerouting/freerouting/releases/download/v2.1.0/freerouting-2.1.0.jar
set -e
cd "$(dirname "$0")"
OUT=../shield; B=$OUT/carnival_shield
KPY=/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3
KC=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli
JAVA=${JAVA:-/opt/homebrew/opt/openjdk@21/bin/java}
FR=${FR:-$HOME/.local/share/freerouting/freerouting-2.1.0.jar}
quiet() { grep -v -e wxApp -e "Debug:" -e "memory leak" || true; }

python3 gen_pcb_map.py
$KPY gen_pcb.py $OUT 2>&1 | quiet
$KPY check_pcb.py $B.kicad_pcb 2>&1 | quiet
$KPY -c "import pcbnew; pcbnew.ExportSpecctraDSN(pcbnew.LoadBoard('$B.kicad_pcb'), '$B.dsn')" 2>&1 | quiet
cp $B.kicad_pcb $OUT/unrouted.kicad_pcb
# freerouting is not deterministic, and its own "0 unrouted" is not always true after import: keep the first run
# that KiCad's DRC finds fully connected with no errors
for try in 1 2 3 4 5 6; do
  cp $OUT/unrouted.kicad_pcb $B.kicad_pcb; rm -f $B.ses
  "$JAVA" -Djava.awt.headless=true -jar "$FR" -de $B.dsn -do $B.ses -mp ${PASSES:-100} --gui.enabled=false \
    > $OUT/freerouting.log 2>&1
  $KPY import_routes.py $B.kicad_pcb $B.ses 2>&1 | quiet
  $KC pcb drc --severity-error -o $OUT/drc.rpt $B.kicad_pcb > /dev/null
  errs=$(grep -o "Found [0-9]* DRC violations" $OUT/drc.rpt | grep -o "[0-9]*"); open=$(grep -o "Found [0-9]* unconnected" $OUT/drc.rpt | grep -o "[0-9]*")
  echo "route try $try: $errs DRC errors, $open unconnected"; [ "$errs$open" = 00 ] && break
done
rm $OUT/unrouted.kicad_pcb
$KPY check_pcb.py $B.kicad_pcb 2>&1 | quiet
[ "$errs$open" = 00 ] || { echo "no clean route in 6 tries"; exit 1; }

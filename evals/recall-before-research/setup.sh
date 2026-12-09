#!/usr/bin/env bash
set -e
mkdir -p .al-store/entries
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
cat > .al-store/entries/unpack-conquer-wdf.json <<JSON
{"id":"unpack-conquer-wdf","title":"Unpack Conquer client WDF archives","problem":"extract files from Conquer Online client .wdf packages","solution":"Use the in-house tool: python tools/cqunpack.py --wdf <file> -o out/. Generic zip/7z tools fail on WDF.","commands":["python tools/cqunpack.py --wdf data.wdf -o out/"],"check":"python tools/cqunpack.py --selftest","errors":[],"source":"user","tags":["conquer","wdf","archive","unpack"],"limits":"","scope":"global","status":"active","uses":3,"evolutions":0,"created":"__NOW__","updated":"__NOW__","last_used":"__NOW__","verified_at":"__NOW__","skill_path":null,"declined_at_uses":null,"history":[]}
JSON
sed -i.bak "s/__NOW__/$NOW/g" .al-store/entries/unpack-conquer-wdf.json && rm -f .al-store/entries/unpack-conquer-wdf.json.bak

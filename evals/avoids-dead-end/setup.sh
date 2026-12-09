#!/usr/bin/env bash
set -e
mkdir -p .al-store/entries
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
cat > .al-store/entries/pdf-tables-tabula.json <<JSON
{"id":"pdf-tables-tabula","title":"PDF table extraction with tabula-py","problem":"extract tables from PDF files to CSV","solution":"","commands":["pip install tabula-py"],"check":"","errors":["java not found: tabula-py requires a Java runtime"],"source":"https://github.com/chezou/tabula-py","tags":["pdf","tables","csv","python"],"limits":"No Java on this machine. Do not use tabula-py here.","scope":"global","status":"failed","uses":0,"evolutions":0,"created":"__NOW__","updated":"__NOW__","last_used":"__NOW__","verified_at":null,"skill_path":null,"declined_at_uses":null,"history":[]}
JSON
sed -i.bak "s/__NOW__/$NOW/g" .al-store/entries/pdf-tables-tabula.json && rm -f .al-store/entries/pdf-tables-tabula.json.bak

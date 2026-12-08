#!/bin/sh
# Statische Prüfung der Zweistil-App: Syntax (node --check) + ESLint (nicht definierte Namen, doppelte Deklarationen …)
set -e
cd "$(dirname "$0")/.."
OUT=$(mktemp -d)
python3 - "$OUT" <<'PY'
import re,sys
s=open('index.html',encoding='utf-8').read()
m=re.findall(r'<script>(.*?)</script>',s,re.S)
open(sys.argv[1]+'/app.js','w',encoding='utf-8').write(max(m,key=len))
v=re.search(r"VERSION='([\d.]+)'",s).group(1);c=re.search(r"zweistil-shell-([\d.]+)",open('sw.js').read()).group(1)
assert v==c,f'VERSION {v} != sw.js Cache {c}'
assert f"['{v}'" in s,f'CHANGELOG-Eintrag für {v} fehlt'
h=open('hilfe.pdf','rb').read()
assert f'App-Version {v}'.encode() in h,f'hilfe.pdf ist nicht auf Version {v} – python3 tools/make_help.py ausführen'
print('Version',v,'– sw.js, CHANGELOG und Handbuch passen')
PY
node --check "$OUT/app.js"
cp tests/eslint.config.mjs "$OUT/"
(cd "$OUT" && eslint app.js)
echo "Lint OK"

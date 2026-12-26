#!/bin/bash
export NODE_PATH=$(npm root -g); H=$PWD/public/index.html; W=$PWD/SkorHane-Worker.js; mkdir -p /tmp/o; cp tests/js/storage_guard.js /tmp/o/sg.js; cp tests/js/wiki_players_ui.js /tmp/o/wp.js
node --no-warnings tests/js/wiki_players_worker.mjs $W | tail -1 > /tmp/o/kariyer.json
GC="await pg.addInitScript(()=>{setInterval(()=>{try{gc()}catch(_){}},15)});"
for s in sg wp; do sed -e "s#chromium.launch()#chromium.launch({args:['--js-flags=--expose-gc']})#" -e "s#await pg.goto('file://'+process.argv\[2\]);#${GC}await pg.goto('file://'+process.argv[2]);#" /tmp/o/$s.js > /tmp/o/${s}_gc.js; done
bir() { # betik ad tekrar
  for i in $(seq 1 $3); do DEBUG=pw:protocol timeout 200 node /tmp/o/$1.js $H /tmp/o/kariyer.json > /tmp/o/$2.out 2> /tmp/o/$2.err; r=$?
    if [ $r -ne 0 ]; then echo "HATA $1 #$i kod=$r"; grep -a -v "pw:protocol" /tmp/o/$2.err | head -6 | cut -c1-300; grep -a -o '"error":{[^}]*}' /tmp/o/$2.err | sort | uniq -c | head -6; grep -a -n 'frameNavigated"\|executionContextsCleared\|targetCrashed\|frameStartedLoading\|frameRequestedNavigation\|frameScheduledNavigation\|detachedFromTarget' /tmp/o/$2.err | tail -8 | cut -c1-420; fi
    echo "$1 $i $r" >> /tmp/o/ozet.txt; done; }
K=$PWD/.github/olcum/pw_wait.cjs; cp /tmp/o/sg.js /tmp/o/sg_yok.js; cp /tmp/o/sg.js /tmp/o/sg_yok2.js; cp /tmp/o/wp.js /tmp/o/wp_yok.js
bir sg a 70 & bir sg b 70 & ( export NODE_OPTIONS="--require $K"; bir sg_yok c 70 ) & ( export NODE_OPTIONS="--require $K"; bir sg_yok2 d 55; bir wp_yok d 3 ) & wait
echo "=== özet (betik: çalışma / hata)"; awk '{n[$1]++; if($3!=0)h[$1]++} END{for(k in n)print k, n[k], h[k]+0}' /tmp/o/ozet.txt; node -v; node -e "const {chromium}=require('playwright');(async()=>{const b=await chromium.launch();console.log(b.version());await b.close()})()"

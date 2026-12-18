for i in $(seq 1 24); do
  case $((i%4)) in
   0) u="/pitch-team-stats?code=tur.1&season=2026&team=Be%C5%9Fikta%C5%9F&offset=0&limit=10&b=$i";;
   1) u="/roster?code=swe.1&id=2720&af=&tsdb=&name=Malm%C3%B6%20FF&season=2026&b=$i";;
   2) u="/pitch-team-stats?code=eng.1&season=2026&team=Arsenal&offset=0&limit=10&b=$i";;
   3) u="/roster?code=tur.1&id=1895&af=&tsdb=&name=Be%C5%9Fikta%C5%9F&season=2026&b=$i";;
  esac
  ( curl -s -o /tmp/bb_$i.txt -w "BURST $i %{http_code} %{time_total} $u\n" "https://skor3.overg7496.workers.dev$u"; head -c 140 /tmp/bb_$i.txt | tr '\n' ' ' | sed "s/^/BURSTBODY $i /"; echo ) &
done; wait

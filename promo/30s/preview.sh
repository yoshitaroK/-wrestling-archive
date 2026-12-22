#!/bin/sh
# 小さい画面で通し見を作る(3つに分けて同時に)
cd /tmp/claude-0/s/558701629435/scratchpad/promo
W=${1:-960}; H=${2:-540}; SUB=${3:-3}
for s in "0 300 a" "300 600 b" "600 900 c"; do set -- $s; node render.mjs seg $1 $2 out/prev/$3.mkv --w $W --h $H --sub $SUB --crf 14 > out/prev/$3.log 2>&1 & done; wait
printf "file 'a.mkv'\nfile 'b.mkv'\nfile 'c.mkv'\n" > out/prev/l.txt
ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -i out/prev/l.txt -i audio/mix.wav -c:v libx264 -preset fast -crf 18 -pix_fmt yuv420p -c:a aac -b:a 192k -shortest out/preview.mp4
tail -qn1 out/prev/*.log

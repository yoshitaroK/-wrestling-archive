#!/bin/sh
# 本番(1920×1080)の書き出し。3秒ずつ10本に分け、3本ずつ同時に。できている本はとばす(途中で止まっても続きから)
# 使い方: ./final.sh [作り直す本の番号 …]
cd /tmp/claude-0/s/558701629435/scratchpad/promo; mkdir -p out/fin
for k in "$@"; do rm -f out/fin/$k.mkv out/fin/$k.ok; done
seq 0 9 | xargs -P3 -I{} sh -c '[ -f out/fin/{}.ok ] && exit 0; a=$(({}*90)); b=$((a+90)); node render.mjs seg $a $b out/fin/{}.mkv --w 1920 --h 1080 --sub ${SUB:-10} --crf 8 > out/fin/{}.log 2>&1 && grep -q "^done" out/fin/{}.log && touch out/fin/{}.ok'
ls out/fin/*.ok | wc -l

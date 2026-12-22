#!/bin/sh
# 記録と素材のコードをブランチに保存する(写真・フォント・動画は入れない。作り直せるため)
cd /tmp/claude-0/s/558701629435/scratchpad/promo
D=repo/promo/30s; mkdir -p $D/web $D/audio
cp web/*.js web/film.html $D/web/ 2>/dev/null; rm -f $D/web/three.module.min.js
cp *.mjs *.py save.sh sel.json $D/ 2>/dev/null; cp cut/run.mjs $D/cut_run.mjs; cp audio/*.py $D/audio/ 2>/dev/null; cp web/img/cut/box.json $D/ 2>/dev/null
cd repo && git add promo && git diff --cached --quiet || (git commit -q -m "30秒プロモ動画: $1

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_019NEBbDwAz47t8SLnogPi5c" && git push -q origin claude/promo-video-30s 2>&1 | grep -v '^remote' ; git log --oneline -1)

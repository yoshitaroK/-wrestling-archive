#!/bin/sh
# 10本と音を合わせて、完成版(out/promo.mp4)と、LINE などで送りやすい軽い版(out/promo_light.mp4)を作る
cd /tmp/claude-0/s/558701629435/scratchpad/promo/out/fin
for i in 0 1 2 3 4 5 6 7 8 9; do echo "file '$i.mkv'"; done > l.txt
VF="scale=in_range=tv:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709,format=yuv420p"
CO="-colorspace bt709 -color_primaries bt709 -color_trc bt709 -color_range tv"
M="-metadata title=JAPAN_WRESTLING_CHANNEL -movflags +faststart -shortest"
ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -r 30 -i l.txt -i ../../audio/mix.wav -vf "$VF" -c:v libx264 -preset slow -crf ${CRF:-19} -maxrate 24M -bufsize 36M -profile:v high -level 4.2 -g 60 $CO -c:a aac -b:a 256k $M ../promo.mp4 &
ffmpeg -hide_banner -loglevel error -y -f concat -safe 0 -r 30 -i l.txt -i ../../audio/mix.wav -vf "$VF,scale=1280:720:flags=lanczos" -c:v libx264 -preset slow -crf 24 -maxrate 6M -bufsize 9M -profile:v high -g 60 $CO -c:a aac -b:a 160k $M ../promo_light.mp4 &
wait; ls -la ../promo.mp4 ../promo_light.mp4

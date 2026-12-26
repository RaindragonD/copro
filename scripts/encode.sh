#!/usr/bin/env bash
# Cuts and encodes the web videos in videos/ from the raw recordings in raw_videos/
# (git-ignored, left untouched). Each video is written twice: <name>.av1.mp4 (AV1, small,
# for browsers that decode it) and <name>.mp4 (H.264, for the rest); AAC stereo, 30 fps.
# The recordings are HDR (HLG, BT.2020); they are shown as SDR BT.709 the way HLG is meant
# to be on an SDR screen, so their white is the page's white and their colours hold.
# Sped-up stretches keep their sound, its tempo raised at the same pitch.
# Run from the website root: scripts/encode.sh [part of an output path, e.g. highlights/]
set -euo pipefail
ONLY=${1:-}
cd "$(dirname "$0")/.."

FONT=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf
RAW=raw_videos
OUT=videos
mkdir -p $OUT/highlights $OUT/grasping

SDR="zscale=tin=bt709:pin=2020:min=2020_ncl:t=bt709:p=709:m=709:r=tv,format=yuv420p"

audio() { # the recording's stereo AAC track, as a filtergraph input label
  echo "[0:$(ffprobe -v error -select_streams a -show_entries stream=index,codec_name \
    -of csv=p=0 "$1" | grep aac | cut -d, -f1)]"
}

encode() { # input output (without extension) filtergraph (outputs [v], [a]) [input options...]
  local input=$1 output=$2 graph=$3
  shift 3
  [[ $output == *$ONLY* ]] || return 0
  local common=(-pix_fmt yuv420p -r 30 -colorspace bt709 -color_primaries bt709
    -color_trc bt709 -color_range tv -c:a aac -b:a 128k -movflags +faststart)
  ffmpeg -v error -y "$@" -i "$input" \
    -filter_complex "$graph;[v]split[v1][v2];[a]asplit[a1][a2]" \
    -map "[v1]" -map "[a1]" -c:v libx264 -preset slow -crf 21 "${common[@]}" "$output.mp4" \
    -map "[v2]" -map "[a2]" -c:v libaom-av1 -crf 30 -b:v 0 -cpu-used 6 -row-mt 1 -tiles 2x2 \
    "${common[@]}" "$output.av1.mp4"
  echo "$output $(du -h "$output.mp4" | cut -f1) h264, $(du -h "$output.av1.mp4" | cut -f1) av1"
}

# Labels: a clock of the recording's time (top left) and the playback speed (top right).
LABEL="fontfile=$FONT:fontcolor=white:fontsize=48:box=1:boxcolor=black@0.45:boxborderw=16"
clock() { echo "drawtext=$LABEL:x=32:y=32:text='%{eif\:trunc(t/60)\:d}\:%{eif\:mod(trunc(t),60)\:d\:2}'"; }
speed() { (($1 > 1)) && echo "drawtext=$LABEL:x=w-tw-32:y=32:text='$1×'" || echo null; }
unlabelled() { echo null; }

retime() { # label segment... -> a filtergraph from [vin], [ain] to [v], [a]
  # A segment is start:end:speed[:shown]: the recording from start to end (empty: its end)
  # played at speed, labelled by `label shown` (shown: the speed, unless given).
  local label=$1 i=0 graph cat="" vs="" as=""
  shift
  for ((j = 0; j < $#; j++)); do vs+="[v$j]"; as+="[a$j]"; done
  graph="[vin]split=$#$vs;[ain]asplit=$#$as"
  for segment in "$@"; do
    IFS=: read -r start end k shown <<<"$segment"
    local range="start=$start${end:+:end=$end}" tempo=anull
    for ((r = k; r > 1; r /= 2)); do tempo+=",atempo=2"; done
    graph+=";[v$i]trim=$range,setpts=(PTS-STARTPTS)/$k,fps=30,$($label "${shown:-$k}")[vs$i]"
    graph+=";[a$i]atrim=$range,asetpts=PTS-STARTPTS,$tempo[as$i]"
    cat+="[vs$i][as$i]"
    i=$((i + 1))
  done
  echo "$graph;${cat}concat=n=$#:v=1:a=1[v][a]"
}

# The marker-spinning camera is portrait; a square around the hand.
PEN_CROP="crop=1080:1080:0:780"
# 1. Highlights, at full resolution.
# Hammering: the edited recording of the trials, already sped up 8x where its corner label says
# so (HAMMER_FAST, measured from the label). Real time for 25 s, then 8x throughout: its 1x
# stretches sped up, its 8x stretches as they are. Its label is painted over with the true
# speed in its own style; the trial count turns where a hand takes the hammer away.
HAMMER=$RAW/hammer_10_trials_edited.mp4
HAMMER_FAST=(27.4 28.4 56.0 57.0 81.7 83.0 111.1 112.4 143.8 144.9 171.8 173.1 199.5 201.0)
HAMMER_TRIALS=(17 44 72 100 130 160 188)
hammer_speed() {
  echo "drawbox=x=32:y=32:w=112:h=82:color=0x5f5e5c:t=fill,drawtext=fontfile=$FONT:fontcolor=0xc2c0c1:fontsize=60:x=88-tw/2:y=73-th/2:text='$1×'"
}
segments=(0:25:1) previous=25
for ((i = 0; i < ${#HAMMER_FAST[@]}; i += 2)); do
  segments+=("$previous:${HAMMER_FAST[i]}:8" "${HAMMER_FAST[i]}:${HAMMER_FAST[i + 1]}:1:8")
  previous=${HAMMER_FAST[i + 1]}
done
segments+=("$previous::8")
trial="1$(printf '+gte(t,%s)' "${HAMMER_TRIALS[@]}")"
encode $HAMMER $OUT/highlights/hammer \
  "[0:v]$SDR,drawtext=$LABEL:x=w-tw-32:y=32:text='Trial %{eif\:$trial\:d}'[vin];
   $(audio $HAMMER)anull[ain];$(retime hammer_speed "${segments[@]}")"

PEN=$RAW/pen_closeloop_1min.MOV
encode $PEN $OUT/highlights/marker \
  "[0:v]$SDR,$PEN_CROP,$(clock)[vin];$(audio $PEN)anull[ain];
   $(retime speed 0:8:1 8:52:4 52:60:1)"

# Screwing: real time until the screwdriver is on the screw, then 16x. From when it gets there, an
# inset over the empty wall at the top left shows the 107 pixels around the screw at 4.9x; the
# same blue frames both. The camera is still, so each picture of the inset is cleaned with its
# neighbours in time before it is enlarged by a learned upscaler. The block lies askew in the
# recording: the corners given to `perspective` follow its edges, so it stands level.
# Two lines beside the screw's head show how far it goes in: "start" stays where the head's top is
# at the first turn, "now" goes down with it (tracked in the inset: a steady 41 pixels).
SCREW=$RAW/screw.MOV
SCREW_CLOSE=$RAW/screw_close.mkv
SCREW_INSET=(17.5:19:1 19::16)
SCREW_AT=9.5 # when the inset appears in the cut video
SCREW_TURNS=11.4:16.17 # the first and the last turn in the cut video
BLUE=0x69b3e7
START_Y=104
NOW_Y="$START_Y+41*clip((t-${SCREW_TURNS%:*})/(${SCREW_TURNS#*:}-${SCREW_TURNS%:*}),0,1)"
MARK="fontfile=$FONT:fontsize=34:x=505-tw"
if [[ $OUT/highlights/screw == *$ONLY* ]]; then
  ffmpeg -v error -y -i $SCREW -filter_complex \
    "[0:v]$SDR,crop=240:240:780:650,
     atadenoise=0a=0.06:0b=0.12:1a=0.06:1b=0.12:2a=0.06:2b=0.12:s=17[vin];
     $(audio $SCREW)anull[ain];$(retime unlabelled "${SCREW_INSET[@]}");[a]anullsink" \
    -map "[v]" -c:v ffv1 $RAW/screw_small.mkv
  uv run -q scripts/upscale.py $RAW/screw_small.mkv $SCREW_CLOSE
  rm $RAW/screw_small.mkv
fi
encode $SCREW $OUT/highlights/screw \
  "[0:v]$SDR[vin];$(audio $SCREW)anull[ain];
   $(retime speed "8:${SCREW_INSET[0]%%:*}:1" "${SCREW_INSET[@]}");
   [v]drawbox=x=846:y=699:w=116:h=116:color=$BLUE:t=3:enable='gte(t,$SCREW_AT)'[marked];
   movie=$SCREW_CLOSE,perspective=180:133:820:187:156:773:796:827:interpolation=cubic,
   crop=640:640:170:80,scale=520:520:flags=lanczos,setpts=PTS+$SCREW_AT/TB,
   drawbox=x=335:y=$START_Y:w=170:h=4:color=white:t=fill,
   drawtext=$MARK:fontcolor=white:y=$START_Y-10-ascent:text=start,
   drawtext=$MARK:fontcolor=$BLUE:y='$NOW_Y+12':text=now[close];
   color=$BLUE:s=170x4:r=30[line];[close][line]overlay=x=335:y='$NOW_Y':shortest=1,
   pad=530:530:5:5:$BLUE,format=yuva420p,fade=in:st=$SCREW_AT:d=0.4:alpha=1[inset];
   [marked][inset]overlay=40:40,format=yuv420p[v]"

# 2. Functional grasping: 4:3, close on the hand and the object, and level. The cameras stand still but
# look at the table askew, so each picture is turned the way the camera would have to be for the
# table's rails to run level (their vanishing point gives the turn; most of it for the scissors and
# the pan, which have no room for all). The four corners are the view's in the recording: top left,
# top right, bottom left, bottom right.
# The hand and the object are then brought out from a blurred, faded background.
grasp() { # name input corners [input options...]
  [[ $OUT/grasping/$1 == *$ONLY* ]] || return 0
  local level=$RAW/grasp/$1_level.mkv front=$RAW/grasp/$1_front.mkv
  ffmpeg -v error -y "${@:4}" -i $RAW/grasp/$2 -an -c:v ffv1 -vf \
    "$SDR,perspective=$3:interpolation=cubic,scale=960:720:flags=lanczos,setsar=1,fps=30" $level
  uv run -q scripts/highlight.py $1 $level $front
  encode $RAW/grasp/$2 $OUT/grasping/$1 "movie=$front[v];$(audio $RAW/grasp/$2)anull[a]" "${@:4}"
  rm $level $front
}
grasp bowl bowl.mov 333:189:1056:114:366:712:1095:691
grasp mug cup.MOV 655:421:1514:378:676:1037:1538:1054
grasp pan pan.mov 347:343:1132:339:337:909:1119:982
grasp plate plate.MOV 570:259:1484:221:568:911:1482:967
grasp marker marker.MOV 720:167:1717:181:672:851:1656:978
grasp scissors scissors.MOV 682:191:1724:221:623:901:1646:1068 -t 10

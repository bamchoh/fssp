#!/bin/sh
# 節目（段階の完了、★の発見、germ 6/9/8 の決着）が起きるか、上限時間が来たら終了する。
# 使い方: sh watch_milestones.sh [秒数（既定 7200）]
cd "$(dirname "$0")/logs"
limit=${1:-7200}
snap() {
  grep -hE '^\[|★|Traceback|Error' pipeline_c16.log pipeline_b0.log 2>/dev/null
  grep -hE 'germ [0-9]+:|Traceback|Error' new_g69_L15.log new_g8_L17.log 2>/dev/null
}
before=$(snap)
start=$(date +%s)
while :; do
  sleep 60
  now=$(snap)
  if [ "$now" != "$before" ]; then
    echo "節目:"
    diff <(echo "$before") <(echo "$now") | grep '^>' | sed 's/^> //'
    exit 0
  fi
  if [ $(( $(date +%s) - start )) -ge "$limit" ]; then
    echo "定期報告の時刻"
    exit 0
  fi
done

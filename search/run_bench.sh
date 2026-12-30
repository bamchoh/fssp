#!/bin/sh
# 5状態で制約の組み合わせを並列比較する
cd "$(dirname "$0")"
run() { tag=$1; shift; timeout 2700 python sat_search.py --to 18 --out "logs/$tag.json" "$@" > "logs/$tag.log" 2>&1; }
run base &
run sym --symbreak &
run chain --chain &
run extra6 --extra 6 &
run all6 --symbreak --chain --extra 6 &
run all12 --symbreak --chain --extra 12 &
wait

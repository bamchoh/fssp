#!/bin/sh
cd "$(dirname "$0")"
run() { tag=$1; shift; timeout 2700 python sat_search.py --to 18 --out "logs/$tag.json" "$@" > "logs/$tag.log" 2>&1; }
run sym --symbreak &
run all6 --symbreak --chain --extra 6 &
run all12 --symbreak --chain --extra 12 &
run ahead4 --symbreak --chain --extra 6 --ahead 4 --rows 4 &
run ahead8 --symbreak --chain --extra 6 --ahead 8 --rows 8 &
wait

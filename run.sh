#!/bin/sh
# 複雑度15までの除外を最初から再現する (要: g++, python3, python-sat)
set -e
for f in germ lemma lemma2 pump2; do g++ -O3 -march=native -pthread $f.cpp -o $f; done
echo "== 1. 列挙"; ./germ 14; ./germ 15
DUMP=1 ./germ 15 | grep -E '^[0-3]+$' | sort > data/g15.txt
echo "== 2. SAT (長さ2..10)"; python3 satgerm.py x 10
echo "== 3. 補題 s=1 + PUMP"; ./lemma 3300 < data/sur10.txt 2> data/open_s1.txt
echo "== 4. 補題 s=1..3"; ./lemma2 12000 < data/open_s1.txt | tee data/lemma2.txt
grep ' open ' data/lemma2.txt | cut -d' ' -f1 > data/r2.txt
echo "== 5. 残り2個"; ./pump2 6000 < data/r2.txt

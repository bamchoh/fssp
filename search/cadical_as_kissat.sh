#!/bin/bash
# Kissat と同じ引数（-q --time=秒 ファイル）で CaDiCaL を呼ぶ。実行ファイルは環境変数 CADICAL で指定する
exec "${CADICAL:-cadical}" -q -t "${2#--time=}" "$3"

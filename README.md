# fssp

FSSP is as known as Firing Squad Synchronization Problem. This repository is a Rust implementation (including the fault-tolerant FSSP of Umeo 2004).

一斉射撃問題(FSSP)の rust 実装です。故障セルを含む配列の同期(Umeo 2004 の A3)は、
素の FSSP 規則表の上に「層」として故障用の信号を重ねる方式(`--layer`)で実装しています。
設計は `LAYER-DESIGN.md`、論文との対応と設計の経緯は `Fault-Tolerant FSSP SPEC.md`、
作業記録は `MEMO.md` を参照してください。

## 必要なもの

- Rust(cargo)

## ビルド

```
cd rust
cargo build --release
```

実行ファイルは `rust\target\release\fssp.exe` です。以下のコマンドは `rust` ディレクトリで実行します。

## ファイル

| ファイル | 中身 |
|---|---|
| `balzer.rul.txt` `mazoyer.rul.txt` `waksman-slim.rul.txt` | 素の FSSP 規則表(故障を知らない) |
| `layer-a3.lay.txt` | 耐故障の層の規則(A3、24 規則)。基底の状態を見ないので、上のどの規則表とも組み合わせられる |
| `LAYER-DESIGN.md` | 層方式の設計(レーン、規則の書式、A3 の機構、セル機能の決まり) |
| `LAYER-PROOF.md` | 条件を満たす全ての配置で 2n−2+p に同期することの証明(仮定と範囲を含む) |

## 実行例

故障なし(通常の FSSP、並列実行):

```
.\target\release\fssp.exe -r ..\waksman-slim.rul.txt -s 100000
```

1 ステップごとの途中経過を端末に出す(`-c` は ANSI 色付き):

```
.\target\release\fssp.exe -r ..\balzer.rul.txt -s 20 -d
```

故障あり。`-f` に故障セル(1 始まり、`a-b` と `,` 区切り)を与えます。条件は
各正常区間の長さが右隣の故障区間より長いこと(n_i > m_i)と n_i + m_i ≥ p − i で、
同期時刻は 2n−2+p(p は故障区間の数)です。注入は使いません。

```
.\target\release\fssp.exe -r ..\balzer.rul.txt -s 35 -f 14-15,24 --layer --lrule ..\layer-a3.lay.txt
.\target\release\fssp.exe -r ..\waksman-slim.rul.txt -s 1000 -f 201-260,451-470,701-705,901 --layer --lrule ..\layer-a3.lay.txt
```

`-d` を付けると、各時刻に 2 行出ます。1 行目は基底の状態(凍結しているセルに `*`)、
2 行目は層の信号(`S>` は右行き、`<R2` は左行き、`~1` は 1/3 信号の位相、`!w` は印)。
環境変数 `FSSP_LAYER_TRACE=1` を付けると、適用した層の規則も出ます。

## ブラウザで見る(時空図ビューア)

`--html` で時空図を自己完結の HTML に書き出します(`--json` で JSON も出せます)。
`--layer` では、層の信号を各時刻の注記に出します。

```
.\target\release\fssp.exe -r ..\balzer.rul.txt -s 35 -f 14-15,24 --layer --lrule ..\layer-a3.lay.txt --html out.html
start out.html
```

## 検証

```
# A3 の条件を満たす全配置(p 個の故障区間、全長 n <= nmax)を並列に調べる
.\target\release\fssp.exe -r ..\balzer.rul.txt --layer --lrule ..\layer-a3.lay.txt --layer-sweep 3,30
# 高い p のランダム配置(pmin,pmax,個数,nmax,seed)
.\target\release\fssp.exe -r ..\balzer.rul.txt --layer --lrule ..\layer-a3.lay.txt --layer-random 5,20,3000,200,1
# Lemma 1(凍結・解凍で全体が Δt 遅れるだけになること)を全行照合する
.\target\release\fssp.exe -r ..\balzer.rul.txt -s 37 --lemma1
cargo test --release
```

## その他のオプション

```
.\target\release\fssp.exe -h
```

`--inject freeze|thaw@セル@時刻`(`--layer` で凍結/解凍の制御信号を与える、検証用)、
`-t`(`--layer` のステップ上限)があります。

## 以前の実装

2026-12-19 までは、凍結と信号の重なりを全て状態遷移規則に展開した実装(A1/A2/A3 の
従来モードと `--pure`、規則表 725 万〜1355 万規則)でした。層方式への移行で削除しました。
git の履歴(コミット 47ed734 以前)と `MEMO.md` に残っています。

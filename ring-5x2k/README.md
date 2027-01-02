# 長さ 5×2^k の輪を同期する4状態の規則

左右対称な4状態の規則のうち、長さ 5, 10, 20, 40, …（5×2^k）の輪を発火時刻 4n+8 以内に同期するものは、ちょうど2個。全ての k で動くことの証明は、Zenn 記事の下書き [articles/fssp-ring-5x2k.md](../articles/fssp-ring-5x2k.md) にある。

| ファイル | 内容 |
|---|---|
| `rules.txt` | 見つかった2個の規則 |
| `rules-2k-17.txt` | 2^k の輪を同期する17個の規則（Umeo・Kamikawa・Yunès 2009 の再現）。sync は「長さ:発火時刻」 |
| `proof_check.py` | 証明に使う有限個の確認（標準の Python だけ） |
| `search.cpp` | 全数検査 |

```bash
python3 proof_check.py
g++ -O3 -o search search.cpp
./search ring 1 3 4 8 0 170 5 10 20 40 80 160      # 5×2^k：2個
./search ring 1 3 4 8 0 140 2 4 8 16 32 64 128     # 2^k：17個
```

`search` の引数は順に、形（ring / line）、左右対称に限るか（1 / 0）、発火以外の状態数、発火時刻の上限 a×n+b の a と b、ちょうどその時刻に限るか（1 / 0）、確認する最大の長さ、同期させる長さ。

記事に載せた文献のうち、2025年のサーベイと Ng の博士論文（2011年）の本文は未確認。

探索、証明、図、文書の作成には AI（Claude）を使った。

# 5状態 最小時間 FSSP の探索

長さ n ≥ 2 のすべてのラインを時刻 2n−2 で同時に発火させるセルオートマトンが、5状態で作れるかを調べた記録とコード。**解の有無は未解決。**

`main` とは履歴を共有しない独立ブランチ。複雑度15の別実装による再現は `five-state-complexity-15` ブランチにある。

## 読む順番

| ファイル | 内容 |
|---|---|
| [docs/summary.md](docs/summary.md) | 結果の要約 |
| [docs/report.md](docs/report.md) | まとまった報告 |
| [docs/theory.md](docs/theory.md) | 理論メモ(左端の補題の証明を含む) |
| [docs/pruning.md](docs/pruning.md) | 詳しい研究ノート |
| [docs/literature.md](docs/literature.md) | 文献 |

## 構成

- `rule*.txt`, `rule*.json`: 5状態の部分ルール
- `simulator.html`: ブラウザで動くシミュレーター
- `search/`: 探索プログラム (Python, Go, Rust、`rs-gpu` は CUDA)
- `search/logs/`: 実行ログと、見つかったルール

## このブランチに含めていないもの

第三者の著作物と、作り直せる大きなファイルは除いた。文書やスクリプトがこれらのパスを参照している箇所は、手元に置かないと動かない。

| パス | 内容 | 入手方法 |
|---|---|---|
| `docs/paper/` | 論文とスライド | `docs/literature.md` の書誌を参照 |
| `docs/ccvf/` の `solutions_CVF*`, `json/`, `cvf_all.json` | Clergue・Verel・Formenti の718個の6状態解 | 原著者の配布物。`load_cvf.py` で変換 |
| `docs/mazoyer_coq/autom.v` | Duprat の Coq 形式化 (LGPL) | https://github.com/coq-contribs/firing-squad |
| `docs/gerken/fig6_*.png` | 論文の図の画像 | Umeo ら (2002) |
| `search/cnf/`, 複雑度17・18の germ 一覧 | 生成物 | `search/` のプログラムで再生成 |

ログ中の個人のフォルダー名は `<user>` に置き換えた。

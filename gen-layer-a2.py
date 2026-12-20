#!/usr/bin/env python3
"""卒論の A_2(一般の p)の層の規則を作る。

  python gen-layer-a2.py            -> layer-a2.lay.txt     (区間の識別なし = 卒論の記述どおり)
  python gen-layer-a2.py --id K     -> layer-a2-id.lay.txt  (区間 1..K の識別子つき = Umeo A2 の p 依存の識別コード)

2 つは同じ雛形から作る。違いは、区間をまたぐ信号(凍結の起点、解凍信号など)に区間の番号を
付けるかどうかだけ。識別なしでは添字がすべて空になり、どの区間の解凍信号でも凍結を解く。

時刻の仕組み(識別の有無によらず同じ):
  x_k = I_k の左端までの長さ、R_k = I_k の右端から配列の右端までの長さ。
  I_k の将軍は 2x_k − D_k に生まれる(D_1 = 0)。
  D_k > 0 の区間(E で生まれた区間、1/1 信号 Sx)には、2x_k + D_k に左端を通る 1/1 信号 U が来る。
  将軍と U は 2x_k(Umeo の時刻)をはさんで対称なので、次の区間の起動には U の反射 R2 と
  早い 1/3 信号を使う。R2 と 1/3 信号が I_k の中で会えば次の将軍はちょうど 2x_{k+1}(NG)、
  会わなければ 1/3 信号が右端から E を出して D_{k+1} = D_k + m_k − n_k だけ早く生まれる。
  I_k の凍結時間は 2R_k + D_k: D_k = 0 なら自分の 1/1 信号が配列の右端で反射した PR、
  D_k > 0 なら「2x_k に左端を出て配列の右端で反射する仮想の 1/1 信号」を U と、
  配列の右端から出る左行き 1/3 信号 V の会合 W で作る(p=1 の卒論 6.1 と同じ仕組み)。
"""
import sys

HEADER = """\
# 層の規則(卒論の A_2、一般の p)。gen-layer-a2.py が作る。手で直さないこと。
# {mode}
# 書式は rust/src/layer.rs の先頭のコメント。仕組みは gen-layer-a2.py の先頭のコメント。
"""


def gen(ks):
    """ks: 区間の添字の並び。識別なしなら [""]、識別ありなら ["1", ..., "K"]。"""
    nxt = {k: (ks[i + 1] if i + 1 < len(ks) else None) for i, k in enumerate(ks)} if ks != [""] else {"": ""}
    sig = []
    rules = []
    for k in ks:
        for name in ["S", "Sx", "NG", "E", "P", "Px", "U", "Ua", "Ub"]:
            sig.append(f"signal R {name}{k}")
        for name in ["R2", "Q", "Qx", "PR", "W"]:
            sig.append(f"signal L {name}{k}")
        for name in ["id", "st", "st2", "v0", "v1", "v2"]:
            sig.append(f"signal M {name}{k}")
    for name in ["g", "se", "fzl", "fzr", "twl", "twr"]:
        sig.append(f"signal M {name}")

    R = rules.append
    R("# 凍結波と解凍波(故障セルで止まる)")
    R("rule r.M:fzl -> freeze M+fzl")
    R("rule l.M:fzr -> freeze M+fzr")
    R("rule c.M:fzl -> M-fzl")
    R("rule c.M:fzr -> M-fzr")
    R("rule r.M:twl -> thaw M+twl")
    R("rule l.M:twr -> thaw M+twr")
    R("rule c.M:twl -> M-twl")
    R("rule c.M:twr -> M-twr")
    R("rule c.M:g -> M-g")
    for k in ks:
        k1 = nxt[k]
        R("")
        R(f"# ════ 区間 {k or '(識別なし)'} ════")
        R("# 1/1 信号が自区間の右端で反射(中点を求める Q/Qx)、右端に印 id")
        R(f"rule c.R:S{k}, rf -> L+Q{k} M+id{k}")
        R(f"rule c.R:Sx{k}, rf -> L+Qx{k} M+id{k}")
        R(f"rule c.R:Sx{k}, rw -> L+Qx{k}")
        R(f"rule c.L:Q{k}, lb -> L-Q{k}")
        R(f"rule c.L:Qx{k}, lb -> L-Qx{k}")
        R("# 中点からの凍結(偶奇で規則を分ける)。D=0 の区間は st、D>0 の区間は st2")
        for x, rb, mark in [("S", ["rf"], "st"), ("Sx", ["rf", "rw"], "st2")]:
            q = "Q" if x == "S" else "Qx"
            act = f"freeze M+fzl M+fzr M+{mark}{k}"
            R(f"rule l.T:2, r.L:{q}{k} -> {act}")
            R(f"rule l.T:0, r.L:{q}{k} -> {act}")
            for b in rb:
                R(f"rule l.T:2, r.R:{x}{k}, r.{b} -> {act}")
                R(f"rule l.T:0, r.R:{x}{k}, r.{b} -> {act}")
                R(f"rule l.T:0, l.R:{x}{k}, {b} -> {act}")
        R("# D=0 の区間の解凍: 自分の 1/1 信号が配列の右端で反射した PR")
        R(f"rule c.M:st{k}, r.L:PR{k} -> thaw M+twl M+twr M-st{k}")
        R("# 1/1 信号が次の区間の左端に着いたら: S は左へ R2、右へ P。Sx は右へ Px だけ")
        R(f"rule c.R:S{k}, lf, !c.M:g, !rw -> R-S{k} L+R2{k} R+P{k}")
        R(f"rule c.R:S{k}, lf, !c.M:g, rw -> R-S{k} L+R2{k} L+PR{k}")
        R(f"rule c.R:Sx{k}, lf, !c.M:g, !rw -> R-Sx{k} R+Px{k}")
        R(f"rule c.R:Sx{k}, lf, !c.M:g, rw -> R-Sx{k}")
        R(f"rule c.R:P{k}, rw -> R-P{k} L+PR{k}")
        R(f"rule c.R:Px{k}, rw -> R-Px{k}")
        R("# U は自区間の左端で Ua、次の区間の左端で Ub になり、そこで左へ R2 を出す")
        R(f"rule c.R:U{k}, lf -> R-U{k} R+Ua{k}")
        R("#   U は将軍より 1 歩遅い(2x_k + D_k + 1)ので、R2 は Ua が左隣(故障セル)にいるステップに出す")
        R(f"rule c.R:Ua{k}, lf, !rw -> R-Ua{k} R+Ub{k}")
        R(f"rule c.R:Ua{k}, lf, rw -> R-Ua{k}")
        R(f"rule l.R:Ua{k}, lf -> L+R2{k}")
        R(f"rule c.L:R2{k}, lb -> L-R2{k}")
        if k1 is not None:
            R("# R2 と 1/3 信号の会合: 次の区間の将軍を 2x_{k+1} に起こす NG")
            R(f"rule l.T:2, r.L:R2{k} -> R+NG{k1} R=NG{k1}")
            R(f"rule c.T:0, c.L:R2{k} -> L-R2{k} T-")
            R(f"rule l.T:1, c.L:R2{k} -> R+NG{k1} R=NG{k1} L-R2{k}")
            R(f"rule c.T:1, r.L:R2{k} -> T-")
            R(f"rule c.T:1, r.L:R2{k}, rf -> R+NG{k1}")
            R("#   D > 0 では 1/3 信号と R2 の時刻がずれ、位相 2 の 1/3 信号と R2 が隣り合ってすれ違う形も起こる")
            R(f"rule c.T:2, r.L:R2{k}, !rf -> T- R+NG{k1}")
            R(f"rule l.T:2, c.L:R2{k} -> L-R2{k}")
            R(f"rule l.R:NG{k1}, lf -> general R+S{k1} R=S{k1} T+ M+g")
            R(f"rule c.R:NG{k1}, lf -> R-NG{k1}")
            R("# 1/3 信号が右端に着いたら E(次の区間の将軍を早く起こす)と静止信号 se")
            R(f"rule c.T:2, rf, c.M:id{k} -> R+E{k1} M+se")
            R(f"rule l.R:E{k1}, lf -> general R+Sx{k1} R=Sx{k1} T+ M+g")
            R(f"rule c.R:E{k1}, lf -> R-E{k1}")
            R("# R2 が静止信号で右へ反射して U(次の区間の解凍と、その次の起動に使う)")
            R(f"rule c.M:se, r.L:R2{k} -> R+U{k1}")
            R(f"rule c.M:se, c.L:R2{k} -> L-R2{k} M-se")
        R("# 左行き 1/3 信号 V: Sx か Px が配列の右端の 1 つ手前に来たとき、その位置に位相 0")
        R(f"rule c.R:Sx{k}, r.rw -> M+v0{k}")
        R(f"rule c.R:Px{k}, r.rw -> M+v0{k}")
        R(f"rule c.M:v0{k} -> M-v0{k} M+v1{k}")
        R(f"rule c.M:v1{k} -> M-v1{k} M+v2{k}")
        R(f"rule c.M:v2{k} -> M-v2{k}")
        R(f"rule r.M:v2{k} -> M+v0{k}")
        R("# U(Ua か Ub)と V の会合から W、W が起点 st2 に着いたら解凍")
        for u in ["Ua", "Ub"]:
            R(f"rule c.R:{u}{k}, c.M:v0{k} -> L+W{k}")
            R(f"rule c.R:{u}{k}, r.M:v1{k} -> L+W{k} L=W{k}")
        R(f"rule c.M:st2{k}, c.L:W{k} -> thaw M+twl M+twr M-st2{k} L-W{k}")
        R(f"rule c.M:st2{k}, c.R:Ua{k}, c.M:v0{k} -> thaw M+twl M+twr M-st2{k}")
        R("# 凍結時間 0(最後の区間で D=0 のとき): 凍結と同じステップに解凍、印も取り消す")
        origins = [f"l.T:2, r.L:Qx{k}", f"l.T:0, r.L:Qx{k}", f"l.T:2, r.R:Sx{k}, r.rw",
                   f"l.T:0, r.R:Sx{k}, r.rw", f"l.T:0, l.R:Sx{k}, rw"]
        for o in origins:
            R(f"rule {o}, c.L:W{k} -> thaw M-fzl M-fzr M-st2{k}")
            R(f"rule {o}, c.R:Ua{k}, c.M:v0{k} -> thaw M-fzl M-fzr M-st2{k}")
    return sig, rules


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "--id":
        K = int(sys.argv[2])
        ks = [str(i) for i in range(1, K + 1)]
        out = "layer-a2-id.lay.txt"
        mode = f"区間の識別子つき(区間 1..{K}、p <= {K - 1})。Umeo A2 と同じく状態数が p に依存する。"
    else:
        ks = [""]
        out = "layer-a2.lay.txt"
        mode = "区間の識別なし(卒論の記述どおり、状態数は p によらない)。"
    sig, rules = gen(ks)
    first = ks[0]
    text = HEADER.format(mode=mode) + "\n" + "\n".join(sig) + f"\n\ninit R+S{first} T+\n\n" + "\n".join(rules) + "\n"
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{out}: {len(sig)} signals, {sum(1 for r in rules if r.startswith('rule'))} rules")


if __name__ == "__main__":
    main()

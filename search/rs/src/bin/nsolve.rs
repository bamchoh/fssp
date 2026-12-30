//! germ を固定した問題（長さ 2..L を時刻 2n-2 で同期できるか）のノード単位 CDCL ソルバー。
//!
//! 反射後の三角形のセルを、前の3つが同じなら共有するノードにまとめる（hash-consing）。
//! 変数: germ にない遷移（値 Q,G,A,B,F）と、ノード（値 Q,G,A,B）。
//! 制約: ノードの値 = 遷移表[前の3つの値]（発火前なので F は不可、return chain なら半直線の値も不可）
//!       発火行のセル: 遷移表[前の3つの値] = F
//! 伝播（この問題専用）:
//!   - 前の3つが決まり、遷移も決まっていれば、ノードの値を表引きで決める
//!   - 前の3つが決まり、遷移が未定なら、遷移の値の候補を絞る（F 不可、ノードで禁止された値も不可）
//!   - 発火行のセルは、前の3つが決まった時点で遷移を F に決める
//!   - 学習した nogood（同時に成り立たない値の組）を2か所見張りで伝播
//! 矛盾したら 1-UIP で nogood を学習して戻る。リスタート（Luby）、前回の値の優先、重み付き選択。
//!
//! 使い方: nsolve --germs ../logs/germs_c15.txt --L 10 [--select 0,4] [--threads 4] [--tlimit 30] [--out ../logs/ns]
use std::collections::HashMap;
use std::io::Write;
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const F: u8 = 4;
const BD: u8 = 4; // 近傍キーでの境界
const NAMES: [char; 5] = ['Q', 'G', 'A', 'B', 'F'];
const NONE: u32 = u32::MAX;

#[inline]
fn key(l: u8, c: u8, r: u8) -> usize {
    ((l as usize) * 4 + c as usize) * 5 + r as usize
}

fn idx(ch: char) -> u8 {
    match ch {
        'Q' => 0,
        'G' => 1,
        'A' => 2,
        'B' => 3,
        'F' | '#' => 4,
        _ => panic!("bad {ch}"),
    }
}

// ---------------------------------------------------------------- グラフ
// 値の表現: 0..3 = 状態の定数、4 = 境界の定数、5 以上 = ノード（変数）
const NODE0: u32 = 5;

struct Graph {
    preds: Vec<[u32; 3]>,  // ノード j（id = NODE0 + j）の前の3つ
    forbid: Vec<u8>,       // ノード j で静的に禁止する値（ビット）
    finals: Vec<[u32; 3]>, // 発火行のセル（前の3つ）
    unsat: bool,
}

fn build(germ: &[i8; 100], l: usize, chain: bool) -> Option<Graph> {
    // 半直線（反斜線 2L まで）
    let smax = 2 * l;
    let hw = smax + 3;
    let mut half = vec![Q; (smax + 2) * hw];
    half[1] = G;
    let hget = |h: &Vec<u8>, t: usize, i: usize| -> u8 {
        if i == 0 {
            BD
        } else if t + 1 < i {
            Q
        } else {
            h[t * hw + i]
        }
    };
    for s in 2..=smax {
        for t in 1..s {
            let i = s - t;
            if t + 1 < i {
                continue;
            }
            let kk = key(hget(&half, t - 1, i - 1), hget(&half, t - 1, i), hget(&half, t - 1, i + 1));
            if germ[kk] < 0 {
                return None;
            }
            half[t * hw + i] = germ[kk] as u8;
        }
    }
    let mut g = Graph { preds: vec![], forbid: vec![], finals: vec![], unsat: false };
    let mut cons: HashMap<[u32; 3], u32> = HashMap::new();
    let mut memo: HashMap<(usize, usize, usize), u32> = HashMap::new();
    let mut finals_seen: HashMap<[u32; 3], ()> = HashMap::new();

    fn cell(
        g: &mut Graph, cons: &mut HashMap<[u32; 3], u32>, memo: &mut HashMap<(usize, usize, usize), u32>,
        germ: &[i8; 100], half: &Vec<u8>, hw: usize, n: usize, t: usize, i: usize,
    ) -> u32 {
        if i == 0 || i == n + 1 {
            return BD as u32;
        }
        if t + i <= 2 * n - 2 {
            return if t + 1 < i { Q as u32 } else { half[t * hw + i] as u32 };
        }
        if let Some(&v) = memo.get(&(n, t, i)) {
            return v;
        }
        let a = cell(g, cons, memo, germ, half, hw, n, t - 1, i - 1);
        let b = cell(g, cons, memo, germ, half, hw, n, t - 1, i);
        let c = cell(g, cons, memo, germ, half, hw, n, t - 1, i + 1);
        let p = [a, b, c];
        let res = if a < NODE0 && b < NODE0 && c < NODE0 && germ[key(a as u8, b as u8, c as u8)] >= 0 {
            let v = germ[key(a as u8, b as u8, c as u8)] as u8;
            if v == F {
                g.unsat = true; // 発火前に F
            }
            v as u32
        } else if let Some(&id) = cons.get(&p) {
            id
        } else {
            let id = NODE0 + g.preds.len() as u32;
            g.preds.push(p);
            g.forbid.push(0);
            cons.insert(p, id);
            id
        };
        memo.insert((n, t, i), res);
        res
    }

    for n in 2..=l {
        let tend = 2 * n - 2;
        for i in 1..=n {
            let a = cell(&mut g, &mut cons, &mut memo, germ, &half, hw, n, tend - 1, i - 1);
            let b = cell(&mut g, &mut cons, &mut memo, germ, &half, hw, n, tend - 1, i);
            let c = cell(&mut g, &mut cons, &mut memo, germ, &half, hw, n, tend - 1, i + 1);
            if a < NODE0 && b < NODE0 && c < NODE0 && germ[key(a as u8, b as u8, c as u8)] >= 0 {
                if germ[key(a as u8, b as u8, c as u8)] as u8 != F {
                    g.unsat = true;
                }
                continue;
            }
            let p = [a, b, c];
            if finals_seen.insert(p, ()).is_none() {
                g.finals.push(p);
            }
        }
        if chain && n < l {
            for i in 1..=n {
                let t = 2 * n - 1 - i;
                if t >= tend {
                    continue;
                }
                let h = hget(&half, t, i);
                let x = cell(&mut g, &mut cons, &mut memo, germ, &half, hw, n, t, i);
                if x < NODE0 {
                    if x as u8 == h {
                        g.unsat = true;
                    }
                } else {
                    g.forbid[(x - NODE0) as usize] |= 1 << h;
                }
            }
        }
    }
    Some(g)
}

// ---------------------------------------------------------------- ソルバー
// 変数: 0..99 = 遷移、100 + j = ノード j。リテラル = 変数*8 + 値（「変数 = 値」）。
#[inline]
fn lit(v: u32, a: u8) -> u32 {
    v * 8 + a as u32
}
#[inline]
fn lvar(l: u32) -> u32 {
    l >> 3
}
#[inline]
fn lval(l: u32) -> u8 {
    (l & 7) as u8
}

#[derive(Clone, Copy)]
enum Ev {
    Assign(u32),
    Remove(u32, u8),
    Ready(u32), // consumer（ノード id or 発火 0x8000_0000|idx）
    Pending(u32),
    BackWatch(u32), // 遷移 k の後ろ向き伝播の登録
}

const FIN: u32 = 0x8000_0000;

struct Solver {
    g: Graph,
    fixed: [i8; 100],
    nv: usize,
    val: Vec<i8>,
    dom: Vec<u8>,
    level: Vec<u32>,
    reason: Vec<u32>,     // 割り当ての理由（reasons の番号、NONE = 決定）
    rem_reason: Vec<u32>, // (変数,値) の除外の理由
    reasons: Vec<Vec<u32>>,
    tpos: Vec<u32>, // trail 上の位置（割り当て）
    trail: Vec<Ev>,
    trail_lim: Vec<usize>,
    reasons_lim: Vec<usize>,
    succ: Vec<Vec<u32>>,     // ノード -> 消費者（ノード id or FIN|発火）
    pending: Vec<u8>,        // 消費者の未決定の前の数（ノード j: [j]、発火 f: [nn + f]）
    ready: Vec<Vec<u32>>,    // 遷移 k -> 準備ができて遷移の値を待つ消費者
    back_watch: Vec<Vec<u32>>, // 遷移 k -> 後ろ向き伝播で k の決定を待つ消費者
    bwd: bool,
    bwd_removed: u64,
    node_dec: bool,
    is_ready: Vec<bool>,
    // nogood
    ng: Vec<Vec<u32>>,
    ng_lbd: Vec<u32>,
    minimize: bool,
    min_removed: u64,
    next_reduce: u64,
    reduce_inc: u64,
    watches: Vec<Vec<u32>>,
    qhead: usize,
    // 選択
    act: Vec<f64>,
    act_inc: f64,
    phase: Vec<i8>,
    // 統計
    conflicts: u64,
    decisions: u64,
    props: u64,
    seen: Vec<bool>,
}

impl Solver {
    fn new(g: Graph, germ: &[i8; 100]) -> Self {
        let nn = g.preds.len();
        let nv = 100 + nn;
        let mut s = Solver {
            fixed: *germ,
            nv,
            val: vec![-1; nv],
            dom: vec![0; nv],
            level: vec![0; nv],
            reason: vec![NONE; nv],
            rem_reason: vec![NONE; nv * 8],
            reasons: vec![vec![]], // 0 番 = 空の理由
            tpos: vec![0; nv],
            trail: vec![],
            trail_lim: vec![],
            reasons_lim: vec![],
            succ: vec![vec![]; nn],
            pending: vec![0; nn + g.finals.len()],
            ready: vec![vec![]; 100],
            back_watch: vec![vec![]; 100],
            bwd: true,
            bwd_removed: 0,
            node_dec: false,
            is_ready: vec![false; nn + g.finals.len()],
            ng: vec![],
            ng_lbd: vec![],
            minimize: true,
            min_removed: 0,
            next_reduce: 2000,
            reduce_inc: 300,
            watches: vec![vec![]; nv * 8],
            qhead: 0,
            act: vec![0.0; nv],
            act_inc: 1.0,
            phase: vec![-1; nv],
            conflicts: 0,
            decisions: 0,
            props: 0,
            seen: vec![false; nv],
            g,
        };
        for k in 0..100 {
            if germ[k] >= 0 {
                s.val[k] = germ[k];
                s.dom[k] = 1 << germ[k];
            } else {
                s.dom[k] = 0x1F;
            }
        }
        for j in 0..nn {
            s.dom[100 + j] = 0x0F & !s.g.forbid[j];
        }
        for j in 0..nn {
            let p = s.g.preds[j];
            for &x in &p {
                if x >= NODE0 {
                    s.succ[(x - NODE0) as usize].push(NODE0 + j as u32);
                    s.pending[j] += 1;
                }
            }
        }
        for f in 0..s.g.finals.len() {
            let p = s.g.finals[f];
            for &x in &p {
                if x >= NODE0 {
                    s.succ[(x - NODE0) as usize].push(FIN | f as u32);
                    s.pending[nn + f] += 1;
                }
            }
        }
        s
    }

    #[inline]
    fn cur_level(&self) -> u32 {
        self.trail_lim.len() as u32
    }

    fn new_reason(&mut self, r: Vec<u32>) -> u32 {
        if r.is_empty() {
            return 0;
        }
        self.reasons.push(r);
        (self.reasons.len() - 1) as u32
    }

    /// 消費者の前の3つの値（ノードはリテラル）。値と、ノードのリテラルの一覧を返す
    fn pred_vals(&self, p: &[u32; 3]) -> ([u8; 3], Vec<u32>) {
        let mut v = [0u8; 3];
        let mut ls = vec![];
        for q in 0..3 {
            let x = p[q];
            if x < NODE0 {
                v[q] = x as u8;
            } else {
                let var = 100 + x - NODE0;
                v[q] = self.val[var as usize] as u8;
                ls.push(lit(var, v[q]));
            }
        }
        (v, ls)
    }

    fn consumer_preds(&self, c: u32) -> [u32; 3] {
        if c & FIN != 0 {
            self.g.finals[(c & !FIN) as usize]
        } else {
            self.g.preds[(c - NODE0) as usize]
        }
    }

    /// 変数 var を値 a に割り当てる。矛盾ならその要素（真のリテラルの集合）を返す
    fn assign(&mut self, var: u32, a: u8, reason: u32) -> Result<(), Vec<u32>> {
        let v = var as usize;
        if self.val[v] >= 0 {
            if self.val[v] as u8 == a {
                return Ok(());
            }
            let mut c = self.reasons[reason as usize].clone();
            c.push(lit(var, self.val[v] as u8));
            return Err(c);
        }
        if self.dom[v] >> a & 1 == 0 {
            let mut c = self.reasons[reason as usize].clone();
            let rr = self.rem_reason[v * 8 + a as usize];
            if rr != NONE {
                c.extend_from_slice(&self.reasons[rr as usize].clone());
            }
            return Err(c);
        }
        self.val[v] = a as i8;
        self.level[v] = self.cur_level();
        self.reason[v] = reason;
        self.tpos[v] = self.trail.len() as u32;
        self.trail.push(Ev::Assign(var));
        self.props += 1;
        Ok(())
    }

    /// 変数 var から値 a を除く（理由 reason）。矛盾なら要素を返す
    fn remove(&mut self, var: u32, a: u8, reason: u32) -> Result<(), Vec<u32>> {
        let v = var as usize;
        if self.dom[v] >> a & 1 == 0 {
            return Ok(());
        }
        if self.val[v] >= 0 {
            if self.val[v] as u8 == a {
                let mut c = self.reasons[reason as usize].clone();
                c.push(lit(var, a));
                return Err(c);
            }
            // 既に別の値: 領域だけ更新
        }
        self.dom[v] &= !(1 << a);
        self.rem_reason[v * 8 + a as usize] = reason;
        self.trail.push(Ev::Remove(var, a));
        if self.val[v] >= 0 {
            return Ok(());
        }
        let d = self.dom[v];
        if d == 0 {
            let mut c = vec![];
            let maxv = if v < 100 { 5 } else { 4 };
            for b in 0..maxv {
                let rr = self.rem_reason[v * 8 + b];
                if rr != NONE {
                    c.extend_from_slice(&self.reasons[rr as usize].clone());
                }
            }
            return Err(c);
        }
        if d.count_ones() == 1 {
            let b = d.trailing_zeros() as u8;
            let maxv = if v < 100 { 5 } else { 4 };
            let mut r = vec![];
            for b2 in 0..maxv as u8 {
                if b2 != b {
                    let rr = self.rem_reason[v * 8 + b2 as usize];
                    if rr != NONE {
                        r.extend_from_slice(&self.reasons[rr as usize].clone());
                    }
                }
            }
            let rid = self.new_reason(r);
            self.assign(var, b, rid)?;
        } else if v >= 100 {
            // ノードの候補が減った: 準備済みで遷移が未定なら、その遷移からも除く
            let j = v - 100;
            if self.is_ready[j] {
                let p = self.g.preds[j];
                let (pv, mut ls) = self.pred_vals(&p);
                let k = key(pv[0], pv[1], pv[2]);
                if self.val[k] < 0 {
                    ls.extend_from_slice(&self.reasons[reason as usize].clone());
                    let rid = self.new_reason(ls);
                    self.remove(k as u32, a, rid)?;
                }
            }
        }
        Ok(())
    }

    #[inline]
    fn ci_of(&self, c: u32) -> usize {
        if c & FIN != 0 { self.g.preds.len() + (c & !FIN) as usize } else { (c - NODE0) as usize }
    }

    /// 後ろ向き伝播: 消費者 c の前の3つのうち2つが決まっているとき、残り1つの候補を絞る
    fn backward(&mut self, c: u32) -> Result<(), Vec<u32>> {
        if !self.bwd || self.pending[self.ci_of(c)] != 1 {
            return Ok(());
        }
        let p = self.consumer_preds(c);
        let mut q = 3;
        let mut known = [0u8; 3];
        let mut ls: Vec<u32> = vec![];
        for i in 0..3 {
            let x = p[i];
            if x < NODE0 {
                known[i] = x as u8;
            } else {
                let var = 100 + x - NODE0;
                let v = self.val[var as usize];
                if v < 0 {
                    q = i;
                } else {
                    known[i] = v as u8;
                    ls.push(lit(var, v as u8));
                }
            }
        }
        if q == 3 {
            return Ok(());
        }
        let u = 100 + p[q] - NODE0;
        let fin = c & FIN != 0;
        let xvar = if fin { 0 } else { 100 + c - NODE0 };
        for a in 0..4u8 {
            if self.dom[u as usize] >> a & 1 == 0 {
                continue;
            }
            let mut kv = known;
            kv[q] = a;
            let k = key(kv[0], kv[1], kv[2]);
            let v = self.val[k];
            if v < 0 {
                self.back_watch[k].push(c);
                self.trail.push(Ev::BackWatch(k as u32));
                continue;
            }
            let v = v as u8;
            let mut extra: Vec<u32> = vec![];
            let bad = if fin {
                v != F
            } else if v == F {
                true
            } else if self.val[xvar as usize] >= 0 {
                if self.val[xvar as usize] as u8 != v {
                    extra.push(lit(xvar, self.val[xvar as usize] as u8));
                    true
                } else {
                    false
                }
            } else if self.dom[xvar as usize] >> v & 1 == 0 {
                let rr = self.rem_reason[xvar as usize * 8 + v as usize];
                if rr != NONE {
                    extra.extend_from_slice(&self.reasons[rr as usize].clone());
                }
                true
            } else {
                false
            };
            if bad {
                let mut r = ls.clone();
                if !self.fixed_k(k) {
                    r.push(lit(k as u32, v));
                }
                r.extend(extra);
                let rid = self.new_reason(r);
                self.bwd_removed += 1;
                self.remove(u, a, rid)?;
            }
        }
        Ok(())
    }

    /// 消費者 c の前の3つが揃った
    fn on_ready(&mut self, c: u32) -> Result<(), Vec<u32>> {
        let p = self.consumer_preds(c);
        let (pv, ls) = self.pred_vals(&p);
        let k = key(pv[0], pv[1], pv[2]);
        let ci = if c & FIN != 0 { self.g.preds.len() + (c & !FIN) as usize } else { (c - NODE0) as usize };
        self.is_ready[ci] = true;
        self.trail.push(Ev::Ready(c));
        if self.val[k] >= 0 {
            let v = self.val[k] as u8;
            let mut r = ls.clone();
            if !self.fixed_k(k) {
                r.push(lit(k as u32, v));
            }
            if c & FIN != 0 {
                if v != F {
                    return Err(r);
                }
                return Ok(());
            }
            if v == F {
                return Err(r);
            }
            let rid = self.new_reason(r);
            return self.assign(100 + c - NODE0, v, rid);
        }
        self.ready[k].push(c);
        if c & FIN != 0 {
            let rid = self.new_reason(ls);
            for a in 0..4u8 {
                self.remove(k as u32, a, rid)?;
            }
        } else {
            let rid = self.new_reason(ls.clone());
            self.remove(k as u32, F, rid)?;
            let j = (c - NODE0) as usize;
            let var = 100 + j;
            if self.val[var] >= 0 {
                let x = self.val[var] as u8;
                let mut r = ls.clone();
                r.push(lit(var as u32, x));
                let rid = self.new_reason(r);
                for a in 0..4u8 {
                    if a != x {
                        self.remove(k as u32, a, rid)?;
                    }
                }
            }
            for a in 0..4u8 {
                if self.dom[var] >> a & 1 == 0 {
                    let mut r = ls.clone();
                    let rr = self.rem_reason[var * 8 + a as usize];
                    if rr != NONE {
                        r.extend_from_slice(&self.reasons[rr as usize].clone());
                    }
                    let rid = self.new_reason(r);
                    self.remove(k as u32, a, rid)?;
                }
            }
        }
        Ok(())
    }

    #[inline]
    fn fixed_k(&self, k: usize) -> bool {
        self.fixed[k] >= 0
    }

    /// 伝播。矛盾ならその要素を返す
    fn propagate(&mut self) -> Result<(), Vec<u32>> {
        while self.qhead < self.trail.len() {
            let ev = self.trail[self.qhead];
            self.qhead += 1;
            let var = match ev {
                Ev::Assign(v) => v,
                Ev::Remove(v, _) if v >= 100 => {
                    let j = (v - 100) as usize;
                    if self.val[v as usize] < 0 && self.pending[j] == 1 {
                        self.backward(NODE0 + j as u32)?;
                    }
                    continue;
                }
                _ => continue,
            };
            let a = self.val[var as usize] as u8;
            // nogood の見張り
            self.prop_watches(lit(var, a))?;
            if var < 100 {
                // 遷移が決まった: 待っている消費者に値を流す
                let list = std::mem::take(&mut self.ready[var as usize]);
                let mut res = Ok(());
                for &c in &list {
                    if res.is_err() {
                        break;
                    }
                    let p = self.consumer_preds(c);
                    let (_, mut ls) = self.pred_vals(&p);
                    ls.push(lit(var, a));
                    if c & FIN != 0 {
                        if a != F {
                            res = Err(ls);
                        }
                    } else if a == F {
                        res = Err(ls);
                    } else {
                        let rid = self.new_reason(ls);
                        res = self.assign(100 + c - NODE0, a, rid);
                    }
                }
                self.ready[var as usize] = list;
                res?;
                let bl = self.back_watch[var as usize].clone();
                for c in bl {
                    self.backward(c)?;
                }
            } else {
                // ノードが決まった: 自分の後ろ向き伝播、消費者の待ち数を減らす
                let j = (var - 100) as usize;
                if self.pending[j] == 1 {
                    self.backward(NODE0 + j as u32)?;
                }
                let nn = self.g.preds.len();
                for idx in 0..self.succ[j].len() {
                    let c = self.succ[j][idx];
                    let ci = if c & FIN != 0 { nn + (c & !FIN) as usize } else { (c - NODE0) as usize };
                    self.pending[ci] -= 1;
                    self.trail.push(Ev::Pending(c));
                    if self.pending[ci] == 0 {
                        self.on_ready(c)?;
                    } else if self.pending[ci] == 1 {
                        self.backward(c)?;
                    }
                }
            }
        }
        Ok(())
    }

    fn lit_true(&self, l: u32) -> bool {
        self.val[lvar(l) as usize] == lval(l) as i8
    }
    fn lit_false(&self, l: u32) -> bool {
        let v = lvar(l) as usize;
        (self.val[v] >= 0 && self.val[v] != lval(l) as i8) || self.dom[v] >> lval(l) & 1 == 0
    }

    fn prop_watches(&mut self, l: u32) -> Result<(), Vec<u32>> {
        let list = std::mem::take(&mut self.watches[l as usize]);
        let mut keep = Vec::with_capacity(list.len());
        let mut res = Ok(());
        let mut i = 0;
        while i < list.len() {
            let id = list[i];
            i += 1;
            if res.is_err() {
                keep.push(id);
                continue;
            }
            let idu = id as usize;
            if self.ng[idu][0] == l {
                self.ng[idu].swap(0, 1);
            }
            let other = self.ng[idu][0];
            if self.lit_false(other) {
                keep.push(id);
                continue;
            }
            let mut moved = false;
            for jj in 2..self.ng[idu].len() {
                let q = self.ng[idu][jj];
                if !self.lit_true(q) {
                    self.ng[idu].swap(1, jj);
                    self.watches[q as usize].push(id);
                    moved = true;
                    break;
                }
            }
            if moved {
                continue;
            }
            keep.push(id);
            let rest: Vec<u32> = self.ng[idu][1..].to_vec();
            if self.lit_true(other) {
                let mut c = rest;
                c.push(other);
                res = Err(c);
            } else {
                let rid = self.new_reason(rest);
                res = self.remove(lvar(other), lval(other), rid);
            }
        }
        keep.extend_from_slice(&list[i..]);
        // keep に入れた順番を保つ（watch の残り）
        let mut w = std::mem::take(&mut self.watches[l as usize]);
        keep.append(&mut w);
        self.watches[l as usize] = keep;
        res
    }

    fn backtrack(&mut self, lv: u32) {
        if self.cur_level() <= lv {
            return;
        }
        let pos = self.trail_lim[lv as usize];
        let nn = self.g.preds.len();
        while self.trail.len() > pos {
            match self.trail.pop().unwrap() {
                Ev::Assign(v) => {
                    self.phase[v as usize] = self.val[v as usize];
                    self.val[v as usize] = -1;
                    self.reason[v as usize] = NONE;
                }
                Ev::Remove(v, a) => {
                    self.dom[v as usize] |= 1 << a;
                    self.rem_reason[v as usize * 8 + a as usize] = NONE;
                }
                Ev::Ready(c) => {
                    let ci = if c & FIN != 0 { nn + (c & !FIN) as usize } else { (c - NODE0) as usize };
                    self.is_ready[ci] = false;
                    let p = self.consumer_preds(c);
                    // 遷移の待ちリストから外す（前の値はまだ割り当てられている）
                    let (pv, _) = self.pred_vals_raw(&p);
                    let k = key(pv[0], pv[1], pv[2]);
                    if let Some(pos) = self.ready[k].iter().rposition(|&x| x == c) {
                        self.ready[k].swap_remove(pos);
                    }
                }
                Ev::Pending(c) => {
                    let ci = if c & FIN != 0 { nn + (c & !FIN) as usize } else { (c - NODE0) as usize };
                    self.pending[ci] += 1;
                }
                Ev::BackWatch(k) => {
                    self.back_watch[k as usize].pop();
                }
            }
        }
        self.trail_lim.truncate(lv as usize);
        let rl = self.reasons_lim[lv as usize];
        self.reasons.truncate(rl);
        self.reasons_lim.truncate(lv as usize);
        self.qhead = self.trail.len();
    }

    fn pred_vals_raw(&self, p: &[u32; 3]) -> ([u8; 3], ()) {
        let mut v = [0u8; 3];
        for q in 0..3 {
            let x = p[q];
            v[q] = if x < NODE0 { x as u8 } else { self.val[(100 + x - NODE0) as usize] as u8 };
        }
        (v, ())
    }

    /// 1-UIP による学習。(学習した nogood, 戻る深さ) を返す。UNSAT なら None
    fn analyze(&mut self, confl: Vec<u32>) -> Option<(Vec<u32>, u32)> {
        let cl = self.cur_level();
        if cl == 0 {
            return None;
        }
        let mut out: Vec<u32> = vec![];
        let mut counter = 0;
        let mut stack = confl;
        let mut touched: Vec<u32> = vec![];
        let mut idx = self.trail.len();
        let mut uip = NONE;
        loop {
            for &l in &stack {
                let v = lvar(l) as usize;
                if self.seen[v] || self.val[v] < 0 {
                    continue;
                }
                let lv = self.level[v];
                if lv == 0 {
                    continue;
                }
                self.seen[v] = true;
                touched.push(v as u32);
                self.act[v] += self.act_inc;
                if lv == cl {
                    counter += 1;
                } else {
                    out.push(lit(v as u32, self.val[v] as u8));
                }
            }
            // trail を遡って、今の深さで seen な割り当てを探す
            let mut found = NONE;
            while idx > 0 {
                idx -= 1;
                if let Ev::Assign(v) = self.trail[idx] {
                    if self.seen[v as usize] && self.level[v as usize] == cl {
                        found = v;
                        break;
                    }
                }
            }
            if found == NONE {
                break;
            }
            counter -= 1;
            if counter == 0 {
                uip = found;
                break;
            }
            let r = self.reason[found as usize];
            stack = if r == NONE { vec![] } else { self.reasons[r as usize].clone() };
            if r == NONE {
                // 決定なのに UIP でない（起こらないはず）
                uip = found;
                break;
            }
        }
        if self.minimize {
            let before = out.len();
            out.retain(|&l| {
                let v = lvar(l) as usize;
                let r = self.reason[v];
                if r == NONE {
                    return true;
                }
                !self.reasons[r as usize].iter().all(|&q| {
                    let qv = lvar(q) as usize;
                    self.seen[qv] || self.level[qv] == 0
                })
            });
            self.min_removed += (before - out.len()) as u64;
        }
        for v in touched {
            self.seen[v as usize] = false;
        }
        self.act_inc *= 1.0 / 0.95;
        if self.act_inc > 1e100 {
            for a in self.act.iter_mut() {
                *a *= 1e-100;
            }
            self.act_inc *= 1e-100;
        }
        let ul = lit(uip, self.val[uip as usize] as u8);
        let bt = out.iter().map(|&l| self.level[lvar(l) as usize]).max().unwrap_or(0);
        let mut ng = vec![ul];
        ng.extend(out);
        Some((ng, bt))
    }

    fn add_learned(&mut self, mut ng: Vec<u32>) -> Result<(), Vec<u32>> {
        // ng[0] = UIP（戻った後は未定）。残りは真。
        let uip = ng[0];
        if ng.len() == 1 {
            let rid = 0;
            return self.remove(lvar(uip), lval(uip), rid);
        }
        // 2番目の見張り: 最も深い残り
        let mut best = 1;
        for i in 2..ng.len() {
            if self.level[lvar(ng[i]) as usize] > self.level[lvar(ng[best]) as usize] {
                best = i;
            }
        }
        ng.swap(1, best);
        let id = self.ng.len() as u32;
        self.watches[ng[0] as usize].push(id);
        self.watches[ng[1] as usize].push(id);
        let rest = ng[1..].to_vec();
        let mut lv: Vec<u32> = ng[1..].iter().map(|&l| self.level[lvar(l) as usize]).collect();
        lv.sort();
        lv.dedup();
        self.ng_lbd.push(lv.len() as u32 + 1);
        self.ng.push(ng);
        let rid = self.new_reason(rest);
        self.remove(lvar(uip), lval(uip), rid)
    }

    /// 学習した nogood を整理する: 短い順に半分だけ残し、見張りを作り直す。
    /// 理由（reasons）は別に複製して持っているので、nogood を消しても正しさは変わらない。
    fn reduce_db(&mut self) {
        let n = self.ng.len();
        let mut order: Vec<usize> = (0..n).collect();
        order.sort_by_key(|&i| (self.ng_lbd[i], self.ng[i].len()));
        let glue: Vec<usize> = order.iter().cloned().filter(|&i| self.ng_lbd[i] <= 2).collect();
        let rest: Vec<usize> = order.iter().cloned().filter(|&i| self.ng_lbd[i] > 2).collect();
        let keep_rest = rest.len() / 2;
        let mut keep: Vec<Vec<u32>> = vec![];
        let mut keep_lbd: Vec<u32> = vec![];
        for &i in glue.iter().chain(rest.iter().take(keep_rest)) {
            keep_lbd.push(self.ng_lbd[i]);
            keep.push(std::mem::take(&mut self.ng[i]));
        }
        self.ng = keep;
        self.ng_lbd = keep_lbd;
        for w in self.watches.iter_mut() {
            w.clear();
        }
        // 見張り: 成り立っていない要素を優先して2つ選ぶ（なければ深い決定のもの）
        for id in 0..self.ng.len() {
            let ng = &mut self.ng[id];
            let mut keyed: Vec<(u8, u32, u32)> = ng
                .iter()
                .map(|&l| {
                    let v = lvar(l) as usize;
                    let t = self.val[v] == lval(l) as i8;
                    (if t { 1 } else { 0 }, if t { u32::MAX - self.level[v] } else { 0 }, l)
                })
                .collect();
            keyed.sort();
            *ng = keyed.into_iter().map(|x| x.2).collect();
            self.watches[ng[0] as usize].push(id as u32);
            self.watches[ng[1] as usize].push(id as u32);
        }
    }

    fn decide(&mut self) -> Option<(u32, u8)> {
        // 準備済みの消費者を待っている未定の遷移のうち、重みが最大のもの
        let mut best = NONE;
        let mut ba = -1.0;
        for k in 0..100 {
            if self.val[k] < 0 && !self.ready[k].is_empty() && self.act[k] > ba {
                ba = self.act[k];
                best = k as u32;
            }
        }
        if best == NONE {
            return None;
        }
        // ノード（セルの値）でも決める: 重みが遷移より大きい未定のノードがあればそれを選ぶ
        if self.node_dec {
            for v in 100..self.nv {
                if self.val[v] < 0 && self.act[v] > ba {
                    ba = self.act[v];
                    best = v as u32;
                }
            }
        }
        let d = self.dom[best as usize];
        let p = self.phase[best as usize];
        let a = if p >= 0 && d >> p & 1 == 1 { p as u8 } else { d.trailing_zeros() as u8 };
        Some((best, a))
    }

    fn solve(&mut self, tlimit: f64) -> Option<bool> {
        if self.g.unsat {
            return Some(false);
        }
        let start = Instant::now();
        // 最初から準備済みの消費者
        let nn = self.g.preds.len();
        for j in 0..nn {
            if self.pending[j] == 0 {
                if let Err(_) = self.on_ready(NODE0 + j as u32) {
                    return Some(false);
                }
            }
        }
        for f in 0..self.g.finals.len() {
            if self.pending[nn + f] == 0 {
                if let Err(_) = self.on_ready(FIN | f as u32) {
                    return Some(false);
                }
            }
        }
        for j in 0..nn {
            if self.pending[j] == 1 {
                if self.backward(NODE0 + j as u32).is_err() {
                    return Some(false);
                }
            }
        }
        for f in 0..self.g.finals.len() {
            if self.pending[nn + f] == 1 {
                if self.backward(FIN | f as u32).is_err() {
                    return Some(false);
                }
            }
        }
        let mut restart_at = 100u64;
        let mut luby_i = 1u64;
        loop {
            match self.propagate() {
                Err(confl) => {
                    self.conflicts += 1;
                    match self.analyze(confl) {
                        None => return Some(false),
                        Some((ng, bt)) => {
                            self.backtrack(bt);
                            if let Err(_) = self.add_learned(ng) {
                                if self.cur_level() == 0 {
                                    return Some(false);
                                }
                                // 学習直後の矛盾: 深さ 0 まで戻ってやり直す
                                self.backtrack(0);
                            }
                        }
                    }
                    if self.conflicts >= self.next_reduce {
                        self.reduce_db();
                        self.next_reduce = self.conflicts + 2000 + self.reduce_inc;
                        self.reduce_inc += 300;
                    }
                    if self.conflicts >= restart_at {
                        luby_i += 1;
                        restart_at = self.conflicts + 100 * luby(luby_i);
                        self.backtrack(0);
                    }
                    if self.conflicts % 256 == 0 && tlimit > 0.0 && start.elapsed().as_secs_f64() > tlimit {
                        return None;
                    }
                }
                Ok(()) => match self.decide() {
                    None => return Some(true),
                    Some((k, a)) => {
                        self.decisions += 1;
                        self.trail_lim.push(self.trail.len());
                        self.reasons_lim.push(self.reasons.len());
                        if let Err(c) = self.assign(k, a, NONE) {
                            // 起こらないはず（候補から選んでいる）
                            let _ = c;
                        }
                    }
                },
            }
        }
    }

    fn model(&self) -> [u8; 100] {
        let mut r = [Q; 100];
        for k in 0..100 {
            if self.val[k] >= 0 {
                r[k] = self.val[k] as u8;
            }
        }
        r
    }
}

fn luby(i: u64) -> u64 {
    let mut k = 1u32;
    while (1u64 << k) - 1 < i {
        k += 1;
    }
    let mut i = i;
    let mut k = k;
    loop {
        if i == (1u64 << k) - 1 {
            return 1u64 << (k - 1);
        }
        i -= (1u64 << (k - 1)) - 1;
        k = 1;
        while (1u64 << k) - 1 < i {
            k += 1;
        }
    }
}

fn sync(rule: &[u8; 100], n: usize) -> bool {
    let mut c = vec![Q; n + 2];
    let mut x = vec![Q; n + 2];
    c[0] = BD;
    c[n + 1] = BD;
    x[0] = BD;
    x[n + 1] = BD;
    c[1] = G;
    let tend = 2 * n - 2;
    for t in 1..=tend {
        for i in 1..=n {
            let v = rule[key(c[i - 1], c[i], c[i + 1])];
            if (v == F) != (t == tend) {
                return false;
            }
            x[i] = v;
        }
        std::mem::swap(&mut c, &mut x);
    }
    true
}

fn parse_germ(line: &str) -> [i8; 100] {
    let mut r = [-1i8; 100];
    r[key(Q, Q, Q)] = Q as i8;
    r[key(Q, Q, BD)] = Q as i8;
    for item in line.trim().split(',') {
        let b: Vec<char> = item.chars().collect();
        r[key(idx(b[0]), idx(b[1]), idx(b[2]))] = idx(b[4]) as i8;
    }
    r
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let get = |name: &str, def: &str| -> String {
        args.iter().position(|a| a == name).map(|i| args[i + 1].clone()).unwrap_or(def.to_string())
    };
    let germs = get("--germs", "");
    let l: usize = get("--L", "10").parse().unwrap();
    let chain = !args.iter().any(|a| a == "--nochain");
    let out = get("--out", "");
    let threads: usize = get("--threads", "1").parse().unwrap();
    let tlimit: f64 = get("--tlimit", "0").parse().unwrap();
    let no_bwd = args.iter().any(|a| a == "--nobwd");
    let with_nodedec = args.iter().any(|a| a == "--nodedec");
    let lines: Vec<String> = std::fs::read_to_string(&germs).unwrap().lines().filter(|x| !x.trim().is_empty()).map(String::from).collect();
    let sel: Vec<usize> = match get("--select", "").as_str() {
        "" => (0..lines.len()).collect(),
        s => s.split(',').map(|x| x.parse().unwrap()).collect(),
    };
    let quiet = sel.len() > 50;
    let next = std::sync::atomic::AtomicUsize::new(0);
    let outf = std::sync::Mutex::new(if out.is_empty() {
        None
    } else {
        Some(std::fs::OpenOptions::new().create(true).append(true).open(format!("{out}.jsonl")).unwrap())
    });
    let counts = std::sync::Mutex::new([0usize; 3]);
    let st_all = Instant::now();
    std::thread::scope(|s| {
        for _ in 0..threads {
            s.spawn(|| loop {
                let j = next.fetch_add(1, std::sync::atomic::Ordering::Relaxed);
                if j >= sel.len() {
                    break;
                }
                let gi = sel[j];
                let germ = parse_germ(&lines[gi]);
                let st = Instant::now();
                let g = match build(&germ, l, chain) {
                    Some(g) => g,
                    None => continue,
                };
                let nodes = g.preds.len();
                let mut sv = Solver::new(g, &germ);
                sv.bwd = !no_bwd;
                sv.node_dec = with_nodedec;
                let res = sv.solve(tlimit);
                let dt = st.elapsed().as_secs_f64();
                if res == Some(true) {
                    let m = sv.model();
                    let bad: Vec<usize> = (2..=l).filter(|&n| !sync(&m, n)).collect();
                    assert!(bad.is_empty(), "germ {gi}: モデルが長さ {bad:?} を同期しない");
                }
                let tag = match res { Some(true) => "SAT", Some(false) => "UNSAT", None => "TIMEOUT" };
                {
                    let mut c = counts.lock().unwrap();
                    c[match res { Some(true) => 0, Some(false) => 1, None => 2 }] += 1;
                }
                if !quiet {
                    println!(
                        "  germ {gi}: {} {:.3}s（ノード {}、矛盾 {}、決定 {}、伝播 {}、学習 {}、後ろ向きで除外 {}）",
                        tag, dt, nodes, sv.conflicts, sv.decisions, sv.props, sv.ng.len(), sv.bwd_removed
                    );
                }
                if let Some(f) = outf.lock().unwrap().as_mut() {
                    let line = format!(
                        "{{\"germ\": {gi}, \"L\": {l}, \"result\": \"{tag}\", \"sec\": {:.4}, \"conflicts\": {}, \"decisions\": {}}}\n",
                        dt, sv.conflicts, sv.decisions
                    );
                    f.write_all(line.as_bytes()).unwrap();
                }
            });
        }
    });
    let c = counts.into_inner().unwrap();
    println!(
        "{germs}: L={l} germ {} 個 → UNSAT {}、SAT {}、時間切れ {}（{:.1}秒）",
        c[0] + c[1] + c[2],
        c[1],
        c[0],
        c[2],
        st_all.elapsed().as_secs_f64()
    );
    let _ = NAMES;
}

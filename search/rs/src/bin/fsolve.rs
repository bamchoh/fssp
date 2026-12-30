//! germ を固定した問題（長さ 2..L を時刻 2n-2 で同期できるか）の専用ソルバー。
//!
//! 変数は germ にない近傍の遷移だけ（値は Q,G,A,B,F の5通り）。セルの状態は毎回シミュレーションで求める。
//!   - 長さ 2..L のラインを順にシミュレートし、未定義の遷移に出会ったら値を決める（決定）。
//!   - 各セルは「その値を決めるのに使った自由な遷移の集合」（依存集合、u128 のビット集合）を持つ。
//!   - 矛盾（発火前の F、発火時刻に F でない、return chain が半直線と同じ）が起きたら、
//!     矛盾したセルの依存集合とその現在の値を nogood（同時には成り立たない組）として学習し、
//!     nogood の中で最も新しい決定まで戻る（関係ない決定はやり直さない）。
//!   - ある遷移の5通りの値がすべて nogood で否定されたら、それらを合わせた nogood を作ってさらに戻る。
//! nogood が空になれば UNSAT（どう遷移を選んでも 2..L を同期できない）。
//!
//! 使い方: fsolve --germs ../logs/surv_c15_cl.txt --L 15 [--select 0,4] [--nochain] [--out ../logs/fs]
use std::io::Write;
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const F: u8 = 4;
const BD: u8 = 4; // 近傍キーでの境界
const NAMES: [char; 5] = ['Q', 'G', 'A', 'B', 'F'];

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

fn key_name(k: usize) -> String {
    let (l, c, r) = (k / 20, (k / 5) % 4, k % 5);
    let m = |x: usize| if x == 4 { '#' } else { NAMES[x] };
    format!("{}{}{}", m(l), NAMES[c], m(r))
}

enum Sim {
    Ok,
    Need(usize, u128), // 未定義の遷移と、そこに至るまでの依存集合（未使用）
    Fail(u128),        // 矛盾したセルの依存集合
}

struct Solver {
    l: usize,
    chain: bool,
    fixed: [bool; 100],
    assign: [i8; 100],
    level: [u32; 100],      // 決定の深さ（何番目の決定か）
    trail: Vec<usize>,      // 決定した遷移の順
    // 半直線（定数）
    hw: usize,
    half: Vec<u8>,
    // nogood
    ng: Vec<Vec<(u8, u8)>>,
    watches: Vec<Vec<u32>>,          // リテラル (k*5+v) -> それを見張る nogood
    forbid_id: [[u32; 5]; 100],      // (k,v) を禁止している nogood の番号+1（0 = 禁止なし）
    forbid_trail: Vec<(u8, u8, i64)>, // 禁止の記録（どの深さの割り当てに依存するか。-1 は恒久）
    sim_calls: u64,
    sim_time: f64,
    act: [f64; 100],     // 矛盾によく関わる遷移ほど大きい（VSIDS）
    act_inc: f64,
    phase: [i8; 100],    // 前回使った値
    vsids: bool,
    restarts: u64,
    restart_on: bool,
    conflicts: u64,
    decisions: u64,
    ng_len_sum: u64,
    minimize: bool,
    lookahead: bool,
    lookahead_hits: u64,
    tlimit: f64,
    sval: Vec<u8>,
    // シミュレーション用
    val: Vec<u8>,
    dep: Vec<u128>,
}

impl Solver {
    fn new(germ: &[i8; 100], l: usize, chain: bool) -> Option<Self> {
        let mut fixed = [false; 100];
        let mut assign = [-1i8; 100];
        for k in 0..100 {
            if germ[k] >= 0 {
                fixed[k] = true;
                assign[k] = germ[k];
            }
        }
        // 半直線を反斜線 2L まで germ だけで計算する
        let smax = 2 * l;
        let hw = smax + 3;
        let mut half = vec![Q; (smax + 2) * hw];
        half[1] = G;
        let get = |h: &Vec<u8>, t: usize, i: usize| -> u8 {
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
                let kk = key(get(&half, t - 1, i - 1), get(&half, t - 1, i), get(&half, t - 1, i + 1));
                if assign[kk] < 0 {
                    eprintln!("半直線 ({t},{i}) で germ にない近傍 {}", key_name(kk));
                    return None;
                }
                half[t * hw + i] = assign[kk] as u8;
            }
        }
        let w = 2 * l + 2;
        Some(Solver {
            l,
            chain,
            fixed,
            assign,
            level: [0; 100],
            trail: vec![],
            hw,
            half,
            ng: vec![],
            watches: vec![vec![]; 500],
            forbid_id: [[0; 5]; 100],
            forbid_trail: vec![],
            sim_calls: 0,
            sim_time: 0.0,
            act: [0.0; 100],
            act_inc: 1.0,
            phase: [-1; 100],
            vsids: true,
            restarts: 0,
            restart_on: true,
            conflicts: 0,
            decisions: 0,
            ng_len_sum: 0,
            minimize: true,
            lookahead: true,
            lookahead_hits: 0,
            tlimit: 0.0,
            sval: vec![0; w * (l + 2)],
            val: vec![0; w * (l + 2)],
            dep: vec![0; w * (l + 2)],
        })
    }

    #[inline]
    fn hget(&self, t: usize, i: usize) -> u8 {
        if i == 0 {
            BD
        } else if t + 1 < i {
            Q
        } else {
            self.half[t * self.hw + i]
        }
    }

    /// 長さ 2..L をシミュレートする
    fn simulate(&mut self) -> Sim {
        let w = self.l + 2;
        for n in 2..=self.l {
            let tend = 2 * n - 2;
            // 行 t の値を val[t*w + i]、依存集合を dep[t*w + i] に置く（t は n-1..tend の範囲で使う）
            for t in (n - 1)..=tend {
                for i in 1..=n {
                    if t + i <= 2 * n - 2 {
                        continue; // 半直線と同じ（定数）
                    }
                    let get = |s: &Self, tt: usize, ii: usize| -> (u8, u128) {
                        if ii == 0 || ii == n + 1 {
                            (BD, 0)
                        } else if tt + ii <= 2 * n - 2 {
                            (s.hget(tt, ii), 0)
                        } else {
                            (s.val[tt * w + ii], s.dep[tt * w + ii])
                        }
                    };
                    let (a, da) = get(self, t - 1, i - 1);
                    let (b, db) = get(self, t - 1, i);
                    let (c, dc) = get(self, t - 1, i + 1);
                    let kk = key(a, b, c);
                    let mut d = da | db | dc;
                    if !self.fixed[kk] {
                        d |= 1u128 << kk;
                    }
                    let v = self.assign[kk];
                    if v < 0 {
                        return Sim::Need(kk, d);
                    }
                    let v = v as u8;
                    let fin = t == tend;
                    if (v == F) != fin {
                        return Sim::Fail(d);
                    }
                    if self.chain && n < self.l && t + i == 2 * n - 1 && !fin && v == self.hget(t, i) {
                        return Sim::Fail(d);
                    }
                    self.val[t * w + i] = v;
                    self.dep[t * w + i] = d;
                }
            }
        }
        Sim::Ok
    }

    /// (k,v) を禁止している nogood（あれば番号）
    #[inline]
    fn blocked_by(&self, k: usize, v: u8) -> Option<u32> {
        let id = self.forbid_id[k][v as usize];
        if id == 0 { None } else { Some(id - 1) }
    }

    #[inline]
    fn is_true(&self, p: (u8, u8)) -> bool {
        self.assign[p.0 as usize] == p.1 as i8
    }

    fn set_forbid(&mut self, k: u8, v: u8, id: u32, lvl: i64) {
        if self.forbid_id[k as usize][v as usize] == 0 {
            self.forbid_id[k as usize][v as usize] = id + 1;
            self.forbid_trail.push((k, v, lvl));
        }
    }

    /// nogood を登録し、2か所を見張る。今の割り当てで1か所を残して成り立っていれば、その値を禁止する。
    fn add_nogood(&mut self, mut ng: Vec<(u8, u8)>) -> u32 {
        ng.sort();
        ng.dedup();
        for &(k, _) in &ng {
            self.act[k as usize] += self.act_inc;
        }
        self.act_inc *= 1.0 / 0.95;
        if self.act_inc > 1e100 {
            for a in self.act.iter_mut() {
                *a *= 1e-100;
            }
            self.act_inc *= 1e-100;
        }
        self.ng_len_sum += ng.len() as u64;
        let id = self.ng.len() as u32;
        if ng.len() == 1 {
            let (k, v) = ng[0];
            self.set_forbid(k, v, id, -1);
            self.ng.push(ng);
            return id;
        }
        // 成り立っていない要素を先に、成り立っている要素は深い決定から順に
        let mut keyed: Vec<((i32, i64), (u8, u8))> = ng
            .iter()
            .map(|&p| {
                let k = if self.is_true(p) { (1, -(self.level[p.0 as usize] as i64)) } else { (0, 0) };
                (k, p)
            })
            .collect();
        keyed.sort();
        let ng: Vec<(u8, u8)> = keyed.into_iter().map(|x| x.1).collect();
        let (a, b) = (ng[0], ng[1]);
        if !self.is_true(a) && self.is_true(b) && self.assign[a.0 as usize] < 0 {
            let l = self.level[b.0 as usize] as i64;
            self.set_forbid(a.0, a.1, id, l);
        }
        self.watches[a.0 as usize * 5 + a.1 as usize].push(id);
        self.watches[b.0 as usize * 5 + b.1 as usize].push(id);
        self.ng.push(ng);
        id
    }

    fn value_order(&self, k: usize) -> [u8; 5] {
        let p = self.phase[k];
        if p <= 0 {
            return [0, 1, 2, 3, 4];
        }
        let mut o = [p as u8, 0, 0, 0, 0];
        let mut j = 1;
        for v in 0..5u8 {
            if v != p as u8 {
                o[j] = v;
                j += 1;
            }
        }
        o
    }

    /// 次に決める遷移: シミュレーションが必要とした k と、重みが最大の未決定の遷移のうち重いほう
    fn choose(&self, k: usize) -> usize {
        if !self.vsids {
            return k;
        }
        let mut best = k;
        let mut ba = self.act[k];
        for kk in 0..100 {
            if !self.fixed[kk] && self.assign[kk] < 0 && self.act[kk] > ba {
                best = kk;
                ba = self.act[kk];
            }
        }
        best
    }

    /// 遷移 k を v に決め、見張りを更新する。nogood が丸ごと成り立ったらその要素を返す（矛盾）。
    fn decide(&mut self, k: usize, v: u8) -> Option<Vec<(u8, u8)>> {
        self.decisions += 1;
        self.assign[k] = v as i8;
        self.phase[k] = v as i8;
        let lvl = self.trail.len() as i64;
        self.level[k] = lvl as u32;
        self.trail.push(k);
        let lit = k * 5 + v as usize;
        let list = std::mem::take(&mut self.watches[lit]);
        let mut keep: Vec<u32> = Vec::with_capacity(list.len());
        let mut conflict = None;
        for (pos, &id) in list.iter().enumerate() {
            if conflict.is_some() {
                keep.extend_from_slice(&list[pos..]);
                break;
            }
            let idu = id as usize;
            if self.ng[idu][0] == (k as u8, v) {
                self.ng[idu].swap(0, 1);
            }
            let other = self.ng[idu][0];
            // 代わりに見張れる、成り立っていない要素を探す
            let mut moved = false;
            for j in 2..self.ng[idu].len() {
                let p = self.ng[idu][j];
                if !self.is_true(p) {
                    self.ng[idu].swap(1, j);
                    self.watches[p.0 as usize * 5 + p.1 as usize].push(id);
                    moved = true;
                    break;
                }
            }
            if moved {
                continue;
            }
            keep.push(id);
            if self.is_true(other) {
                conflict = Some(self.ng[idu].clone());
            } else if self.assign[other.0 as usize] < 0 {
                self.set_forbid(other.0, other.1, id, lvl);
            }
        }
        self.watches[lit] = keep;
        conflict
    }

    fn unassign_above(&mut self, lv: usize) {
        while self.trail.len() > lv {
            let k = self.trail.pop().unwrap();
            self.assign[k] = -1;
        }
        let lv = lv as i64;
        let mut i = 0;
        while i < self.forbid_trail.len() {
            let (k, v, l) = self.forbid_trail[i];
            if l >= lv {
                self.forbid_id[k as usize][v as usize] = 0;
                self.forbid_trail.swap_remove(i);
            } else {
                i += 1;
            }
        }
    }

    /// 遷移 k の値を、nogood に否定されないものから選ぶ。全滅なら合成した nogood を返す（Err）。
    /// lookahead が有効なら、各値を仮に置いて値の集合のシミュレーションで必ず矛盾するかを調べ、
    /// 矛盾する値は（最小化した）nogood として記録して候補から外す。
    fn pick(&mut self, k: usize) -> Result<u8, Vec<(u8, u8)>> {
        if self.lookahead {
            let mut assigned: u128 = 0;
            for &kk in &self.trail {
                assigned |= 1u128 << kk;
            }
            self.level[k] = self.trail.len() as u32;
            for v in self.value_order(k) {
                if self.blocked_by(k, v).is_some() {
                    continue;
                }
                self.assign[k] = v as i8;
                let keep = assigned | 1u128 << k;
                if self.sim_fails(keep) {
                    self.lookahead_hits += 1;
                    let d = self.minimize_set(keep);
                    let ng: Vec<(u8, u8)> = (0..100).filter(|&kk| d >> kk & 1 == 1).map(|kk| (kk as u8, self.assign[kk] as u8)).collect();
                    self.assign[k] = -1;
                    if d >> k & 1 == 0 {
                        // k を含まない: 今の割り当てだけで既に矛盾している
                        return Err(ng);
                    }
                    self.add_nogood(ng);
                    continue;
                }
                self.assign[k] = -1;
                return Ok(v);
            }
            self.assign[k] = -1;
        }
        let mut reason: Vec<(u8, u8)> = vec![];
        for v in self.value_order(k) {
            match self.blocked_by(k, v) {
                None => return Ok(v),
                Some(id) => {
                    for &(kk, vv) in &self.ng[id as usize] {
                        if kk as usize != k {
                            reason.push((kk, vv));
                        }
                    }
                }
            }
        }
        Err(reason)
    }

    /// 値の集合によるシミュレーション。keep に含まれる自由な遷移だけ現在の値を使い、
    /// それ以外の自由な遷移は「どの値でもありうる」とする。どう選んでも必ず矛盾するなら true。
    fn sim_fails(&mut self, keep: u128) -> bool {
        let st = Instant::now();
        let r = self.sim_fails_inner(keep);
        self.sim_calls += 1;
        self.sim_time += st.elapsed().as_secs_f64();
        r
    }

    fn sim_fails_inner(&mut self, keep: u128) -> bool {
        let w = self.l + 2;
        const FB: u8 = 1 << F;
        for n in 2..=self.l {
            let tend = 2 * n - 2;
            for t in (n - 1)..=tend {
                for i in 1..=n {
                    if t + i <= 2 * n - 2 {
                        continue;
                    }
                    let getm = |s: &Self, tt: usize, ii: usize| -> u8 {
                        if ii == 0 || ii == n + 1 {
                            1 << BD
                        } else if tt + ii <= 2 * n - 2 {
                            1 << s.hget(tt, ii)
                        } else {
                            s.sval[tt * w + ii]
                        }
                    };
                    let (ma, mb, mc) = (getm(self, t - 1, i - 1), getm(self, t - 1, i), getm(self, t - 1, i + 1));
                    let mut m: u8 = 0;
                    'combo: for a in 0..5u8 {
                        if ma >> a & 1 == 0 {
                            continue;
                        }
                        for b in 0..4u8 {
                            if mb >> b & 1 == 0 {
                                continue;
                            }
                            for c in 0..5u8 {
                                if mc >> c & 1 == 0 {
                                    continue;
                                }
                                let kk = key(a, b, c);
                                let known = self.fixed[kk] || (keep >> kk & 1 == 1 && self.assign[kk] >= 0);
                                if known {
                                    m |= 1 << self.assign[kk];
                                } else {
                                    m = 0x1F;
                                    break 'combo;
                                }
                            }
                        }
                    }
                    let fin = t == tend;
                    if fin {
                        if m & FB == 0 {
                            return true;
                        }
                        continue;
                    }
                    m &= !FB;
                    if self.chain && n < self.l && t + i == 2 * n - 1 {
                        m &= !(1 << self.hget(t, i));
                    }
                    if m == 0 {
                        return true;
                    }
                    self.sval[t * w + i] = m;
                }
            }
        }
        false
    }

    /// 矛盾の原因の集合から、外しても必ず矛盾が起きる遷移を取り除く（新しい決定から順に試す）
    fn minimize_set(&mut self, d: u128) -> u128 {
        if !self.sim_fails(d) {
            return d;
        }
        let mut ks: Vec<usize> = (0..100).filter(|&k| d >> k & 1 == 1).collect();
        ks.sort_by_key(|&k| std::cmp::Reverse(self.level[k]));
        let mut keep = d;
        for k in ks {
            let trial = keep & !(1u128 << k);
            if self.sim_fails(trial) {
                keep = trial;
            }
        }
        keep
    }

    /// 解く。Some(true) = SAT、Some(false) = UNSAT、None = 時間切れ
    fn solve(&mut self) -> bool {
        self.solve_limited().unwrap_or(false)
    }

    fn solve_limited(&mut self) -> Option<bool> {
        let start = Instant::now();
        let mut iter: u64 = 0;
        let mut next_restart: u64 = 64;
        loop {
            iter += 1;
            if self.tlimit > 0.0 && iter % 256 == 0 && start.elapsed().as_secs_f64() > self.tlimit {
                return None;
            }
            match self.simulate() {
                Sim::Ok => return Some(true),
                Sim::Need(k0, _) => {
                    // リスタート（Luby 数列 × 64 回の学習ごと）
                    if self.restart_on && self.ng.len() as u64 >= next_restart {
                        self.restarts += 1;
                        next_restart = self.ng.len() as u64 + 64 * luby(self.restarts + 1);
                        self.unassign_above(0);
                        continue;
                    }
                    let k = self.choose(k0);
                    match self.pick(k) {
                        Ok(v) => {
                            if let Some(c) = self.decide(k, v) {
                                if !self.resolve(c) {
                                    return Some(false);
                                }
                            }
                        }
                        Err(reason) => {
                            // 決定する前から全値が否定されている: reason が新しい矛盾
                            if !self.resolve(reason) {
                                return Some(false);
                            }
                        }
                    }
                }
                Sim::Fail(d) => {
                    self.conflicts += 1;
                    let d = if self.minimize { self.minimize_set(d) } else { d };
                    let mut ng = vec![];
                    for k in 0..100 {
                        if d >> k & 1 == 1 {
                            ng.push((k as u8, self.assign[k] as u8));
                        }
                    }
                    if !self.resolve(ng) {
                        return Some(false);
                    }
                }
            }
        }
    }

    /// 矛盾の nogood を学習し、その中で最も新しい決定まで戻って値を変える。
    /// 戻る先の遷移の値が全滅したら、合成した nogood でさらに戻る。UNSAT なら false。
    fn resolve(&mut self, mut ng: Vec<(u8, u8)>) -> bool {
        loop {
            if ng.is_empty() {
                return false;
            }
            if self.minimize {
                let mut d = 0u128;
                for &(k, _) in &ng {
                    d |= 1u128 << k;
                }
                let d2 = self.minimize_set(d);
                if d2 != d {
                    ng.retain(|&(k, _)| d2 >> k & 1 == 1);
                    if ng.is_empty() {
                        return false;
                    }
                }
            }
            // nogood の中で最も新しい決定まで戻り（deep 自身も外す）、nogood を学習する
            let (deep, _) = ng.iter().map(|&(k, _)| (k as usize, self.level[k as usize])).max_by_key(|x| x.1).unwrap();
            let lv = self.level[deep] as usize;
            self.unassign_above(lv);
            self.add_nogood(ng.clone());
            match self.pick(deep) {
                Ok(v) => match self.decide(deep, v) {
                    None => return true,
                    Some(c) => {
                        ng = c;
                        continue;
                    }
                },
                Err(reason) => {
                    ng = reason;
                }
            }
        }
    }

    fn model(&self) -> [u8; 100] {
        let mut r = [Q; 100];
        for k in 0..100 {
            if self.assign[k] >= 0 {
                r[k] = self.assign[k] as u8;
            }
        }
        r
    }
}

/// Luby 数列 1,1,2,1,1,2,4,1,1,2,...（i は 1 始まり）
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
    let no_min = args.iter().any(|a| a == "--nomin");
    let no_la = args.iter().any(|a| a == "--nola");
    let no_vsids = args.iter().any(|a| a == "--novsids");
    let no_restart = args.iter().any(|a| a == "--norestart");
    let out = get("--out", "");
    let threads: usize = get("--threads", "1").parse().unwrap();
    let tlimit: f64 = get("--tlimit", "0").parse().unwrap();
    let dump = get("--dump", "");
    let dumpmax: usize = get("--dumpmax", "5").parse().unwrap();
    let lines: Vec<String> = std::fs::read_to_string(&germs).unwrap().lines().filter(|x| !x.trim().is_empty()).map(String::from).collect();
    let sel: Vec<usize> = match get("--select", "").as_str() {
        "" => (0..lines.len()).collect(),
        s => s.split(',').map(|x| x.parse().unwrap()).collect(),
    };
    let quiet = sel.len() > 50;
    let next = std::sync::atomic::AtomicUsize::new(0);
    let results = std::sync::Mutex::new(Vec::new());
    let st_all = Instant::now();
    let outf = std::sync::Mutex::new(if out.is_empty() {
        None
    } else {
        Some(std::fs::OpenOptions::new().create(true).append(true).open(format!("{out}.jsonl")).unwrap())
    });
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
                let mut sv = match Solver::new(&germ, l, chain) {
                    Some(s) => s,
                    None => continue,
                };
                sv.minimize = !no_min;
                sv.lookahead = !no_la;
                sv.tlimit = tlimit;
                sv.vsids = !no_vsids;
                sv.restart_on = !no_restart;
                let res = sv.solve_limited();
                let sat = res == Some(true);
                let dt = st.elapsed().as_secs_f64();
                if sat {
                    let m = sv.model();
                    let bad: Vec<usize> = (2..=l).filter(|&n| !sync(&m, n)).collect();
                    assert!(bad.is_empty(), "germ {gi}: モデルが長さ {bad:?} を同期しない");
                }
                if !quiet {
                    println!(
                        "  germ {gi}: {} {:.2}s（矛盾 {}、決定 {}、nogood {}、平均の大きさ {:.1}、先読みで除外 {}、集合シミュレーション {} 回 {:.1}s、リスタート {}）",
                        match res { Some(true) => "SAT", Some(false) => "UNSAT", None => "時間切れ" },
                        dt,
                        sv.conflicts,
                        sv.decisions,
                        sv.ng.len(),
                        sv.ng_len_sum as f64 / sv.ng.len().max(1) as f64,
                        sv.lookahead_hits,
                        sv.sim_calls,
                        sv.sim_time,
                        sv.restarts
                    );
                }
                let tag = match res { Some(true) => "SAT", Some(false) => "UNSAT", None => "TIMEOUT" };
                if !dump.is_empty() {
                    // 短い nogood を「近傍=値」のカンマ区切りで書き出す（CaDiCaL に節として渡す用）
                    let path = format!("{dump}_g{gi}_L{l}.txt");
                    let mut f = std::io::BufWriter::new(std::fs::File::create(&path).unwrap());
                    let mut cnt = 0;
                    for ng in &sv.ng {
                        if ng.len() <= dumpmax {
                            let items: Vec<String> = ng.iter().map(|&(k, v)| format!("{}={}", key_name(k as usize), NAMES[v as usize])).collect();
                            writeln!(f, "{}", items.join(",")).unwrap();
                            cnt += 1;
                        }
                    }
                    println!("  germ {gi}: 長さ {dumpmax} 以下の nogood {cnt} 個を {path} に書き出した");
                }
                if let Some(f) = outf.lock().unwrap().as_mut() {
                    let line = format!("{{\"germ\": {gi}, \"L\": {l}, \"result\": \"{tag}\", \"sec\": {:.3}, \"conflicts\": {}, \"decisions\": {}}}
", dt, sv.conflicts, sv.decisions);
                    f.write_all(line.as_bytes()).unwrap();
                    f.flush().unwrap();
                }
                results.lock().unwrap().push((gi, res, dt, sv.conflicts));
            });
        }
    });
    let mut res = results.into_inner().unwrap();
    res.sort_by_key(|r| r.0);
    let nsat = res.iter().filter(|r| r.1 == Some(true)).count();
    let nto = res.iter().filter(|r| r.1.is_none()).count();
    println!(
        "{germs}: L={l} germ {} 個 → UNSAT {}、SAT {}、時間切れ {}（{:.1}秒）",
        res.len(),
        res.len() - nsat - nto,
        nsat,
        nto,
        st_all.elapsed().as_secs_f64()
    );
}

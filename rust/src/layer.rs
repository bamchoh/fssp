// --layer モード(層方式)。設計は リポジトリ直下の LAYER-DESIGN.md。
//
// セルの状態 = (基底, 凍結, 層)。
//   基底: 素の FSSP 規則表(balzer など、故障を知らない素の規則)の状態。
//   凍結: セル自身の機能(全セル共通の局所規則)。
//     - 凍結信号が届いたステップ: 自分の値は変えず、そのステップで読んだ左隣の値を
//       保存して凍結フラグを立てる。凍結中は保持した自分の値をそのまま隣に見せる。
//     - 解凍信号が届いたステップ: (保存した左隣, 自分, 今の右隣) で基底の規則を引き、
//       凍結フラグを下ろす。
//     凍結波と解凍波はどちらも右から左へ 1 セル/ステップで進むので、凍結中の左隣は
//     自分より 1 ステップ進んだ値を保持している。解凍直後の 1 ステップだけその値が
//     合わないので、凍結した瞬間の左隣の値を自分で持っておく。
//   層: レーンごとの信号の集合(ビット集合)。
//     R  右行き 1/1     L  左行き 1/1
//     T  1/3 右行き(位相 0,1,2。位相 2 の次のステップで右隣へ移り位相 0)
//     M  移動しない印
//     移動はレーンの定義として全セル共通に持ち、層の規則ファイル(*.lay.txt)には
//     移動以外の出来事(生まれる/消える/向きを変える/1 歩止まる/出会って別の信号を
//     出す)だけを書く。規則は基底の状態を見ない。
//
// 故障セルは基底に対して壁(外部状態)。層の R/L は写すだけ(判断しない)、T と M は
// 故障セルに入ると消える。
//
// 凍結/解凍の指令: 左行きレーンに名前 `frz` / `thw` の信号が載っているステップで
// 凍結/解凍する(--inject の制御信号も同じ扱い)。
use crate::{Config, Ctrl, St, BITS};

#[inline]
fn rule(config: &Config, l: St, c: St, r: St) -> St {
    config.rules[((l as usize) << (2 * BITS)) + ((c as usize) << BITS) + (r as usize)]
}

// ── 層の規則ファイル ────────────────────────────────────────────────
//
//   signal R S          # レーン R に信号 S を宣言(R/L/M、各 64 個まで)
//   init R+S T+         # 初期配置の将軍セル(セル 1)の層
//   init1 R+a1 R+b1     # I_1 が 1 セルで最後の区間でないときに足す層。これがあると、
//                       # そのセルは発火せず、凍結した将軍として始まる(セル機能 4)
//   rule <条件>, <条件> -> <動作> <動作>
//
// 条件(カンマ区切り、全て成り立つとき適用。! で否定):
//   c.R:S  l.R:S  r.L:R2   自分(c)/左隣(l)/右隣(r)のレーンに信号がある
//   c.T  c.T:2            自分に 1/3 信号がある(位相指定可)。l.T, r.T も可
//   lb  rb                左隣/右隣が故障セルか壁(区間の端)
//   lf  rf  lw  rw        左隣/右隣が故障セル / 壁(配列の端)
//   l.lf  r.rf など         隣のセルについての同じ条件(l.lb, r.rw なども可)
//   frozen                自分が凍結している
// 動作(空白区切り):
//   R+S R-S L+frz M+x M-x   このステップの出力に信号を足す/消す
//   R=S                     信号 S をこのセルに 1 歩とどめる(移動させない)
//   T+  T-                  位相 0 の 1/3 信号を足す/自分の 1/3 信号を消す
//   general                 基底を将軍にする
//   freeze  thaw            このステップで凍結/解凍する(左行きの frz/thw が届いたときと同じ)
// 規則は上から順に全て照合し、当てはまったものをすべて適用する(照合は全て
// このステップの開始時の値に対して行う)。

#[derive(Clone, Copy, PartialEq, Eq, Debug)]
enum Lane {
    R,
    L,
    M,
}

#[derive(Clone, Copy, Debug)]
enum Who {
    C,
    Lft,
    Rgt,
}

#[derive(Clone, Debug)]
enum Cond {
    Has(Who, Lane, u64, bool),      // (誰, レーン, ビット, 否定でないか)
    Slow(Who, Option<u8>, bool),    // 1/3 信号(位相)
    Lb(bool),
    Rb(bool),
    Lf(bool),
    Rf(bool),
    Lw(bool),
    Rw(bool),
    Frozen(bool),
    Nb(Who, Box<Cond>), // 隣のセルについての構造の条件
}

#[derive(Clone, Debug)]
enum Act {
    Add(Lane, u64),
    Del(Lane, u64),
    Hold(Lane, u64),
    SlowAdd,
    SlowDel,
    General,
    Freeze,
    Thaw,
}

#[derive(Clone, Debug)]
struct LRule {
    conds: Vec<Cond>,
    acts: Vec<Act>,
    text: String,
}

// 近傍半径 1 の検査。規則はセル c で (c−1, c, c+1) を読むが、動く信号の出力は隣のセルの
// 次の状態になる。右へ動く出力(R+X、R-X、R=X、T-)は c+1 の次の状態なので c−1 を読んではならず、
// 左へ動く出力(L+X、L-X、L=X)は c−1 の次の状態なので c+1 を読んではならない。
// R+X と R=X を同じ規則で組にした出力は c にとどまるので、c−1 を読んでよい(L も同様)。
// 自分の構造(lf、rf など)はセル自身の状態の一部として扱う。
fn locality(conds: &[Cond], acts: &[Act]) -> Result<(), String> {
    fn who(c: &Cond) -> Option<Who> {
        match c {
            Cond::Has(w, ..) | Cond::Slow(w, ..) | Cond::Nb(w, _) => Some(*w),
            _ => None,
        }
    }
    let reads_l = conds.iter().any(|c| matches!(who(c), Some(Who::Lft)));
    let reads_r = conds.iter().any(|c| matches!(who(c), Some(Who::Rgt)));
    let held = |lane: Lane, b: u64| acts.iter().any(|a| matches!(a, Act::Hold(l, h) if *l == lane && h & b == b));
    let added = |lane: Lane, b: u64| acts.iter().any(|a| matches!(a, Act::Add(l, h) if *l == lane && h & b == b));
    for a in acts {
        let bad = match *a {
            Act::Add(Lane::R, b) => reads_l && !held(Lane::R, b),
            Act::Hold(Lane::R, b) => reads_l && !added(Lane::R, b),
            Act::Del(Lane::R, _) => reads_l,
            Act::Add(Lane::L, b) => reads_r && !held(Lane::L, b),
            Act::Hold(Lane::L, b) => reads_r && !added(Lane::L, b),
            Act::Del(Lane::L, _) => reads_r,
            Act::SlowDel => reads_l,
            _ => false,
        };
        if bad {
            return Err(format!("rule reads a neighbour and moves a signal past the neighbourhood (radius 2): {:?}", a));
        }
    }
    Ok(())
}

pub struct LayerRules {
    names: [Vec<String>; 3], // R, L, M の信号名(ビット順)
    init_r: u64,
    init_l: u64,
    init_m: u64,
    init_t: bool,
    init1: Option<(u64, u64, u64)>,
    rules: Vec<LRule>,
    frz: u64, // L レーンの frz / thw のビット(無ければ 0)
    thw: u64,
}

fn lane_of(s: &str) -> Option<Lane> {
    match s {
        "R" => Some(Lane::R),
        "L" => Some(Lane::L),
        "M" => Some(Lane::M),
        _ => None,
    }
}

fn lane_ix(l: Lane) -> usize {
    match l {
        Lane::R => 0,
        Lane::L => 1,
        Lane::M => 2,
    }
}

impl LayerRules {
    pub fn empty() -> LayerRules {
        LayerRules { names: [vec![], vec![], vec![]], init_r: 0, init_l: 0, init_m: 0, init_t: false, init1: None, rules: vec![], frz: 0, thw: 0 }
    }

    fn bit(&self, lane: Lane, name: &str) -> Result<u64, String> {
        match self.names[lane_ix(lane)].iter().position(|n| n == name) {
            Some(i) => Ok(1 << i),
            None => Err(format!("undeclared signal {:?}:{}", lane, name)),
        }
    }

    // "R+S" "R-S" "R=S" の形を (レーン, ビット) に
    fn lane_sig(&self, s: &str, op: char) -> Result<(Lane, u64), String> {
        let (l, name) = s.split_once(op).ok_or_else(|| format!("bad term: {}", s))?;
        let lane = lane_of(l).ok_or_else(|| format!("bad lane: {}", s))?;
        Ok((lane, self.bit(lane, name)?))
    }

    pub fn parse(text: &str) -> Result<LayerRules, String> {
        let mut lr = LayerRules::empty();
        for (no, raw) in text.lines().enumerate() {
            let line = raw.split('#').next().unwrap().trim();
            if line.is_empty() {
                continue;
            }
            let err = |e: String| format!("line {}: {}: {}", no + 1, e, raw.trim());
            let mut words = line.split_whitespace();
            match words.next().unwrap() {
                "signal" => {
                    let lane = words.next().and_then(lane_of).ok_or_else(|| err("bad lane".into()))?;
                    let name = words.next().ok_or_else(|| err("missing name".into()))?;
                    let v = &mut lr.names[lane_ix(lane)];
                    if v.len() >= 64 {
                        return Err(err("too many signals".into()));
                    }
                    v.push(name.to_string());
                }
                "init1" => {
                    let mut v = (0u64, 0u64, 0u64);
                    for w in words {
                        let (lane, b) = lr.lane_sig(w, '+').map_err(err)?;
                        match lane {
                            Lane::R => v.0 |= b,
                            Lane::L => v.1 |= b,
                            Lane::M => v.2 |= b,
                        }
                    }
                    lr.init1 = Some(v);
                }
                "init" => {
                    for w in words {
                        if w == "T+" {
                            lr.init_t = true;
                            continue;
                        }
                        let (lane, b) = lr.lane_sig(w, '+').map_err(err)?;
                        match lane {
                            Lane::R => lr.init_r |= b,
                            Lane::L => lr.init_l |= b,
                            Lane::M => lr.init_m |= b,
                        }
                    }
                }
                "rule" => {
                    let body = line["rule".len()..].trim();
                    let (lhs, rhs) = body.split_once("->").ok_or_else(|| err("missing ->".into()))?;
                    let mut conds = vec![];
                    for t in lhs.split(',').map(|s| s.trim()).filter(|s| !s.is_empty()) {
                        let (pos, t) = match t.strip_prefix('!') {
                            Some(r) => (false, r),
                            None => (true, t),
                        };
                        let c = match t {
                            "lb" => Cond::Lb(pos),
                            "rb" => Cond::Rb(pos),
                            "lf" => Cond::Lf(pos),
                            "rf" => Cond::Rf(pos),
                            "lw" => Cond::Lw(pos),
                            "rw" => Cond::Rw(pos),
                            "frozen" => Cond::Frozen(pos),
                            _ => {
                                let (who, rest) = t.split_once('.').ok_or_else(|| err(format!("bad cond {}", t)))?;
                                let who = match who {
                                    "c" => Who::C,
                                    "l" => Who::Lft,
                                    "r" => Who::Rgt,
                                    _ => return Err(err(format!("bad who {}", t))),
                                };
                                if ["lb", "rb", "lf", "rf", "lw", "rw"].contains(&rest) {
                                    let inner = match rest {
                                        "lb" => Cond::Lb(pos),
                                        "rb" => Cond::Rb(pos),
                                        "lf" => Cond::Lf(pos),
                                        "rf" => Cond::Rf(pos),
                                        "lw" => Cond::Lw(pos),
                                        _ => Cond::Rw(pos),
                                    };
                                    Cond::Nb(who, Box::new(inner))
                                } else if rest == "T" {
                                    Cond::Slow(who, None, pos)
                                } else if let Some(ph) = rest.strip_prefix("T:") {
                                    let ph: u8 = ph.parse().map_err(|_| err(format!("bad phase {}", t)))?;
                                    Cond::Slow(who, Some(ph), pos)
                                } else {
                                    let (lane, b) = lr.lane_sig(rest, ':').map_err(err)?;
                                    Cond::Has(who, lane, b, pos)
                                }
                            }
                        };
                        conds.push(c);
                    }
                    let mut acts = vec![];
                    for w in rhs.split_whitespace() {
                        let a = match w {
                            "T+" => Act::SlowAdd,
                            "T-" => Act::SlowDel,
                            "general" => Act::General,
                            "freeze" => Act::Freeze,
                            "thaw" => Act::Thaw,
                            _ if w.contains('+') => {
                                let (l, b) = lr.lane_sig(w, '+').map_err(err)?;
                                Act::Add(l, b)
                            }
                            _ if w.contains('=') => {
                                let (l, b) = lr.lane_sig(w, '=').map_err(err)?;
                                Act::Hold(l, b)
                            }
                            _ if w.contains('-') => {
                                let (l, b) = lr.lane_sig(w, '-').map_err(err)?;
                                Act::Del(l, b)
                            }
                            _ => return Err(err(format!("bad action {}", w))),
                        };
                        acts.push(a);
                    }
                    locality(&conds, &acts).map_err(err)?;
                    lr.rules.push(LRule { conds, acts, text: body.to_string() });
                }
                w => return Err(err(format!("unknown keyword {}", w))),
            }
        }
        lr.frz = lr.bit(Lane::L, "frz").unwrap_or(0);
        lr.thw = lr.bit(Lane::L, "thw").unwrap_or(0);
        Ok(lr)
    }

    fn names_of(&self, lane: Lane, bits: u64) -> Vec<&str> {
        let v = &self.names[lane_ix(lane)];
        (0..v.len()).filter(|i| bits & (1 << i) != 0).map(|i| v[i].as_str()).collect()
    }
}

// ── セル配列 ────────────────────────────────────────────────────────

pub struct LayerCells {
    pub base: Vec<St>,       // 基底の状態(0 と n+1 は壁)
    pub frozen: Vec<bool>,   // 凍結フラグ
    pub saved_left: Vec<St>, // 凍結した瞬間の左隣の値
    pub saved_right: Vec<St>, // 凍結した瞬間の右隣の値(右へ進む凍結波、中点からの凍結)
    pub ctrl: Vec<Ctrl>,     // --inject の凍結/解凍信号(左へ 1/1)
    r: Vec<u64>,
    l: Vec<u64>,
    m: Vec<u64>,
    t: Vec<u8>, // 1/3 信号の位相のビット集合(bit k = 位相 k)
    mask: Vec<bool>,
}

impl LayerCells {
    pub fn new(n: usize, mask: &[bool], config: &Config, lr: &LayerRules) -> LayerCells {
        let ext = config.external as St;
        let mut base = vec![config.soldier as St; n + 2];
        base[0] = ext;
        base[n + 1] = ext;
        base[1] = config.general as St;
        for c in 1..=n {
            if mask[c] {
                base[c] = ext;
            }
        }
        let mut lc = LayerCells {
            base,
            frozen: vec![false; n + 2],
            saved_left: vec![ext; n + 2],
            saved_right: vec![ext; n + 2],
            ctrl: vec![Ctrl::None; n + 2],
            r: vec![0; n + 2],
            l: vec![0; n + 2],
            m: vec![0; n + 2],
            t: vec![0; n + 2],
            mask: mask.to_vec(),
        };
        // 長さ 1 の区間は即発火(セル機能の決まり 4。初期配置の将軍にも同じく適用)。
        // ただし最後の区間でなく、層の規則が init1 を持つなら、凍結した将軍として始まる
        // (将軍になる 1 ステップ前に凍結したとみなし、層の往復対が解凍の時刻を決める)。
        if !mask[1] && (n == 1 || mask[2]) {
            match lr.init1 {
                Some((r, l, m)) if n > 1 => {
                    lc.frozen[1] = true;
                    lc.r[1] = r;
                    lc.l[1] = l;
                    lc.m[1] = m;
                }
                _ => lc.base[1] = config.firing as St,
            }
        }
        // 発火状態は層を吸収する(F5)ので、即発火したセルには初期の信号を置かない
        if !mask[1] && lc.base[1] != config.firing as St {
            lc.r[1] |= lr.init_r;
            lc.l[1] |= lr.init_l;
            lc.m[1] |= lr.init_m;
            lc.t[1] = if lr.init_t { 1 } else { 0 };
        }
        lc
    }

    fn n(&self) -> usize {
        self.base.len() - 2
    }

    fn boundary(&self, c: usize) -> bool {
        c == 0 || c == self.n() + 1 || self.mask[c]
    }

    fn lane(&self, lane: Lane, c: usize) -> u64 {
        match lane {
            Lane::R => self.r[c],
            Lane::L => self.l[c],
            Lane::M => self.m[c],
        }
    }

    fn cond(&self, cd: &Cond, c: usize) -> bool {
        let at = |w: &Who| match w {
            Who::C => c,
            Who::Lft => c - 1,
            Who::Rgt => c + 1,
        };
        match cd {
            Cond::Has(w, lane, b, pos) => {
                let x = at(w);
                let has = x >= 1 && x <= self.n() && self.lane(*lane, x) & b != 0;
                has == *pos
            }
            Cond::Slow(w, ph, pos) => {
                let x = at(w);
                let t = if x >= 1 && x <= self.n() { self.t[x] } else { 0 };
                let has = match ph {
                    None => t != 0,
                    Some(k) => t & (1 << k) != 0,
                };
                has == *pos
            }
            Cond::Lb(pos) => self.boundary(c - 1) == *pos,
            Cond::Rb(pos) => self.boundary(c + 1) == *pos,
            Cond::Lf(pos) => (c > 1 && self.mask[c - 1]) == *pos,
            Cond::Rf(pos) => (c < self.n() && self.mask[c + 1]) == *pos,
            Cond::Lw(pos) => (c == 1) == *pos,
            Cond::Rw(pos) => (c == self.n()) == *pos,
            Cond::Frozen(pos) => self.frozen[c] == *pos,
            Cond::Nb(w, inner) => {
                let x = at(w);
                x >= 1 && x <= self.n() && !self.mask[x] && self.cond(inner, x)
            }
        }
    }

    // 1 ステップ進める。trace が Some なら適用した規則を記録する。
    pub fn step(&mut self, config: &Config, lr: &LayerRules, mut trace: Option<&mut Vec<String>>) {
        let n = self.n();
        let ext = config.external as St;
        let mut nb = self.base.clone();
        // 各セルの出力: (右へ動く R, とどまる R, 左へ動く L, とどまる L, M, T の追加/削除, 将軍)
        let mut r_mv = vec![0u64; n + 2];
        let mut r_hd = vec![0u64; n + 2];
        let mut l_mv = vec![0u64; n + 2];
        let mut l_hd = vec![0u64; n + 2];
        let mut m_nx = vec![0u64; n + 2];
        let mut t_add = vec![false; n + 2];
        let mut t_del = vec![false; n + 2];
        let mut gen = vec![false; n + 2];
        let mut cmd_frz = vec![false; n + 2];
        let mut cmd_thw = vec![false; n + 2];
        // このステップ開始時の凍結フラグ(ループの中で自分のフラグを書き換えるので、隣はこれで見る)
        let fr0 = self.frozen.clone();

        for c in 1..=n {
            if self.mask[c] {
                // 故障セル: R/L は写すだけ。T/M は消える。
                r_mv[c] = self.r[c];
                l_mv[c] = self.l[c];
                continue;
            }
            let (mut r, mut l, mut m) = (self.r[c], self.l[c], self.m[c]);
            let (mut rh, mut lh) = (0u64, 0u64);
            for ru in &lr.rules {
                if ru.conds.iter().all(|cd| self.cond(cd, c)) {
                    if let Some(tr) = trace.as_deref_mut() {
                        tr.push(format!("cell{}: {}", c, ru.text));
                    }
                    for a in &ru.acts {
                        match *a {
                            Act::Add(Lane::R, b) => r |= b,
                            Act::Add(Lane::L, b) => l |= b,
                            Act::Add(Lane::M, b) => m |= b,
                            Act::Del(Lane::R, b) => r &= !b,
                            Act::Del(Lane::L, b) => l &= !b,
                            Act::Del(Lane::M, b) => m &= !b,
                            Act::Hold(Lane::R, b) => rh |= b,
                            Act::Hold(Lane::L, b) => lh |= b,
                            Act::Hold(Lane::M, _) => {}
                            Act::SlowAdd => t_add[c] = true,
                            Act::SlowDel => t_del[c] = true,
                            Act::General => gen[c] = true,
                            Act::Freeze => cmd_frz[c] = true,
                            Act::Thaw => cmd_thw[c] = true,
                        }
                    }
                }
            }
            r_mv[c] = r & !rh;
            r_hd[c] = r & rh;
            l_mv[c] = l & !lh;
            l_hd[c] = l & lh;
            m_nx[c] = m;

            // 基底とセル機能(凍結/解凍)。指令はこのステップ開始時の L レーンと ctrl。
            let left = if self.mask[c - 1] { ext } else { self.base[c - 1] };
            let right = if self.mask[c + 1] { ext } else { self.base[c + 1] };
            let me = self.base[c];
            let freeze = cmd_frz[c] || self.ctrl[c] == Ctrl::Freeze || self.l[c] & lr.frz != 0;
            let thaw = cmd_thw[c] || self.ctrl[c] == Ctrl::Thaw || self.l[c] & lr.thw != 0;
            nb[c] = if freeze && thaw && !self.frozen[c] {
                // 凍結と解凍が同じステップ(凍結時間 0): 何もしない(普通に進む)
                rule(config, left, me, right)
            } else if freeze && !self.frozen[c] {
                self.frozen[c] = true;
                // 凍結波の後ろ側の隣(このステップでまだ凍結していない隣)は、自分より 1 ステップ
                // 進んでから凍結するので、今の値を保存しておく。前側の隣(もう凍結している隣)は
                // 自分より先に解凍するので保存しない(ext のまま = 解凍時に今の値を使う)。
                // 右から左への凍結波では左隣だけ、中点から両方向の波では起点の両隣を保存する。
                self.saved_left[c] = if fr0[c - 1] { ext } else { left };
                self.saved_right[c] = if fr0[c + 1] { ext } else { right };
                me
            } else if thaw && self.frozen[c] {
                self.frozen[c] = false;
                // 保存した隣(凍結波の後ろ側)は自分より 1 ステップ進んだ値を持っているので、
                // 凍結した瞬間に保存した値を使う。保存していない隣(前側、もう解凍した)は今の値。
                // 正常セルの基底が ext になることはないので、ext を「保存なし」の印に使う。
                // FSSP_LAYER_NAIVE=1: 比較実験用(保存した値を使わず、今の値で再開)
                let naive = std::env::var("FSSP_LAYER_NAIVE").is_ok();
                let lft = if !naive && self.saved_left[c] != ext { self.saved_left[c] } else { left };
                let rgt = if !naive && self.saved_right[c] != ext { self.saved_right[c] } else { right };
                // 保存した値は解凍で使い終わるので初期値(ext)に戻す(状態の一部なので、発火時にそろえる)
                self.saved_left[c] = ext;
                self.saved_right[c] = ext;
                if me == config.general as St && self.boundary(c - 1) && self.boundary(c + 1) {
                    // 長さ 1 の区間の凍結した将軍: 解凍の次のステップに発火する(n=1 の FSSP)
                    config.firing as St
                } else {
                    rule(config, lft, me, rgt)
                }
            } else if self.frozen[c] {
                me
            } else if me == config.soldier as St
                && (left == config.soldier as St || left == ext)
                && (right == config.soldier as St || right == ext)
            {
                // 静止の保存(FSSP の前提): 両隣が静止か壁の兵士は静止のまま。
                // 素の規則表は「左が壁の兵士」を想定していない(左の壁の隣は将軍だけ)
                // ので、起動前の区間 I_{i+1} の左端(左隣が故障区間)をここで守る。
                me
            } else {
                rule(config, left, me, right)
            };
            if gen[c] {
                // 長さ 1 の区間(両隣が区間の端)は FSSP の n=1 として即発火する
                // (2n−2 = 0。素の規則表は n=1 を想定していない)
                // ただし同じステップに凍結したなら、凍結した将軍になり、解凍の次のステップに発火する。
                nb[c] = if self.boundary(c - 1) && self.boundary(c + 1) && !self.frozen[c] {
                    config.firing as St
                } else {
                    config.general as St
                };
            }
        }

        // 移動
        let mut r2 = vec![0u64; n + 2];
        let mut l2 = vec![0u64; n + 2];
        let mut t2 = vec![0u8; n + 2];
        for c in 1..=n {
            r2[c] = r_hd[c] | r_mv[c - 1];
            l2[c] = l_hd[c] | l_mv[c + 1];
            if self.mask[c] {
                continue;
            }
            // 1/3 信号: 位相 0→1→2 はとどまり、位相 2 の次は右隣で位相 0
            let t = if t_del[c] { 0 } else { self.t[c] };
            t2[c] |= (t & 0b011) << 1;
            if t & 0b100 != 0 && c + 1 <= n && !self.mask[c + 1] {
                t2[c + 1] |= 1;
            }
            if t_add[c] {
                t2[c] |= 1;
            }
        }
        for c in 1..=n {
            if self.mask[c] {
                m_nx[c] = 0;
                t2[c] = 0;
            } else if nb[c] == config.firing as St {
                // 発火状態は層を吸収する(F5)。発火はセルの最終状態なので、層の信号も印も持たない。
                // 全ての正常セルが同じステップで発火するので、発火した全セルの状態がそろう。
                r2[c] = 0;
                l2[c] = 0;
                m_nx[c] = 0;
                t2[c] = 0;
            }
        }
        self.base = nb;
        self.r = r2;
        self.l = l2;
        self.m = m_nx;
        self.t = t2;
        // --inject の制御信号は左へ 1/1(故障セルも素通り)
        let mut cn = vec![Ctrl::None; n + 2];
        for c in 1..n {
            cn[c] = self.ctrl[c + 1];
        }
        self.ctrl = cn;
    }

    // 正常セルが全て発火状態か / いずれかが発火状態か
    pub fn fire_state(&self, config: &Config) -> (bool, bool) {
        let f = config.firing as St;
        let mut all = true;
        let mut any = false;
        for c in 1..=self.n() {
            if self.mask[c] {
                continue;
            }
            if self.base[c] == f {
                any = true;
            } else {
                all = false;
            }
        }
        (all, any)
    }

    // セル c の層の信号(R は X>、L は <X、1/3 は ~位相、印は !X)
    pub fn layer_text(&self, lr: &LayerRules, c: usize) -> String {
        let mut parts: Vec<String> = vec![];
        for s in lr.names_of(Lane::R, self.r[c]) {
            parts.push(format!("{}>", s));
        }
        for s in lr.names_of(Lane::L, self.l[c]) {
            parts.push(format!("<{}", s));
        }
        for k in 0..3 {
            if self.t[c] & (1 << k) != 0 {
                parts.push(format!("~{}", k));
            }
        }
        for s in lr.names_of(Lane::M, self.m[c]) {
            parts.push(format!("!{}", s));
        }
        parts.join(",")
    }

    // 1 行目: 基底(凍結は *)。2 行目: 層(R は >、L は <、T は ~位相、M は !)。
    pub fn dump(&self, config: &Config, lr: &LayerRules, t: usize) {
        let n = self.n();
        let cells: Vec<String> = (1..=n)
            .map(|c| {
                let name = if self.mask[c] { "###" } else { config.states[self.base[c] as usize].name.trim() };
                let mark = if self.frozen[c] { "*" } else { "" };
                format!("{:<6}", format!("{}{}", name, mark))
            })
            .collect();
        println!("{:>4} {}", t, cells.join("|"));
        let any = (1..=n).any(|c| self.r[c] | self.l[c] | self.m[c] != 0 || self.t[c] != 0);
        if !any {
            return;
        }
        let lay: Vec<String> = (1..=n).map(|c| format!("{:<6}", self.layer_text(lr, c))).collect();
        println!("     {}", lay.join("|"));
    }
}

// 実行。発火(全正常セルが同時に発火状態)した時刻を返す。早すぎる部分発火や
// 上限到達は Err。
pub fn run(
    config: &Config,
    lr: &LayerRules,
    n: usize,
    mask: &[bool],
    injections: &[(Ctrl, usize, usize)],
    cap: usize,
    dump: bool,
    mut trace: Option<&mut crate::Trace>,
) -> Result<usize, String> {
    let mut lc = LayerCells::new(n, mask, config, lr);
    let trace_rules = std::env::var("FSSP_LAYER_TRACE").is_ok();
    for t in 0..=cap {
        for &(kind, cell, time) in injections {
            if time == t && cell <= n {
                lc.ctrl[cell] = kind;
            }
        }
        if dump {
            lc.dump(config, lr, t);
        }
        if let Some(tr) = trace.as_deref_mut() {
            tr.push(&lc.base, Some(&lc.frozen));
            // 層の信号(故障セルは写している R/L)をビューアへ
            tr.layer.push((1..=n).map(|c| lc.layer_text(lr, c)).collect());
        }
        let (all, any) = lc.fire_state(config);
        if all {
            // 発火状態はセルの状態全体(基底、凍結、保存した左隣、層)で同一でなければならない
            let ext = config.external as St;
            for c in 1..=n {
                if !mask[c] && (lc.frozen[c] || lc.saved_left[c] != ext || lc.saved_right[c] != ext || lc.r[c] | lc.l[c] | lc.m[c] != 0 || lc.t[c] != 0) {
                    return Err(format!("non-uniform firing state at t={} (cell {})", t, c));
                }
            }
            return Ok(t);
        }
        if any {
            return Err(format!("partial firing at t={}", t));
        }
        let mut tr: Vec<String> = vec![];
        lc.step(config, lr, if trace_rules { Some(&mut tr) } else { None });
        for s in tr {
            println!("     rule@{}: {}", t, s);
        }
    }
    Err(format!("not fired by t={}", cap))
}

// Lemma 1 の検証: 故障なしで、時刻 t1 に右端へ凍結、t1+dt に右端へ解凍を与え、
// 全行が遅延した素の実行と一致するかを調べる。セル c は g_c = t1+(n−c) で凍結する:
//   t <= g_c          : golden[t][c]
//   g_c < t <= g_c+dt : golden[g_c][c](保持)
//   t > g_c+dt        : golden[t−dt][c]
// 一致して 2n−2+dt で発火すれば Ok(発火時刻)。
pub fn lemma1(config: &Config, n: usize, t1: usize, dt: usize) -> Result<usize, String> {
    let lr = LayerRules::empty();
    let mask = vec![false; n + 2];
    let mut golden: Vec<Vec<St>> = vec![];
    let mut g = LayerCells::new(n, &mask, config, &lr);
    loop {
        golden.push(g.base.clone());
        if g.fire_state(config).0 || golden.len() > 4 * n + 8 {
            break;
        }
        g.step(config, &lr, None);
    }
    let gfire = golden.len() - 1;
    let inj = [(Ctrl::Freeze, n, t1), (Ctrl::Thaw, n, t1 + dt)];
    let mut lc = LayerCells::new(n, &mask, config, &lr);
    let expect_fire = gfire + dt;
    for t in 0..=expect_fire {
        for &(kind, cell, time) in &inj {
            if time == t {
                lc.ctrl[cell] = kind;
            }
        }
        for c in 1..=n {
            let gc = t1 + (n - c);
            let want = if t <= gc {
                golden[t.min(gfire)][c]
            } else if t <= gc + dt {
                golden[gc.min(gfire)][c]
            } else {
                golden[(t - dt).min(gfire)][c]
            };
            if lc.base[c] != want {
                return Err(format!(
                    "t={} cell{}: got {} want {}",
                    t,
                    c,
                    config.states[lc.base[c] as usize].name.trim(),
                    config.states[want as usize].name.trim()
                ));
            }
        }
        let (all, any) = lc.fire_state(config);
        if all {
            return if t == expect_fire { Ok(t) } else { Err(format!("fired at t={} (want {})", t, expect_fire)) };
        }
        if any {
            return Err(format!("partial firing at t={}", t));
        }
        lc.step(config, &lr, None);
    }
    Err(format!("not fired by t={}", expect_fire))
}

// ── 一括スイープ(--layer-sweep p nmax)─────────────────────────────
// 故障区間 p 個の全配置(n_i > m_i >= 1(i <= p)、n_{p+1} >= 1、A3 の条件
// n_i + m_i >= p − i、全長 n <= nmax)を、プロセス内で並列に実行し、全正常セルが
// 2n−2+p で同時に発火するかを調べる。注入は使わない。
pub fn sweep(config: &Config, lr: &LayerRules, p: usize, nmax: usize) -> (usize, Vec<String>) {
    use rayon::prelude::*;
    // 配置を列挙: (n_1, m_1, ..., n_p, m_p, n_{p+1})
    let mut layouts: Vec<Vec<usize>> = vec![];
    fn rec(p: usize, i: usize, used: usize, nmax: usize, cur: &mut Vec<usize>, out: &mut Vec<Vec<usize>>) {
        if i == p {
            for last in 1..=(nmax.saturating_sub(used)) {
                cur.push(last);
                out.push(cur.clone());
                cur.pop();
            }
            return;
        }
        // i は 0 始まり(論文の i+1)。残りの区間に最低限要る長さ: 各 (2+1) と最後の 1
        let rest_min = 3 * (p - i - 1) + 1;
        for n in 2..=nmax {
            for m in 1..n {
                if used + n + m + rest_min > nmax {
                    break;
                }
                if n + m < p - (i + 1) {
                    continue;
                }
                cur.push(n);
                cur.push(m);
                rec(p, i + 1, used + n + m, nmax, cur, out);
                cur.pop();
                cur.pop();
            }
        }
    }
    rec(p, 0, 0, nmax, &mut vec![], &mut layouts);
    let results: Vec<Option<String>> = layouts
        .par_iter()
        .map(|lay| {
            let n: usize = lay.iter().sum();
            let mut mask = vec![false; n + 2];
            let mut pos = 0;
            for (k, &len) in lay.iter().enumerate() {
                if k % 2 == 1 {
                    for c in pos + 1..=pos + len {
                        mask[c] = true;
                    }
                }
                pos += len;
            }
            let want = 2 * n - 2 + p;
            match run(config, lr, n, &mask, &[], want + 2, false, None) {
                Ok(t) if t == want => None,
                Ok(t) => Some(format!("{:?}: fired at t={} (want {})", lay, t, want)),
                Err(e) => Some(format!("{:?}: {} (want {})", lay, e, want)),
            }
        })
        .collect();
    let fails: Vec<String> = results.into_iter().flatten().collect();
    (layouts.len(), fails)
}

// ── ランダム配置(--layer-random pmin,pmax,count,nmax,seed)──────────────
// p を pmin..=pmax から選び、A3 の条件(n_i > m_i >= 1、n_i + m_i >= p − i、
// n_{p+1} >= 1)を満たす配置を全長 nmax 以下で count 個作って調べる(高い p の
// 境界条件配置は全数列挙では届かないため)。
pub fn random(config: &Config, lr: &LayerRules, pmin: usize, pmax: usize, count: usize, nmax: usize, seed: u64) -> (usize, Vec<String>) {
    use rayon::prelude::*;
    let mut st = seed.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
    let mut rnd = |k: usize| -> usize {
        st = st.wrapping_mul(6364136223846793005).wrapping_add(1442695040888963407);
        ((st >> 33) as usize) % k.max(1)
    };
    let mut layouts: Vec<Vec<usize>> = vec![];
    let mut tries = 0;
    while layouts.len() < count && tries < count * 100 {
        tries += 1;
        let p = pmin + rnd(pmax - pmin + 1);
        let mut lay = vec![];
        let mut total = 0;
        for i in 1..=p {
            // 小さめの値を出やすく(境界条件の配置を多く): 1..=8 と広い範囲を半々
            let m = 1 + if rnd(2) == 0 { rnd(4) } else { rnd(nmax / (2 * p + 2) + 1) };
            let lo = (m + 1).max((p - i).saturating_sub(m));
            let n = lo + if rnd(2) == 0 { rnd(3) } else { rnd(nmax / (2 * p + 2) + 1) };
            lay.push(n);
            lay.push(m);
            total += n + m;
        }
        let last = 1 + if rnd(2) == 0 { rnd(3) } else { rnd(nmax / (p + 1) + 1) };
        lay.push(last);
        total += last;
        if total <= nmax {
            layouts.push(lay);
        }
    }
    let fails: Vec<String> = layouts
        .par_iter()
        .filter_map(|lay| {
            let n: usize = lay.iter().sum();
            let p = lay.len() / 2;
            let mut mask = vec![false; n + 2];
            let mut pos = 0;
            for (k, &len) in lay.iter().enumerate() {
                if k % 2 == 1 {
                    for c in pos + 1..=pos + len {
                        mask[c] = true;
                    }
                }
                pos += len;
            }
            let want = 2 * n - 2 + p;
            match run(config, lr, n, &mask, &[], want + 2, false, None) {
                Ok(t) if t == want => None,
                Ok(t) => Some(format!("{:?}: fired at t={} (want {})", lay, t, want)),
                Err(e) => Some(format!("{:?}: {} (want {})", lay, e, want)),
            }
        })
        .collect();
    (layouts.len(), fails)
}

// ── A_2(卒論の条件緩和アルゴリズム)の p=1 全配置(--layer-a2 nmax)──────────
// n_1 >= 2、m_1 >= 1、n_2 >= 1、全長 n <= nmax の全配置を走らせ、
// (n_1, m_1, n_2, 結果) を返す。目標の時刻は 2n−2(判定は呼び出し側)。
// n_1 = 1 は I_1 が即発火する(セル機能 4)ので対象外。
pub fn sweep_a2(config: &Config, lr: &LayerRules, nmax: usize) -> Vec<(usize, usize, usize, Result<usize, String>)> {
    use rayon::prelude::*;
    let mut lays = vec![];
    for n1 in 2..nmax {
        for m1 in 1..nmax {
            for n2 in 1..nmax {
                if n1 + m1 + n2 <= nmax {
                    lays.push((n1, m1, n2));
                }
            }
        }
    }
    lays.par_iter()
        .map(|&(n1, m1, n2)| {
            let n = n1 + m1 + n2;
            let mut mask = vec![false; n + 2];
            for c in n1 + 1..=n1 + m1 {
                mask[c] = true;
            }
            (n1, m1, n2, run(config, lr, n, &mask, &[], 2 * n + 2, false, None))
        })
        .collect()
}

// ── A_2 の一般の p(--layer-a2p p,nmax[,csv])──────────────────────────
// n_i >= 2(i <= p)、m_i >= 1、n_{p+1} >= 1、全長 n <= nmax の全配置を走らせ、
// (配置, 結果) を返す。目標の時刻は 2n−2(判定は呼び出し側)。
pub fn sweep_a2p(config: &Config, lr: &LayerRules, p: usize, nmax: usize) -> Vec<(Vec<usize>, Result<usize, String>)> {
    use rayon::prelude::*;
    let mut layouts: Vec<Vec<usize>> = vec![];
    fn rec(p: usize, i: usize, used: usize, nmax: usize, cur: &mut Vec<usize>, out: &mut Vec<Vec<usize>>) {
        if i == p {
            for last in 1..=(nmax.saturating_sub(used)) {
                cur.push(last);
                out.push(cur.clone());
                cur.pop();
            }
            return;
        }
        let nmin: usize = std::env::var("FSSP_NMIN").ok().and_then(|v| v.parse().ok()).unwrap_or(2);
        let rest_min = (nmin + 1) * (p - i - 1) + 1;
        for n in nmin..=nmax {
            for m in 1..=nmax {
                if used + n + m + rest_min > nmax {
                    break;
                }
                cur.push(n);
                cur.push(m);
                rec(p, i + 1, used + n + m, nmax, cur, out);
                cur.pop();
                cur.pop();
            }
        }
    }
    rec(p, 0, 0, nmax, &mut vec![], &mut layouts);
    layouts
        .into_par_iter()
        .map(|lay| {
            let n: usize = lay.iter().sum();
            let mut mask = vec![false; n + 2];
            let mut pos = 0;
            for (k, &len) in lay.iter().enumerate() {
                if k % 2 == 1 {
                    for c in pos + 1..=pos + len {
                        mask[c] = true;
                    }
                }
                pos += len;
            }
            let r = run(config, lr, n, &mask, &[], 2 * n + 2, false, None);
            (lay, r)
        })
        .collect()
}

//! 半直線の germ（反斜線 t+i <= M のセルで使われる近傍への制限）を列挙する。
//! 論文 arXiv:2611.11080 の命題 6.4 の手順の再実装。
//!
//! 条件（最小時間解なら必ず満たす）:
//!   - 半直線は F を出さない（式 (2)）
//!   - 先頭セル C(t, t+1) は Q でない（Lemma 2.4）
//!   - PUMP(n, n') for 4 <= n < n' <= (M+2)/2（Lemma 3.3）
//!   - 複雑度（LLL 以外の近傍の数）<= cmax
//! 対称性: セルの順序（反斜線順、同じ反斜線では時刻順）で A が B より先に現れる。
//!
//! 使い方: germs --cmax 14 [--M 78] [--out germs.txt]
//! 出力: 1行1germ、"key=val" をカンマ区切り（key は "#GQ" など）。
use std::io::Write;
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const A: u8 = 2;
const B: u8 = 3;
const BD: u8 = 4;
const NAMES: [char; 5] = ['Q', 'G', 'A', 'B', 'F'];

#[inline]
fn key(l: u8, c: u8, r: u8) -> usize {
    ((l as usize) * 4 + c as usize) * 5 + r as usize
}

fn key_name(k: usize) -> String {
    let (l, c, r) = (k / 20, (k / 5) % 4, k % 5);
    let m = |x: usize| if x == 4 { '#' } else { NAMES[x] };
    format!("{}{}{}", m(l), NAMES[c], m(r))
}

struct S {
    m: usize,
    cmax: usize,
    w: usize,               // 格子の幅
    cell: Vec<u8>,          // cell[t*w + i]
    order: Vec<(usize, usize, bool)>, // (t, i, 反斜線の最後のセルか)
    rule: [i8; 100],
    c: usize,
    assigned: Vec<usize>,
    nodes: u64,
    germs: Vec<Vec<(usize, u8)>>,
    pump_at: Vec<Vec<usize>>, // 反斜線 s を終えたら検査する n' の一覧
    no_b: bool,             // 半直線で B を出さない
}

impl S {
    #[inline]
    fn get(&self, t: usize, i: usize) -> u8 {
        if i == 0 {
            BD
        } else if t + 1 < i {
            Q
        } else {
            self.cell[t * self.w + i]
        }
    }

    /// 入力語 J_n(κ) の下側・上側セル
    fn lower(&self, n: usize, k: usize) -> u8 {
        if n + k < 3 {
            Q
        } else {
            self.get(n + k - 3, n - k)
        }
    }
    fn upper(&self, n: usize, k: usize) -> u8 {
        self.get(n + k - 2, n - k)
    }

    /// PUMP(n, n'): J_n と J_n' が cone_n(n-1, 0) 上で異なる
    fn pump(&self, n: usize, n2: usize) -> bool {
        if self.upper(n, 0) != self.upper(n2, 0) {
            return true;
        }
        for k in 1..=n / 2 {
            if self.lower(n, k) != self.lower(n2, k) || self.upper(n, k) != self.upper(n2, k) {
                return true;
            }
        }
        if n % 2 == 1 {
            let k = (n + 1) / 2;
            if self.lower(n, k) != self.lower(n2, k) {
                return true;
            }
        }
        false
    }

    fn dfs(&mut self, mut pos: usize) {
        self.nodes += 1;
        while pos < self.order.len() {
            let (t, i, last) = self.order[pos];
            let kk = key(self.get(t - 1, i - 1), self.get(t - 1, i), self.get(t - 1, i + 1));
            let v = self.rule[kk];
            if v < 0 {
                // 新しい近傍: 値を場合分け
                if self.c >= self.cmax {
                    return;
                }
                let used_a = self.assigned.iter().any(|&k| self.rule[k] as u8 == A || self.rule[k] as u8 == B);
                let vals: &[u8] = if used_a && !self.no_b { &[Q, G, A, B] } else { &[Q, G, A] };
                for &v in vals {
                    if i == t + 1 && v == Q {
                        continue; // 先頭セルは Q でない
                    }
                    self.rule[kk] = v as i8;
                    self.c += 1;
                    self.assigned.push(kk);
                    self.dfs(pos);
                    self.assigned.pop();
                    self.c -= 1;
                }
                self.rule[kk] = -1;
                return;
            }
            let v = v as u8;
            if i == t + 1 && v == Q {
                return;
            }
            self.cell[t * self.w + i] = v;
            if last {
                let s = t + i;
                for &n2 in &self.pump_at[s] {
                    for n in 4..n2 {
                        if !self.pump(n, n2) {
                            return;
                        }
                    }
                }
            }
            pos += 1;
        }
        let g: Vec<(usize, u8)> = self.assigned.iter().map(|&k| (k, self.rule[k] as u8)).collect();
        self.germs.push(g);
    }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let get = |name: &str, def: &str| -> String {
        args.iter().position(|a| a == name).map(|i| args[i + 1].clone()).unwrap_or(def.to_string())
    };
    let cmax: usize = get("--cmax", "14").parse().unwrap();
    let m: usize = get("--M", "78").parse().unwrap();
    let out = get("--out", "");
    let w = m + 3;
    let mut order = vec![];
    for s in 2..=m {
        let mut cells = vec![];
        for t in 1..s {
            let i = s - t;
            if t + 1 >= i {
                cells.push((t, i));
            }
        }
        let nc = cells.len();
        for (j, (t, i)) in cells.into_iter().enumerate() {
            order.push((t, i, j + 1 == nc));
        }
    }
    // n' の入力語（反斜線 2n'-3, 2n'-2）が揃うのは反斜線 2n'-2 を終えたとき
    let mut pump_at = vec![vec![]; m + 1];
    for n2 in 5..=(m + 2) / 2 {
        pump_at[2 * n2 - 2].push(n2);
    }
    let mut cell = vec![Q; (m + 2) * w];
    cell[w] = 0; // 未使用
    // t = 0 の行
    cell[0 * w + 1] = G;
    let mut rule = [-1i8; 100];
    rule[key(Q, Q, Q)] = Q as i8;
    let no_b = args.iter().any(|a| a == "--noB");
    let mut s = S { m, cmax, w, cell, order, rule, c: 0, assigned: vec![], nodes: 0, germs: vec![], pump_at, no_b };
    let st = Instant::now();
    s.dfs(0);
    println!(
        "M={} cmax={}: germ {} 個、探索ノード {}、{:.1} 秒",
        s.m,
        s.cmax,
        s.germs.len(),
        s.nodes,
        st.elapsed().as_secs_f64()
    );
    let mut hist = std::collections::BTreeMap::new();
    for g in &s.germs {
        *hist.entry(g.len()).or_insert(0) += 1;
    }
    println!("複雑度ごとの個数: {:?}", hist);
    if !out.is_empty() {
        let mut f = std::io::BufWriter::new(std::fs::File::create(&out).unwrap());
        for g in &s.germs {
            let line: Vec<String> = g.iter().map(|&(k, v)| format!("{}={}", key_name(k), NAMES[v as usize])).collect();
            writeln!(f, "{}", line.join(",")).unwrap();
        }
    }
}

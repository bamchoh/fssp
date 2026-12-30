//! germ の「閉包」で反証する。
//!
//! germ（近傍→値の部分表）だけで半直線をシミュレートし、新しい近傍が現れる直前の反斜線 X まで進める。
//! その範囲は germ を含むすべてのルールで共通なので、次のどれかが起きれば germ を含むルールは解でない:
//!   (a) F が出る（式 (2)）
//!   (b) 先頭セル C(t,t+1) が Q（Lemma 2.4）
//!   (c) PUMP(n,n') が破れる（Lemma 3.3、4 <= n < n' <= --pumpmax、2n'-2 <= X）
//!   (d) 左端の補題（Lemma 4.1）: 長さ n の入力反斜線 t+i=2n-2（y∈[s,Y]）と t+i=2n-3（y∈[s,Y-1]）が
//!       ℓ周期で Y-s > (k-1)^(2s)·ℓ, Y <= n-s（2n-2 <= X）
//!
//! 使い方: closure --germs surv.txt [--X 3300] [--pumpmax 300] [--out surv2.txt] [--rule rule.json]
//!   --rule を渡すと、そのルール（JSON）の germ 複雑度 c78 を表示する。
use std::io::Write;

const Q: u8 = 0;
const G: u8 = 1;
const F: u8 = 4;
const BD: u8 = 4;
const K: u64 = 5;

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

fn parse_germ(line: &str) -> [i8; 100] {
    let mut r = [-1i8; 100];
    r[key(Q, Q, Q)] = Q as i8;
    for item in line.trim().split(',') {
        let b: Vec<char> = item.chars().collect();
        r[key(idx(b[0]), idx(b[1]), idx(b[2]))] = idx(b[4]) as i8;
    }
    r
}

struct Half {
    w: usize,
    cell: Vec<u8>,
}

impl Half {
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
}

enum Outcome {
    Refuted(String),
    Reached(usize),
}

/// 半直線を反斜線 xmax まで（新しい近傍が出たらその手前まで）計算する
fn simulate(rule: &[i8; 100], xmax: usize) -> (Half, Outcome) {
    let w = xmax + 3;
    let mut h = Half { w, cell: vec![Q; (xmax + 2) * w] };
    h.cell[1] = G;
    for s in 2..=xmax {
        for t in 1..s {
            let i = s - t;
            if t + 1 < i {
                continue;
            }
            let kk = key(h.get(t - 1, i - 1), h.get(t - 1, i), h.get(t - 1, i + 1));
            let v = rule[kk];
            if v < 0 {
                return (h, Outcome::Reached(s - 1));
            }
            let v = v as u8;
            if v == F {
                return (h, Outcome::Refuted(format!("F が出る (t={t}, i={i})")));
            }
            if i == t + 1 && v == Q {
                return (h, Outcome::Refuted(format!("先頭セルが Q (t={t})")));
            }
            h.cell[t * w + i] = v;
        }
    }
    (h, Outcome::Reached(xmax))
}

fn pump_ok(h: &Half, n: usize, n2: usize) -> bool {
    let lower = |n: usize, k: usize| if n + k < 3 { Q } else { h.get(n + k - 3, n - k) };
    let upper = |n: usize, k: usize| h.get(n + k - 2, n - k);
    if upper(n, 0) != upper(n2, 0) {
        return true;
    }
    for k in 1..=n / 2 {
        if lower(n, k) != lower(n2, k) || upper(n, k) != upper(n2, k) {
            return true;
        }
    }
    if n % 2 == 1 && lower(n, (n + 1) / 2) != lower(n2, (n + 1) / 2) {
        return true;
    }
    false
}

/// Lemma 4.1 が長さ n に適用できるか
fn left_border(h: &Half, n: usize) -> Option<(usize, usize, usize)> {
    let up = |y: usize| h.get(2 * n - 2 - y, y);
    let lo = |y: usize| h.get(2 * n - 3 - y, y);
    for s in 1..=3usize {
        let bound = (K - 1).pow(2 * s as u32) as usize;
        if s + bound + 1 > n - s {
            break;
        }
        for l in 1..=24usize {
            if s + bound * l + 1 > n - s {
                break;
            }
            // up が [s,Y] で、lo が [s,Y-1] で ℓ周期になる最大の Y
            let mut y = s;
            loop {
                let ny = y + 1;
                if ny > n - s {
                    break;
                }
                if ny >= s + l && up(ny) != up(ny - l) {
                    break;
                }
                // lo は [s, ny-1]
                let ly = ny - 1;
                if ly >= s + l && lo(ly) != lo(ly - l) {
                    break;
                }
                y = ny;
            }
            if y - s > bound * l {
                return Some((s, l, y));
            }
        }
    }
    None
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let get = |name: &str, def: &str| -> String {
        args.iter().position(|a| a == name).map(|i| args[i + 1].clone()).unwrap_or(def.to_string())
    };
    let xmax: usize = get("--X", "3300").parse().unwrap();
    let pumpmax: usize = get("--pumpmax", "300").parse().unwrap();
    let rulef = get("--rule", "");
    if !rulef.is_empty() {
        // ルール JSON の germ 複雑度 c78
        let s = std::fs::read_to_string(&rulef).unwrap();
        let body: Vec<char> = s[s.find("\"rules\"").unwrap()..].chars().collect();
        let mut r = [-1i8; 100];
        let mut i = 0;
        while i + 4 < body.len() {
            if body[i] == '"' && body[i + 4] == '"' && "QGAB#".contains(body[i + 1]) && "QGAB".contains(body[i + 2]) && "QGAB#".contains(body[i + 3]) {
                let mut j = i + 5;
                while body[j] != '"' {
                    j += 1;
                }
                r[key(idx(body[i + 1]), idx(body[i + 2]), idx(body[i + 3]))] = idx(body[j + 1]) as i8;
                i = j + 3;
                continue;
            }
            i += 1;
        }
        let (h, out) = simulate(&r, 78);
        let mut used = std::collections::BTreeSet::new();
        for s in 2..=78usize {
            for t in 1..s {
                let i = s - t;
                if t + 1 < i {
                    continue;
                }
                let kk = key(h.get(t - 1, i - 1), h.get(t - 1, i), h.get(t - 1, i + 1));
                if r[kk] < 0 {
                    break;
                }
                if kk != key(Q, Q, Q) {
                    used.insert(kk);
                }
            }
        }
        match out {
            Outcome::Reached(x) => println!("{rulef}: 半直線は反斜線 {x} まで定義、c78 = {}", used.len()),
            Outcome::Refuted(m) => println!("{rulef}: {m}、c78(途中まで) = {}", used.len()),
        }
        return;
    }
    let germs = get("--germs", "");
    let out = get("--out", "");
    let lines: Vec<String> = std::fs::read_to_string(&germs).unwrap().lines().filter(|l| !l.trim().is_empty()).map(String::from).collect();
    let mut surv = vec![];
    let mut count = std::collections::BTreeMap::<String, usize>::new();
    for line in &lines {
        let r = parse_germ(line);
        let (h, o) = simulate(&r, xmax);
        let x = match o {
            Outcome::Refuted(m) => {
                *count.entry("F または先頭 Q".into()).or_default() += 1;
                let _ = m;
                continue;
            }
            Outcome::Reached(x) => x,
        };
        let nmax = (x + 2) / 2; // 2n-2 <= x
        let mut why = None;
        'p: for n2 in 5..=nmax.min(pumpmax) {
            for n in 4..n2 {
                if !pump_ok(&h, n, n2) {
                    why = Some(format!("PUMP({n},{n2})"));
                    break 'p;
                }
            }
        }
        if why.is_none() {
            for n in 4..=nmax {
                if let Some((s, l, y)) = left_border(&h, n) {
                    why = Some(format!("左端 n={n} s={s} ℓ={l} Y={y}"));
                    break;
                }
            }
        }
        match why {
            Some(w) => {
                let tag = if w.starts_with("PUMP") { "PUMP" } else { "左端の補題" };
                *count.entry(tag.into()).or_default() += 1;
            }
            None => {
                *count.entry(format!("残り(X={})", if x >= xmax { "上限".to_string() } else { "途中".to_string() })).or_default() += 1;
                surv.push(line.clone());
            }
        }
    }
    println!("{germs}: {} 個 → {:?}", lines.len(), count);
    if !out.is_empty() {
        let mut f = std::fs::File::create(&out).unwrap();
        for l in &surv {
            writeln!(f, "{l}").unwrap();
        }
    }
}

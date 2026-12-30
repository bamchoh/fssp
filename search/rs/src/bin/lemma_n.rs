//! 左端の補題（Giam 2026, Lemma 4.1）を、長いライン n に対して検査する。
//!
//! germ だけで半直線を 1 行ずつ計算し（メモリは O(n)）、長さ n の入力反斜線
//!   up(y) = C(2n-2-y, y)（1 <= y <= n-1）、lo(y) = C(2n-3-y, y)
//! を記録する。up が [s, Y]、lo が [s, Y-1] で ℓ 周期で、Y <= n-s、Y-s > (k-1)^(2s)·ℓ なら、
//! germ を含むルールは長さ n を最小時間で同期できない。
//!
//! 使い方: lemma_n --germs ファイル --index 行番号(0始まり) --n 長さ [--smax 5] [--lmax 64]
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const F: u8 = 4;
const BD: u8 = 4;
const UNDEF: u8 = 255;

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

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let get = |name: &str, def: &str| -> String {
        args.iter().position(|a| a == name).map(|i| args[i + 1].clone()).unwrap_or(def.to_string())
    };
    let germs = get("--germs", "");
    let index: usize = get("--index", "0").parse().unwrap();
    let n: usize = get("--n", "1000").parse().unwrap();
    let smax: usize = get("--smax", "5").parse().unwrap();
    let lmax: usize = get("--lmax", "64").parse().unwrap();
    let lines: Vec<String> = std::fs::read_to_string(&germs).unwrap().lines().filter(|x| !x.trim().is_empty()).map(String::from).collect();
    let mut rule = [UNDEF; 100];
    rule[key(Q, Q, Q)] = Q;
    for item in lines[index].trim().split(',') {
        let b: Vec<char> = item.chars().collect();
        rule[key(idx(b[0]), idx(b[1]), idx(b[2]))] = idx(b[4]);
    }
    let st = Instant::now();
    let tmax = 2 * n - 2;
    // prev[i], cur[i]: i = 0 は境界、1.. がセル。必要な幅は min(t+1, 2n-2-t)
    let mut prev = vec![Q; n + 3];
    let mut cur = vec![Q; n + 3];
    prev[0] = BD;
    cur[0] = BD;
    prev[1] = G;
    let mut up = vec![UNDEF; n + 1];
    let mut lo = vec![UNDEF; n + 1];
    // t = 0 の記録
    let rec = |t: usize, row: &Vec<u8>, up: &mut Vec<u8>, lo: &mut Vec<u8>| {
        // up(y): t = 2n-2-y → y = 2n-2-t、lo(y): y = 2n-3-t
        if 2 * n - 2 >= t {
            let y = 2 * n - 2 - t;
            if y >= 1 && y <= n - 1 {
                up[y] = if t + 1 < y { Q } else { row[y] };
            }
        }
        if 2 * n - 3 >= t {
            let y = 2 * n - 3 - t;
            if y >= 1 && y <= n - 1 {
                lo[y] = if t + 1 < y { Q } else { row[y] };
            }
        }
    };
    rec(0, &prev, &mut up, &mut lo);
    for t in 1..=tmax {
        let w = (t + 1).min(tmax - t).max(1);
        // 前の行で光円錐の外（i > t）は Q
        if t + 1 <= n + 1 {
            prev[t + 1] = Q;
            if t + 2 <= n + 2 {
                prev[t + 2] = Q;
            }
        }
        for i in 1..=w.min(n) {
            let v = rule[key(prev[i - 1], prev[i], prev[i + 1])];
            if v == UNDEF {
                println!("germ {index}: 時刻 {t}、セル {i} で germ にない近傍に出会った（判定できない）");
                return;
            }
            if v == F {
                println!("germ {index}: 半直線で F が出た（時刻 {t}、セル {i}）→ 反証");
                return;
            }
            cur[i] = v;
        }
        rec(t, &cur, &mut up, &mut lo);
        std::mem::swap(&mut prev, &mut cur);
        prev[0] = BD;
    }
    let sim = st.elapsed().as_secs_f64();
    let k1: u128 = 4; // k - 1
    let mut best: Option<(usize, usize, usize)> = None;
    for s in 1..=smax {
        let bound = k1.pow(2 * s as u32);
        for l in 1..=lmax {
            let need = bound * l as u128;
            if need + s as u128 + 1 > (n - s) as u128 {
                break;
            }
            let mut y = s;
            loop {
                let ny = y + 1;
                if ny > n - s {
                    break;
                }
                if ny >= s + l && up[ny] != up[ny - l] {
                    break;
                }
                let ly = ny - 1;
                if ly >= s + l && lo[ly] != lo[ly - l] {
                    break;
                }
                y = ny;
            }
            if (y - s) as u128 > need {
                best = Some((s, l, y));
                break;
            }
        }
        if best.is_some() {
            break;
        }
    }
    match best {
        Some((s, l, y)) => println!(
            "germ {index}: 反証。長さ n={n} で s={s}、ℓ={l}、Y={y}、Y-s={} > {}（計算 {sim:.1}秒）",
            y - s,
            k1.pow(2 * s as u32) * l as u128
        ),
        None => println!("germ {index}: n={n} では補題を適用できない（s<={smax}、ℓ<={lmax}。計算 {sim:.1}秒）"),
    }
}

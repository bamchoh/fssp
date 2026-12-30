//! 5状態 最小時間FSSP: 「解がある側」の探索（CPU 版）。
//!
//! 種ルールから k 個の遷移を変えたルールをすべて試し、
//! 長さ 2..m を時刻 2n-2 で同期する最大の m を調べる。m >= --save のルールは JSON で保存する。
//!
//! 状態: Q=0 G=1 A=2 B=3 F=4。近傍キーでは境界 # も 4 で表す。
//! 近傍インデックス = (l*4 + c)*5 + r（l,r ∈ 0..=4, c ∈ 0..=3）で 100 通り（#c# の4つは未使用）。
//!
//! 使い方: fssp --seed ../../rule.txt --k 2 [--maxn 40] [--save 17] [--threads 16] [--out ../logs/nb]
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const F: u8 = 4;
const BD: u8 = 4;
const NAMES: [char; 5] = ['Q', 'G', 'A', 'B', 'F'];

#[inline]
fn key(l: u8, c: u8, r: u8) -> usize {
    ((l as usize) * 4 + c as usize) * 5 + r as usize
}

/// 長さ n が時刻 2n-2 で同期するか（それ以前に F が出たら失敗）。
#[inline]
fn sync(rule: &[u8; 100], n: usize, b1: &mut [u8], b2: &mut [u8]) -> bool {
    let (mut c, mut x) = (b1, b2);
    c[0] = BD;
    c[n + 1] = BD;
    x[0] = BD;
    x[n + 1] = BD;
    c[1] = G;
    for i in 2..=n {
        c[i] = Q;
    }
    let t_end = 2 * n - 2;
    for t in 1..=t_end {
        let fin = t == t_end;
        // 光円錐: t < i-1 のセルは Q のまま
        let hi = (t + 1).min(n);
        for i in 1..=hi {
            let v = rule[key(c[i - 1], c[i], c[i + 1])];
            if (v == F) != fin {
                return false;
            }
            x[i] = v;
        }
        for i in hi + 1..=n {
            x[i] = Q;
        }
        std::mem::swap(&mut c, &mut x);
    }
    true
}

/// 2..m をすべて同期する最大の m（n=2 で失敗なら 1）。
fn reach(rule: &[u8; 100], max_n: usize, b1: &mut [u8], b2: &mut [u8]) -> usize {
    for n in 2..=max_n {
        if !sync(rule, n, b1, b2) {
            return n - 1;
        }
    }
    max_n
}

/// sync と同じだが、失敗するまでに使った近傍をビットマスクで返す。
fn sync_used(rule: &[u8; 100], n: usize, b1: &mut [u8], b2: &mut [u8]) -> (bool, u128) {
    let (mut c, mut x) = (b1, b2);
    c[0] = BD;
    c[n + 1] = BD;
    x[0] = BD;
    x[n + 1] = BD;
    c[1] = G;
    for i in 2..=n {
        c[i] = Q;
    }
    let mut used: u128 = 0;
    let t_end = 2 * n - 2;
    for t in 1..=t_end {
        let fin = t == t_end;
        let hi = (t + 1).min(n);
        for i in 1..=hi {
            let kk = key(c[i - 1], c[i], c[i + 1]);
            used |= 1u128 << kk;
            let v = rule[kk];
            if (v == F) != fin {
                return (false, used);
            }
            x[i] = v;
        }
        for i in hi + 1..=n {
            x[i] = Q;
        }
        std::mem::swap(&mut c, &mut x);
    }
    (true, used)
}

/// 誘導探索: 最初に失敗したライン n0 で使われた近傍だけを変える（漏れなし）。
/// 目標 2..target を同期するルールが種から距離 k 以内にあれば必ず見つかる。
struct Guided<'a> {
    target: usize,
    nodes: AtomicU64,
    found: &'a Mutex<Vec<(usize, [u8; 100])>>,
    max_n: usize,
}

fn guided(g: &Guided, rule: &mut [u8; 100], frozen: u128, depth: usize, b1: &mut [u8], b2: &mut [u8]) {
    g.nodes.fetch_add(1, Ordering::Relaxed);
    let mut n0 = 0;
    let mut used = 0u128;
    for n in 2..=g.target {
        let (ok, u) = sync_used(rule, n, b1, b2);
        if !ok {
            n0 = n;
            used = u;
            break;
        }
    }
    if n0 == 0 {
        let m = reach(rule, g.max_n, b1, b2);
        g.found.lock().unwrap().push((m, *rule));
        return;
    }
    if depth == 0 {
        return;
    }
    let cand = used & !frozen;
    for kk in 0..100 {
        if cand >> kk & 1 == 0 {
            continue;
        }
        let old = rule[kk];
        for v in 0..5u8 {
            if v == old {
                continue;
            }
            rule[kk] = v;
            guided(g, rule, frozen | 1u128 << kk, depth - 1, b1, b2);
        }
        rule[kk] = old;
    }
}

fn run_guided(base: [u8; 100], k: usize, target: usize, max_n: usize, threads: usize, out: &str) {
    let found = Mutex::new(Vec::new());
    let g = Guided { target, nodes: AtomicU64::new(0), found: &found, max_n };
    let fixed = 1u128 << key(Q, Q, Q) | 1u128 << key(Q, Q, BD);
    // 第1段の枝をスレッドに配る
    let mut b1 = vec![0u8; max_n + 2];
    let mut b2 = vec![0u8; max_n + 2];
    let mut first: Vec<(usize, u8)> = vec![];
    let mut n0 = 0;
    for n in 2..=target {
        let (ok, u) = sync_used(&base, n, &mut b1, &mut b2);
        if !ok {
            n0 = n;
            for kk in 0..100 {
                if (u & !fixed) >> kk & 1 == 1 {
                    for v in 0..5u8 {
                        if v != base[kk] {
                            first.push((kk, v));
                        }
                    }
                }
            }
            break;
        }
    }
    println!("種で最初に失敗する長さ n0={n0}、第1段の枝 {} 本", first.len());
    let st = Instant::now();
    let next = AtomicU64::new(0);
    std::thread::scope(|s| {
        for _ in 0..threads {
            let (g, first, next) = (&g, &first, &next);
            s.spawn(move || {
                let mut b1 = vec![0u8; max_n + 2];
                let mut b2 = vec![0u8; max_n + 2];
                loop {
                    let j = next.fetch_add(1, Ordering::Relaxed) as usize;
                    if j >= first.len() {
                        break;
                    }
                    let (kk, v) = first[j];
                    let mut rule = base;
                    rule[kk] = v;
                    guided(g, &mut rule, fixed | 1u128 << kk, k.saturating_sub(1), &mut b1, &mut b2);
                }
            });
        }
    });
    let mut sv = found.lock().unwrap().clone();
    sv.sort_by(|a, b| b.0.cmp(&a.0));
    sv.dedup();
    println!(
        "k<={k}: 探索ノード {} 個、{:.1} 秒。2..{target} を同期するルール {} 個",
        g.nodes.load(Ordering::Relaxed),
        st.elapsed().as_secs_f64(),
        sv.len()
    );
    for (i, (m, r)) in sv.iter().take(20).enumerate() {
        let path = format!("{out}_g{target}_{i}.json");
        std::fs::write(&path, rule_json(r, *m)).unwrap();
        println!("  2..{m} → {path}");
    }
}

fn key_name(k: usize) -> String {
    let (l, c, r) = (k / 20, (k / 5) % 4, k % 5);
    let m = |x: usize| if x == 4 { '#' } else { NAMES[x] };
    format!("{}{}{}", m(l), NAMES[c], m(r))
}

fn state_idx(ch: char) -> u8 {
    match ch {
        'Q' => 0,
        'G' => 1,
        'A' => 2,
        'B' => 3,
        'F' | '#' => 4,
        _ => panic!("bad state {ch}"),
    }
}

/// {"rules": {"XYZ": "V", ...}} 形式を読む（未定義の近傍は Q）。
fn parse_rule(path: &str) -> [u8; 100] {
    let s = std::fs::read_to_string(path).expect("read rule");
    let body: Vec<char> = s[s.find("\"rules\"").expect("rules")..].chars().collect();
    let mut rule = [Q; 100];
    let mut i = 0;
    while i + 4 < body.len() {
        if body[i] == '"' && body[i + 4] == '"' {
            let (l, c, r) = (body[i + 1], body[i + 2], body[i + 3]);
            if "QGAB#".contains(l) && "QGAB".contains(c) && "QGAB#".contains(r) {
                let mut j = i + 5;
                while body[j] != '"' {
                    j += 1;
                }
                rule[key(state_idx(l), state_idx(c), state_idx(r))] = state_idx(body[j + 1]);
                i = j + 3;
                continue;
            }
        }
        i += 1;
    }
    rule
}

fn rule_json(rule: &[u8; 100], reach: usize) -> String {
    let parts: Vec<String> = (0..100)
        .filter(|k| !(k / 20 == 4 && k % 5 == 4))
        .map(|k| format!("  \"{}\": \"{}\"", key_name(k), NAMES[rule[k] as usize]))
        .collect();
    format!(
        "{{\n \"syncs_up_to\": {},\n \"states\": [\"Q\",\"G\",\"A\",\"B\",\"F\"],\n \"rules\": {{\n{}\n }}\n}}\n",
        reach,
        parts.join(",\n")
    )
}

/// 自由な近傍（QQQ, QQ#, #c# 以外）の一覧
fn free_keys() -> Vec<usize> {
    (0..100)
        .filter(|&k| !(k / 20 == 4 && k % 5 == 4) && k != key(Q, Q, Q) && k != key(Q, Q, BD))
        .collect()
}

struct Ctx<'a> {
    base: [u8; 100],
    keys: &'a [usize],
    k: usize,
    max_n: usize,
    save: usize,
    hist: &'a [AtomicU64],
    saved: &'a Mutex<Vec<(usize, [u8; 100])>>,
}

/// pos に入っている位置を順に変えていく（位置は昇順で重複なし）
fn rec(ctx: &Ctx, rule: &mut [u8; 100], pos: &mut Vec<usize>, b1: &mut [u8], b2: &mut [u8]) {
    let p = *pos.last().unwrap();
    let kk = ctx.keys[p];
    for v in 0..5u8 {
        if v == ctx.base[kk] {
            continue;
        }
        rule[kk] = v;
        if pos.len() == ctx.k {
            let m = reach(rule, ctx.max_n, b1, b2);
            ctx.hist[m].fetch_add(1, Ordering::Relaxed);
            if m >= ctx.save {
                ctx.saved.lock().unwrap().push((m, *rule));
            }
        } else {
            for q in p + 1..ctx.keys.len() {
                pos.push(q);
                rec(ctx, rule, pos, b1, b2);
                pos.pop();
            }
        }
    }
    rule[kk] = ctx.base[kk];
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let get = |name: &str, def: &str| -> String {
        args.iter()
            .position(|a| a == name)
            .map(|i| args[i + 1].clone())
            .unwrap_or(def.to_string())
    };
    let seed = get("--seed", "../../rule.txt");
    let k: usize = get("--k", "1").parse().unwrap();
    let max_n: usize = get("--maxn", "40").parse().unwrap();
    let save: usize = get("--save", "17").parse().unwrap();
    let threads: usize = get("--threads", "16").parse().unwrap();
    let out = get("--out", "found");

    let base = parse_rule(&seed);
    let mut b1 = vec![0u8; max_n + 2];
    let mut b2 = vec![0u8; max_n + 2];
    let base_reach = reach(&base, max_n, &mut b1, &mut b2);
    println!("種ルール {seed}: 2..{base_reach} を同期");
    if get("--mode", "exhaustive") == "guided" {
        let target: usize = get("--target", "17").parse().unwrap();
        run_guided(base, k, target, max_n, threads, &out);
        return;
    }

    let keys = free_keys();
    let hist: Vec<AtomicU64> = (0..=max_n).map(|_| AtomicU64::new(0)).collect();
    let saved = Mutex::new(Vec::new());
    let next = AtomicU64::new(0);
    let ctx = Ctx { base, keys: &keys, k, max_n, save, hist: &hist, saved: &saved };
    let st = Instant::now();
    std::thread::scope(|s| {
        for _ in 0..threads {
            let ctx = &ctx;
            let next = &next;
            s.spawn(move || {
                let mut b1 = vec![0u8; max_n + 2];
                let mut b2 = vec![0u8; max_n + 2];
                loop {
                    let first = next.fetch_add(1, Ordering::Relaxed) as usize;
                    if first >= ctx.keys.len() {
                        break;
                    }
                    let mut rule = ctx.base;
                    let mut pos = vec![first];
                    rec(ctx, &mut rule, &mut pos, &mut b1, &mut b2);
                }
            });
        }
    });
    let total: u64 = hist.iter().map(|h| h.load(Ordering::Relaxed)).sum();
    let dt = st.elapsed().as_secs_f64();
    println!("k={k}: {total} ルールを {dt:.1} 秒で評価（{:.0} ルール/秒）", total as f64 / dt);
    println!("到達長 m（2..m を同期）の分布:");
    for (m, h) in hist.iter().enumerate() {
        let c = h.load(Ordering::Relaxed);
        if c > 0 {
            println!("  m={m:3}: {c}");
        }
    }
    let mut sv = saved.lock().unwrap().clone();
    sv.sort_by(|a, b| b.0.cmp(&a.0));
    println!("m >= {save} のルール: {} 個", sv.len());
    for (i, (m, r)) in sv.iter().take(20).enumerate() {
        let path = format!("{out}_k{k}_{i}.json");
        std::fs::write(&path, rule_json(r, *m)).unwrap();
        println!("  2..{m} → {path}");
    }
}

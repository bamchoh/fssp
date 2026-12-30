//! ils_gpu.rs に「自己コピーの点数」を加えた版（docs/pruning.md (r)）。結果は、5状態解につながる規則なし。
//! GPU の反復局所探索（Verel 2015 と同じ考え方）で、長さ 2..n を最小時間で同期する5状態ルールを探す。
//!
//! GPU の 1 スレッドが 1 人の探索者。各探索者は独立に:
//!   - 遷移を 1 個ランダムに変え、評価が下がらなければ受け入れる（同点の移動も受け入れる）。
//!   - 自分の最良値が --stall 回続けて更新されなければ、最良のルールから --kpert 個の遷移をランダムに変えてやり直す。
//! 評価 = 1000·(2..m をすべて同期する最大の m) + 999·(長さ m+1 で失敗した時刻 / (2(m+1)−2))。
//! 状態: Q=0, G=1, A=2, B=3, F=4、境界 # も 4 で表す。QQQ→Q、QQ#→Q は固定。
//!
//! --nofixed m: 長さ m 以上に達したルールは、半直線の左端付近（セル 3..12、時刻 80..120）が時間周期 6 以下なら受け入れない（Verel 型の排除）。
//! --fix file: 固定する遷移（germ の形式 "XYZ=V,..."）。局所探索で変えない。
//! --fan W: 評価が9000以上のルールに W·(写しの点数 0..1) を足す。長さ26と32のラインの反射後の左側が、短いラインの図の写しになっている度合い。
//!           近くの他の長さより一致するほど高い。表示の「評価値」は加点込みなので、同期した長さは selfcopy.py score で確かめること。
//! 全探索者の最良ルール（1人100バイト）を {out}_all.bin に2分ごとに保存する。
//! --ta A --tb B: 発火時刻を T(n) = A·n + B にする（既定は最小時間 2n−2）。
//! 使い方: ils_gpu_copy [--walkers 8192] [--minutes 30] [--nmax 40] [--kpert 3] [--stall 20000] [--seed rule.json] [--out ../logs/ils]
use cudarc::driver::{CudaDevice, LaunchAsync, LaunchConfig};
use cudarc::nvrtc::compile_ptx;
use std::io::Write;
use std::time::Instant;

const KERNEL: &str = r#"
#define NM 64
__device__ unsigned int xs(unsigned int* s) { unsigned int x = *s; x ^= x << 13; x ^= x >> 17; x ^= x << 5; *s = x; return x; }

__device__ int TA = 2, TB = -2;
__device__ int eval(const unsigned char* r, int nmax) {
    unsigned char c[NM + 2], d[NM + 2];
    for (int n = 2; n <= nmax; n++) {
        int T = TA * n + TB;
        c[0] = 4; c[n + 1] = 4; d[0] = 4; d[n + 1] = 4;
        c[1] = 1; for (int i = 2; i <= n; i++) c[i] = 0;
        int fail = -1;
        for (int t = 1; t <= T && fail < 0; t++) {
            int nf = 0;
            for (int i = 1; i <= n; i++) {
                unsigned char v = r[(c[i - 1] * 4 + c[i]) * 5 + c[i + 1]];
                d[i] = v; nf += (v == 4);
            }
            if (t < T) { if (nf) fail = t; }
            else if (nf != n) fail = t;
            for (int i = 1; i <= n; i++) c[i] = d[i];
        }
        if (fail >= 0) return (n - 1) * 1000 + (fail * 999) / T;
    }
    return nmax * 1000;
}

#define TH 120
#define HW (TH + 4)
// 半直線を時刻 TH まで計算し、セル 3..12 が時刻 TH-40..TH で周期 p (1..6) の時間周期なら 1（Verel 型）
__device__ int periodic_left(const unsigned char* r) {
    unsigned char a[HW + 2], b[HW + 2];
    unsigned char hist[47][10];
    for (int i = 0; i < HW + 2; i++) { a[i] = 0; b[i] = 0; }
    a[0] = 4; b[0] = 4; a[1] = 1;
    for (int t = 1; t <= TH; t++) {
        int w = t + 1; if (w > HW) w = HW;
        for (int i = 1; i <= w; i++) {
            unsigned char v = r[(a[i - 1] * 4 + a[i]) * 5 + a[i + 1]];
            if (v == 4) return 1;  // 半直線で F（どのみち失格）
            b[i] = v;
        }
        for (int i = 1; i <= w; i++) a[i] = b[i];
        if (t >= TH - 46) for (int j = 0; j < 10; j++) hist[t - (TH - 46)][j] = a[3 + j];
    }
    for (int p = 1; p <= 6; p++) {
        int ok = 1;
        for (int tt = 46 - 40; tt <= 46 && ok; tt++)
            for (int j = 0; j < 10; j++) if (hist[tt][j] != hist[tt - p][j]) { ok = 0; break; }
        if (ok) return 1;
    }
    return 0;
}


// 写しの点数（0..1000）。n=26 は p=14|17、n=32 は p=17|21 を正しい長さの候補とし、近くの他の長さすべてと比べて差が大きいほど高い。
// 最初の版は対照の長さが2つだけで、周期模様が満点になった。
__device__ int hist(const unsigned char* r, int n, unsigned char* H) { // returns last valid time (row with F included)
    int W = n + 2;
    for (int i = 0; i < W; i++) H[i] = 0;
    H[0] = 4; H[1] = 1; H[n + 1] = 4;
    for (int t = 1; t <= 2 * n - 2; t++) {
        unsigned char *a = H + (t - 1) * W, *b = H + t * W; int f = 0;
        b[0] = 4; b[n + 1] = 4;
        for (int i = 1; i <= n; i++) { b[i] = r[(a[i - 1] * 4 + a[i]) * 5 + a[i + 1]]; if (b[i] == 4) f = 1; }
        if (f) return t;
    }
    return 2 * n - 2;
}
__device__ int cmp(const unsigned char* H, int fh, int n, const unsigned char* P, int fp, int p) {
    int d = 2 * (n - p), ok = 0, tot = 0;
    for (int t = 0; t <= 2 * p - 3; t++) for (int i = 1; i <= p - 3; i++) if (t + i >= 2 * p - 1) {
        tot++; if (t + d <= fh && t <= fp && H[(t + d) * (n + 2) + i] == P[t * (p + 2) + i]) ok++; }
    return ok * 1000 / tot;
}
__device__ int fanscore(const unsigned char* r) {
    unsigned char A[2142], B[1767]; int sum = 0;
    for (int z = 0; z < 2; z++) {
        int N = z ? 32 : 26, a1 = z ? 17 : 14, a2 = z ? 21 : 17, lo = z ? 15 : 12, hi = z ? 29 : 23, M[30];
        int f = hist(r, N, A);
        sum += f * 100 / (2 * N - 2);
        if (f < 2 * N - 2 - a2) return sum / 2;
        int g = hist(r, a1, B); M[a1] = cmp(A, f, N, B, g, a1);
        g = hist(r, a2, B); M[a2] = cmp(A, f, N, B, g, a2);
        int m = M[a1] > M[a2] ? M[a1] : M[a2];
        if (m < 300) { sum += m / 10; continue; }
        for (int p = lo; p <= hi; p++) if (p != a1 && p != a2) { g = hist(r, p, B); M[p] = cmp(A, f, N, B, g, p); }
        int bst = 0;
        for (int k = 0; k < 2; k++) {
            int x = k ? a2 : a1, c = 0;
            for (int p = lo; p <= hi; p++) if ((p > x + 1 || p < x - 1) && M[p] > c) c = M[p];
            int d = M[x] - c; if (d < 0) d = 0; d *= 5; if (d > 1000) d = 1000;
            int q = M[x] * d / 1000 * 8 / 10; if (q > bst) bst = q;
        }
        sum += m / 10 + bst;
    }
    return sum / 2;
}

__device__ int freekey(unsigned int* s, const unsigned char* fixed) {
    while (1) {
        int k = xs(s) % 100;
        if (fixed[k]) continue;
        int l = k / 20, c = (k / 5) % 4, rr = k % 5;
        if (l == 4 && rr == 4) continue;      // #x#
        if (l == 0 && c == 0 && (rr == 0 || rr == 4)) continue;  // QQQ, QQ#
        return k;
    }
}

extern "C" __global__ void ils(unsigned char* cur, unsigned char* best, int* curScore, int* bestScore,
                               unsigned int* rng, int* stall, const int* P, const unsigned char* fixed) {
    int W = P[0], iters = P[1], nmax = P[2], kpert = P[3], stallMax = P[4], filt = P[5], fanW = P[6];
    TA = P[7]; TB = P[8];
    int w = blockIdx.x * blockDim.x + threadIdx.x;
    if (w >= W) return;
    unsigned char r[100];
    for (int i = 0; i < 100; i++) r[i] = cur[w * 100 + i];
    int sc = curScore[w], bs = bestScore[w], st = stall[w];
    unsigned int s = rng[w];
    if (sc < 0) { sc = eval(r, nmax) + (fanW ? fanW * fanscore(r) / 1000 : 0); if (sc > bs) { bs = sc; for (int i = 0; i < 100; i++) best[w * 100 + i] = r[i]; } }
    for (int it = 0; it < iters; it++) {
        int k = freekey(&s, fixed);
        unsigned char old = r[k];
        unsigned char nv = (old + 1 + xs(&s) % 4) % 5;
        r[k] = nv;
        int ns = eval(r, nmax);
        if (fanW && ns >= 9000 && ns + fanW >= sc) ns += fanW * fanscore(r) / 1000;
        if (filt > 0 && ns >= sc && ns >= filt && periodic_left(r)) ns = -1;  // Verel 型は受け入れない
        if (ns >= sc) {
            sc = ns;
            if (ns > bs) { bs = ns; st = 0; for (int i = 0; i < 100; i++) best[w * 100 + i] = r[i]; }
            else st++;
        } else { r[k] = old; st++; }
        if (st > stallMax) {
            for (int i = 0; i < 100; i++) r[i] = best[w * 100 + i];
            for (int j = 0; j < kpert; j++) { int kk = freekey(&s, fixed); r[kk] = (r[kk] + 1 + xs(&s) % 4) % 5; }
            sc = eval(r, nmax); st = 0;
            if (fanW) sc += fanW * fanscore(r) / 1000;
            if (filt > 0 && sc >= filt && periodic_left(r)) sc = 0;
        }
    }
    for (int i = 0; i < 100; i++) cur[w * 100 + i] = r[i];
    curScore[w] = sc; bestScore[w] = bs; stall[w] = st; rng[w] = s;
}
"#;

const NAMES: [char; 5] = ['Q', 'G', 'A', 'B', 'F'];

fn idx(ch: char) -> u8 {
    match ch { 'Q' => 0, 'G' => 1, 'A' => 2, 'B' => 3, 'F' | '#' => 4, _ => panic!("bad {ch}") }
}

fn key(l: u8, c: u8, r: u8) -> usize { ((l as usize) * 4 + c as usize) * 5 + r as usize }

fn kname(k: usize) -> String {
    let (l, c, r) = (k / 20, (k / 5) % 4, k % 5);
    let f = |x: usize| if x == 4 { '#' } else { NAMES[x] };
    format!("{}{}{}", f(l), NAMES[c], f(r))
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let get = |name: &str, def: &str| -> String {
        args.iter().position(|a| a == name).map(|i| args[i + 1].clone()).unwrap_or(def.to_string())
    };
    let walkers: usize = get("--walkers", "8192").parse().unwrap();
    let minutes: f64 = get("--minutes", "30").parse().unwrap();
    let nmax: i32 = get("--nmax", "40").parse().unwrap();
    let kpert: i32 = get("--kpert", "3").parse().unwrap();
    let stall: i32 = get("--stall", "20000").parse().unwrap();
    let iters: i32 = get("--iters", "200").parse().unwrap();
    let seed = get("--seed", "");
    let out = get("--out", "../logs/ils");
    let rseed: u64 = get("--rseed", "12345").parse().unwrap();
    let fixfile = get("--fix", ""); // 固定する遷移（"XYZ=V,..." の1行。germ の形式）
    let filt: i32 = get("--nofixed", "0").parse::<i32>().unwrap() * 1000; // この長さ以上に達したルールは、Verel 型（左端付近が時間周期的）なら受け入れない
    assert!(nmax <= 62);

    // 初期ルール
    let mut x: u64 = rseed | 1;
    let mut rnd = || { x ^= x << 13; x ^= x >> 7; x ^= x << 17; x };
    let mut cur = vec![0u8; walkers * 100];
    let mut seed_rule = None;
    if !seed.is_empty() {
        let txt = std::fs::read_to_string(&seed).unwrap();
        let mut r = [0u8; 100];
        // "XYZ": "V" の形を素朴に拾う
        let mut it = txt.split('"');
        while let Some(a) = it.next() {
            if a.chars().count() == 3 && a.chars().all(|c| "QGABF#".contains(c)) {
                let _ = it.next();
                if let Some(v) = it.next() {
                    if v.chars().count() == 1 && "QGABF".contains(v) {
                        let b: Vec<char> = a.chars().collect();
                        r[key(idx(b[0]), idx(b[1]), idx(b[2]))] = idx(v.chars().next().unwrap());
                    }
                }
            }
        }
        seed_rule = Some(r);
    }
    for w in 0..walkers {
        for k in 0..100 {
            cur[w * 100 + k] = match seed_rule { Some(r) => r[k], None => (rnd() % 5) as u8 };
        }
        cur[w * 100 + key(0, 0, 0)] = 0;
        cur[w * 100 + key(0, 0, 4)] = 0;
    }
    let mut fixed = vec![0u8; 100];
    let mut fixv = vec![255u8; 100];
    if !fixfile.is_empty() {
        let line = std::fs::read_to_string(&fixfile).unwrap();
        for item in line.trim().split(',') {
            let b: Vec<char> = item.chars().collect();
            let k = key(idx(b[0]), idx(b[1]), idx(b[2]));
            fixed[k] = 1;
            fixv[k] = idx(b[4]);
        }
        for w in 0..walkers { for k in 0..100 { if fixv[k] != 255 { cur[w * 100 + k] = fixv[k]; } } }
        println!("固定する遷移 {} 個", fixed.iter().filter(|&&x| x == 1).count());
    }
    let dev = CudaDevice::new(0).unwrap();
    let ptx = compile_ptx(KERNEL).unwrap();
    dev.load_ptx(ptx, "m", &["ils"]).unwrap();
    let f = dev.get_func("m", "ils").unwrap();
    let mut d_cur = dev.htod_copy(cur).unwrap();
    let mut d_best = dev.alloc_zeros::<u8>(walkers * 100).unwrap();
    let mut d_cs = dev.htod_copy(vec![-1i32; walkers]).unwrap();
    let mut d_bs = dev.htod_copy(vec![-1i32; walkers]).unwrap();
    let rngs: Vec<u32> = (0..walkers).map(|_| (rnd() as u32) | 1).collect();
    let mut d_rng = dev.htod_copy(rngs).unwrap();
    let mut d_st = dev.alloc_zeros::<i32>(walkers).unwrap();
    let d_fixed = dev.htod_copy(fixed).unwrap();
    let fanw: i32 = get("--fan", "0").parse().unwrap();
    let ta: i32 = get("--ta", "2").parse().unwrap();
    let tb: i32 = get("--tb", "-2").parse().unwrap();
    println!("発火時刻 T(n) = {ta}n{tb:+}");
    let d_p = dev.htod_copy(vec![walkers as i32, iters, nmax, kpert, stall, filt, fanw, ta, tb]).unwrap();
    let st = Instant::now();
    let mut global = -1i32;
    let mut evals: u64 = 0;
    let mut last_print = Instant::now();
    let mut log = std::fs::OpenOptions::new().create(true).append(true).open(format!("{out}.log")).unwrap();
    while st.elapsed().as_secs_f64() < minutes * 60.0 {
        let cfg = LaunchConfig { grid_dim: (((walkers + 127) / 128) as u32, 1, 1), block_dim: (128, 1, 1), shared_mem_bytes: 0 };
        unsafe {
            f.clone().launch(cfg, (&mut d_cur, &mut d_best, &mut d_cs, &mut d_bs, &mut d_rng, &mut d_st,
                                   &d_p, &d_fixed)).unwrap();
        }
        evals += (walkers as u64) * (iters as u64);
        let bs = dev.dtoh_sync_copy(&d_bs).unwrap();
        let (bw, &bv) = bs.iter().enumerate().max_by_key(|(_, v)| **v).unwrap();
        if bv > global {
            global = bv;
            let best = dev.dtoh_sync_copy(&d_best).unwrap();
            let r = &best[bw * 100..bw * 100 + 100];
                        let mut s = String::from("{\n \"states\": [\"Q\",\"G\",\"A\",\"B\",\"F\"],\n \"rules\": {\n");
            let mut first = true;
            for k in 0..100 {
                let (l, _c, rr) = (k / 20, (k / 5) % 4, k % 5);
                if l == 4 && rr == 4 { continue; }
                if !first { s.push_str(",\n"); }
                first = false;
                s.push_str(&format!("  \"{}\": \"{}\"", kname(k), NAMES[r[k] as usize]));
            }
            s.push_str("\n }\n}\n");
            std::fs::write(format!("{out}_best.json"), &s).unwrap();
            let msg = format!("{:.0}秒: 最良の評価値 {bv}（写しの加点込み）、評価回数 {evals}", st.elapsed().as_secs_f64());
            println!("{msg}");
            writeln!(log, "{msg}").unwrap();
        }
        if last_print.elapsed().as_secs() >= 120 {
            let mut hist = std::collections::BTreeMap::new();
            for v in &bs { *hist.entry(v / 1000).or_insert(0) += 1; }
            let msg = format!("{:.0}秒: 評価回数 {evals}（{:.0}回/秒）、探索者の最良値の分布 {:?}", st.elapsed().as_secs_f64(),
                              evals as f64 / st.elapsed().as_secs_f64(), hist.iter().rev().take(6).collect::<Vec<_>>());
            println!("{msg}");
            writeln!(log, "{msg}").unwrap();
            std::fs::write(format!("{out}_all.bin"), dev.dtoh_sync_copy(&d_best).unwrap()).unwrap();
            last_print = Instant::now();
        }
    }
    std::fs::write(format!("{out}_all.bin"), dev.dtoh_sync_copy(&d_best).unwrap()).unwrap();
    println!("終了。最良の評価値 {global}（写しの加点込み、{out}_best.json）");
}

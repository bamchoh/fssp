//! 左端の補題（Giam 2026, Lemma 4.1）の検査の GPU 版（search/rs/src/bin/lemma_n.rs と同じ判定）。
//!
//! germ だけで半直線を 1 行ずつ計算する。1 行の中のセルは GPU のスレッドで並列に計算する（行ごとに 1 回カーネルを起動）。
//! 長さ n の入力反斜線 up(y) = C(2n-2-y, y)、lo(y) = C(2n-3-y, y) をカーネルの中で記録し、最後に CPU で周期を調べる。
//!
//! 使い方: lemma_gpu --germs ファイル --index 行番号(0始まり) --n 長さ [--smax 6] [--lmax 64]
use cudarc::driver::{CudaDevice, LaunchAsync, LaunchConfig};
use cudarc::nvrtc::compile_ptx;
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const BD: u8 = 4;
const UNDEF: u8 = 255;

const KERNEL: &str = r#"
extern "C" __global__ void step(const unsigned char* prev, unsigned char* cur, const unsigned char* rule,
                                int w, long long t, long long n, unsigned char* up, unsigned char* lo,
                                long long* bad) {
    long long i = (long long)blockIdx.x * blockDim.x + threadIdx.x + 1;
    if (i > w) return;
    unsigned char l = prev[i - 1], c = prev[i], r = prev[i + 1];
    unsigned char v = rule[(l * 4 + c) * 5 + r];
    if (v == 255) { atomicMin((unsigned long long*)&bad[0], (unsigned long long)(t * 100000000LL + i)); v = 0; }
    if (v == 4)   { atomicMin((unsigned long long*)&bad[1], (unsigned long long)(t * 100000000LL + i)); }
    cur[i] = v;
    long long y = 2 * n - 2 - t;
    if (i == y) up[y] = v;
    long long y2 = 2 * n - 3 - t;
    if (i == y2) lo[y2] = v;
}
"#;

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
    let smax: usize = get("--smax", "6").parse().unwrap();
    let lmax: usize = get("--lmax", "64").parse().unwrap();
    let lines: Vec<String> = std::fs::read_to_string(&germs).unwrap().lines().filter(|x| !x.trim().is_empty()).map(String::from).collect();
    let mut rule = vec![UNDEF; 100];
    rule[key(Q, Q, Q)] = Q;
    for item in lines[index].trim().split(',') {
        let b: Vec<char> = item.chars().collect();
        rule[key(idx(b[0]), idx(b[1]), idx(b[2]))] = idx(b[4]);
    }
    let st = Instant::now();
    let dev = CudaDevice::new(0).unwrap();
    let ptx = compile_ptx(KERNEL).unwrap();
    dev.load_ptx(ptx, "m", &["step"]).unwrap();
    let f = dev.get_func("m", "step").unwrap();

    let tmax = 2 * n - 2;
    let mut row0 = vec![Q; n + 3];
    row0[0] = BD;
    row0[1] = G;
    let mut row1 = vec![Q; n + 3];
    row1[0] = BD;
    let mut d_prev = dev.htod_copy(row0).unwrap();
    let mut d_cur = dev.htod_copy(row1).unwrap();
    let d_rule = dev.htod_copy(rule).unwrap();
    let mut d_up = dev.alloc_zeros::<u8>(n + 1).unwrap(); // 光円錐の外は Q(=0)
    let mut d_lo = dev.alloc_zeros::<u8>(n + 1).unwrap();
    let mut d_bad = dev.htod_copy(vec![i64::MAX, i64::MAX]).unwrap();
    let mut last = Instant::now();
    for t in 1..=tmax {
        let w = (t + 1).min(tmax - t).max(1).min(n);
        let blocks = ((w + 255) / 256) as u32;
        let cfg = LaunchConfig { grid_dim: (blocks, 1, 1), block_dim: (256, 1, 1), shared_mem_bytes: 0 };
        unsafe {
            f.clone()
                .launch(cfg, (&d_prev, &mut d_cur, &d_rule, w as i32, t as i64, n as i64, &mut d_up, &mut d_lo, &mut d_bad))
                .unwrap();
        }
        std::mem::swap(&mut d_prev, &mut d_cur);
        if last.elapsed().as_secs() >= 600 {
            dev.synchronize().unwrap();
            eprintln!("  時刻 {t}/{tmax}（{:.0}秒）", st.elapsed().as_secs_f64());
            last = Instant::now();
        }
    }
    dev.synchronize().unwrap();
    let bad = dev.dtoh_sync_copy(&d_bad).unwrap();
    let sim = st.elapsed().as_secs_f64();
    if bad[0] != i64::MAX {
        println!("germ {index}: 時刻 {}、セル {} で germ にない近傍に出会った（判定できない）", bad[0] / 100000000, bad[0] % 100000000);
        return;
    }
    if bad[1] != i64::MAX {
        println!("germ {index}: 半直線で F が出た（時刻 {}、セル {}）→ 反証", bad[1] / 100000000, bad[1] % 100000000);
        return;
    }
    let up = dev.dtoh_sync_copy(&d_up).unwrap();
    let lo = dev.dtoh_sync_copy(&d_lo).unwrap();
    let k1: u128 = 4;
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
            "germ {index}: 反証。長さ n={n} で s={s}、ℓ={l}、Y={y}、Y-s={} > {}（GPU 計算 {sim:.1}秒）",
            y - s,
            k1.pow(2 * s as u32) * l as u128
        ),
        None => println!("germ {index}: n={n} では補題を適用できない（s<={smax}、ℓ<={lmax}。GPU 計算 {sim:.1}秒）"),
    }
}

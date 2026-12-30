//! 誘導探索の GPU 版。
//!
//! 誘導探索: 今のルールで最初に失敗するライン n0 を見つけ、そのラインで使われた近傍だけを変える（漏れなし）。
//! CPU が変更数 D = k-2 まで探索してノードを GPU に送り、GPU が 1 スレッド 1 ノードで残り 2 段を探す。
//! GPU カーネルは NVRTC で実行時にコンパイルする（C++ コンパイラ不要）。
//!
//! 使い方: fssp-gpu --seed ../../rule.txt --k 6 --target 17 [--batch 1000000] [--out ../logs/gpu]
use cudarc::driver::{CudaDevice, LaunchAsync, LaunchConfig};
use cudarc::nvrtc::compile_ptx;
use std::time::Instant;

const Q: u8 = 0;
const G: u8 = 1;
const F: u8 = 4;
const BD: u8 = 4;
const NAMES: [char; 5] = ['Q', 'G', 'A', 'B', 'F'];

const KERNEL: &str = r#"
#define BD 4
#define FS 4
__device__ __forceinline__ int nkey(int l, int c, int r) { return (l * 4 + c) * 5 + r; }

// 2..target をすべて同期すれば 0。そうでなければ最初に失敗した n を返し、そのラインで失敗までに使った近傍を used に入れる。
__device__ int first_fail(const unsigned char *rule, int target, unsigned int used[4]) {
    unsigned char a[48], b[48];
    for (int n = 2; n <= target; n++) {
        used[0] = used[1] = used[2] = used[3] = 0;
        a[0] = BD; a[n + 1] = BD; b[0] = BD; b[n + 1] = BD;
        a[1] = 1;
        for (int i = 2; i <= n; i++) a[i] = 0;
        unsigned char *c = a, *x = b;
        int T = 2 * n - 2;
        for (int t = 1; t <= T; t++) {
            int fin = (t == T);
            int hi = min(t + 1, n);
            for (int i = 1; i <= hi; i++) {
                int k = nkey(c[i - 1], c[i], c[i + 1]);
                used[k >> 5] |= 1u << (k & 31);
                int v = rule[k];
                if ((v == FS) != fin) return n;
                x[i] = v;
            }
            for (int i = hi + 1; i <= n; i++) x[i] = 0;
            unsigned char *tmp = c; c = x; x = tmp;
        }
    }
    return 0;
}

__device__ __forceinline__ int bit(const unsigned int m[4], int k) { return (m[k >> 5] >> (k & 31)) & 1; }

__device__ void record(int *nout, int *out, int maxout, int id, int k1, int v1, int k2, int v2) {
    int j = atomicAdd(nout, 1);
    if (j < maxout) { out[j * 5] = id; out[j * 5 + 1] = k1; out[j * 5 + 2] = v1; out[j * 5 + 3] = k2; out[j * 5 + 4] = v2; }
}

extern "C" __global__ void expand(const unsigned char *nodes, const unsigned int *frozen, int count, int target,
                                  unsigned long long *evals, int *nout, int *out, int maxout) {
    int id = blockIdx.x * blockDim.x + threadIdx.x;
    if (id >= count) return;
    unsigned char r[100];
    for (int i = 0; i < 100; i++) r[i] = nodes[id * 100 + i];
    unsigned int fz[4], u0[4], u1[4], u2[4];
    for (int j = 0; j < 4; j++) fz[j] = frozen[id * 4 + j];
    unsigned long long ev = 1;
    if (first_fail(r, target, u0) == 0) { record(nout, out, maxout, id, -1, -1, -1, -1); atomicAdd(evals, ev); return; }
    for (int k1 = 0; k1 < 100; k1++) {
        if (!bit(u0, k1) || bit(fz, k1)) continue;
        unsigned char o1 = r[k1];
        for (int v1 = 0; v1 < 5; v1++) {
            if (v1 == o1) continue;
            r[k1] = v1;
            ev++;
            if (first_fail(r, target, u1) == 0) { record(nout, out, maxout, id, k1, v1, -1, -1); continue; }
            for (int k2 = 0; k2 < 100; k2++) {
                if (k2 == k1 || !bit(u1, k2) || bit(fz, k2)) continue;
                unsigned char o2 = r[k2];
                for (int v2 = 0; v2 < 5; v2++) {
                    if (v2 == o2) continue;
                    r[k2] = v2;
                    ev++;
                    if (first_fail(r, target, u2) == 0) record(nout, out, maxout, id, k1, v1, k2, v2);
                }
                r[k2] = o2;
            }
        }
        r[k1] = o1;
    }
    atomicAdd(evals, ev);
}
"#;

#[inline]
fn key(l: u8, c: u8, r: u8) -> usize {
    ((l as usize) * 4 + c as usize) * 5 + r as usize
}

fn sync_used(rule: &[u8; 100], n: usize, c: &mut [u8], x: &mut [u8]) -> (bool, u128) {
    let (mut c, mut x) = (c, x);
    c[0] = BD;
    c[n + 1] = BD;
    x[0] = BD;
    x[n + 1] = BD;
    c[1] = G;
    for i in 2..=n {
        c[i] = Q;
    }
    let mut used = 0u128;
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

/// 2..target で最初に失敗する n（なければ 0）と、そのラインで使った近傍
fn first_fail(rule: &[u8; 100], target: usize, b1: &mut [u8], b2: &mut [u8]) -> (usize, u128) {
    for n in 2..=target {
        let (ok, u) = sync_used(rule, n, b1, b2);
        if !ok {
            return (n, u);
        }
    }
    (0, 0)
}

fn reach(rule: &[u8; 100], max_n: usize) -> usize {
    let mut b1 = vec![0u8; max_n + 2];
    let mut b2 = vec![0u8; max_n + 2];
    for n in 2..=max_n {
        if !sync_used(rule, n, &mut b1, &mut b2).0 {
            return n - 1;
        }
    }
    max_n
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

fn key_name(k: usize) -> String {
    let (l, c, r) = (k / 20, (k / 5) % 4, k % 5);
    let m = |x: usize| if x == 4 { '#' } else { NAMES[x] };
    format!("{}{}{}", m(l), NAMES[c], m(r))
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

struct Gpu {
    dev: std::sync::Arc<CudaDevice>,
    target: usize,
    nodes: Vec<u8>,
    frozen: Vec<u32>,
    batch: usize,
    evals: u64,
    found: Vec<[u8; 100]>,
}

impl Gpu {
    fn push(&mut self, rule: &[u8; 100], frozen: u128) {
        self.nodes.extend_from_slice(rule);
        for j in 0..4 {
            self.frozen.push((frozen >> (32 * j)) as u32);
        }
        if self.nodes.len() / 100 >= self.batch {
            self.flush();
        }
    }

    fn flush(&mut self) {
        let count = self.nodes.len() / 100;
        if count == 0 {
            return;
        }
        let maxout = 4096;
        let d_nodes = self.dev.htod_copy(std::mem::take(&mut self.nodes)).unwrap();
        let d_frozen = self.dev.htod_copy(std::mem::take(&mut self.frozen)).unwrap();
        let mut d_evals = self.dev.alloc_zeros::<u64>(1).unwrap();
        let mut d_nout = self.dev.alloc_zeros::<i32>(1).unwrap();
        let mut d_out = self.dev.alloc_zeros::<i32>(maxout * 5).unwrap();
        let f = self.dev.get_func("m", "expand").unwrap();
        let block = 128u32;
        let cfg = LaunchConfig {
            grid_dim: ((count as u32 + block - 1) / block, 1, 1),
            block_dim: (block, 1, 1),
            shared_mem_bytes: 0,
        };
        unsafe {
            f.launch(
                cfg,
                (&d_nodes, &d_frozen, count as i32, self.target as i32, &mut d_evals, &mut d_nout, &mut d_out, maxout as i32),
            )
        }
        .unwrap();
        let ev = self.dev.dtoh_sync_copy(&d_evals).unwrap()[0];
        let nout = self.dev.dtoh_sync_copy(&d_nout).unwrap()[0] as usize;
        self.evals += ev;
        if nout > 0 {
            let out = self.dev.dtoh_sync_copy(&d_out).unwrap();
            let nodes = self.dev.dtoh_sync_copy(&d_nodes).unwrap();
            for j in 0..nout.min(maxout) {
                let id = out[j * 5] as usize;
                let mut r = [0u8; 100];
                r.copy_from_slice(&nodes[id * 100..id * 100 + 100]);
                if out[j * 5 + 1] >= 0 {
                    r[out[j * 5 + 1] as usize] = out[j * 5 + 2] as u8;
                }
                if out[j * 5 + 3] >= 0 {
                    r[out[j * 5 + 3] as usize] = out[j * 5 + 4] as u8;
                }
                self.found.push(r);
            }
            if nout > maxout {
                eprintln!("警告: バッチ内の発見数 {nout} が上限 {maxout} を超えた");
            }
        }
    }
}

struct Cpu {
    target: usize,
    depth: usize,
    nodes: u64,
    found: Vec<[u8; 100]>,
    b1: Vec<u8>,
    b2: Vec<u8>,
}

/// CPU 側の誘導探索。深さ depth に達したノードを GPU に送る。
fn cpu_dfs(c: &mut Cpu, g: &mut Gpu, rule: &mut [u8; 100], frozen: u128, d: usize) {
    if d == c.depth {
        g.push(rule, frozen);
        return;
    }
    c.nodes += 1;
    let (n0, used) = first_fail(rule, c.target, &mut c.b1, &mut c.b2);
    if n0 == 0 {
        c.found.push(*rule);
        return;
    }
    let cand = used & !frozen;
    for kk in 0..100 {
        if cand >> kk & 1 == 0 {
            continue;
        }
        let old = rule[kk];
        for v in 0..5u8 {
            if v != old {
                rule[kk] = v;
                cpu_dfs(c, g, rule, frozen | 1u128 << kk, d + 1);
            }
        }
        rule[kk] = old;
    }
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
    let k: usize = get("--k", "6").parse().unwrap();
    let target: usize = get("--target", "17").parse().unwrap();
    let batch: usize = get("--batch", "1000000").parse().unwrap();
    let out = get("--out", "../logs/gpu");
    assert!(k >= 2, "k >= 2");
    assert!(target <= 45);

    let base = parse_rule(&seed);
    println!("種ルール {seed}: 2..{} を同期。k<={k}, 目標 2..{target}", reach(&base, 60));

    let st = Instant::now();
    let dev = CudaDevice::new(0).unwrap();
    let ptx = compile_ptx(KERNEL).unwrap();
    dev.load_ptx(ptx, "m", &["expand"]).unwrap();
    let mut g = Gpu { dev, target, nodes: vec![], frozen: vec![], batch, evals: 0, found: vec![] };
    let mut c = Cpu { target, depth: k - 2, nodes: 0, found: vec![], b1: vec![0; target + 2], b2: vec![0; target + 2] };
    let fixed = 1u128 << key(Q, Q, Q) | 1u128 << key(Q, Q, BD);
    let mut rule = base;
    cpu_dfs(&mut c, &mut g, &mut rule, fixed, 0);
    g.flush();
    let mut all: Vec<[u8; 100]> = c.found.iter().chain(g.found.iter()).cloned().collect();
    all.sort();
    all.dedup();
    println!(
        "評価ノード数 {}（CPU {} + GPU {}）、{:.1} 秒。2..{target} を同期するルール {} 個",
        c.nodes + g.evals,
        c.nodes,
        g.evals,
        st.elapsed().as_secs_f64(),
        all.len()
    );
    let mut scored: Vec<(usize, [u8; 100])> = all.iter().map(|r| (reach(r, 60), *r)).collect();
    scored.sort_by(|a, b| b.0.cmp(&a.0));
    for (i, (m, r)) in scored.iter().take(20).enumerate() {
        let path = format!("{out}_g{target}_k{k}_{i}.json");
        std::fs::write(&path, rule_json(r, *m)).unwrap();
        println!("  2..{m} → {path}");
    }
}

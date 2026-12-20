use rayon;
use rayon::prelude::IntoParallelIterator;
use rayon::prelude::ParallelIterator;
#[cfg(target_arch = "x86_64")]
use std::arch::x86_64::*;
use std::env;
use std::fs;
use std::io::{BufReader, Read};
use std::slice::from_raw_parts_mut;
use std::sync::mpsc::{channel, Receiver, Sender};
use std::time::Instant;

#[derive(Debug, Clone)]
struct State {
    name: String,
    foreground: String,
    background: String,
    class: String,
}

#[derive(Debug)]
struct Config {
    states: Vec<State>,
    general: usize,
    soldier: usize,
    firing: usize,
    external: usize,
    // 9 ビット/次元のインデックス (l<<18)+(c<<9)+r(表 2^27 要素 × u16 = 256 MB、
    // 遅延ゼロ初期化なので触れたページだけ常駐)。状態数最大 512(凍結層の複合
    // 状態のために 32→64→128→256 から拡張。セル状態は u16 = St)。表は末尾に
    // 2 要素の余白を持つ(AVX2 gather の 4 バイト読み出し用)。
    rules: Vec<St>,
    // 規則が明示されている鍵のビット集合(診断用: 未定義鍵の FB 落ちを検出)
    defined: Vec<u64>,
}

// セル状態の型と規則表の索引幅
type St = u16;
const BITS: usize = 9;
const TBL: usize = 1 << (3 * BITS);

fn dump_full(cells: &[St], config: &Config) {
    print!("|");
    for i in 0..cells.len() {
        print!("{0: <4}|", config.states[cells[i] as usize].name);
    }
    println!();
}

fn color_code(color: &String) -> String {
    let b = i32::from_str_radix(&color[0..2].to_string(), 16).unwrap();
    let g = i32::from_str_radix(&color[2..4].to_string(), 16).unwrap();
    let r = i32::from_str_radix(&color[4..6].to_string(), 16).unwrap();

    format!("{};{};{}", r, g, b)
}

fn dumpln(cells: &[St], config: &Config) {
    print!("|");
    for i in 1..cells.len() - 1 {
        print!(
            "\x1b[38;2;{1}m\x1b[48;2;{2}m{0: <4}\x1b[0m|",
            config.states[cells[i] as usize].name,
            color_code(&config.states[cells[i] as usize].foreground),
            color_code(&config.states[cells[i] as usize].background),
        );
    }
    println!();
}

fn dump(cells: &[St], config: &Config) {
    print!("|");
    for i in 1..cells.len() {
        print!(
            "\x1b[38;2;{1}m\x1b[48;2;{2}m{0: <4}\x1b[0m|",
            config.states[cells[i] as usize].name,
            color_code(&config.states[cells[i] as usize].foreground),
            color_code(&config.states[cells[i] as usize].background),
        );
    }
}

fn dumpright(cells: &[St], config: &Config) {
    for i in 0..cells.len() - 1 {
        print!(
            "\x1b[38;2;{1}m\x1b[48;2;{2}m{0: <4}\x1b[0m|",
            config.states[cells[i] as usize].name,
            color_code(&config.states[cells[i] as usize].foreground),
            color_code(&config.states[cells[i] as usize].background),
        );
    }
    println!();
}

#[derive(Debug)]
enum ParseState {
    Begin,
    FoundState(i32),
    FoundRule(i32),
}

fn calc_next(next_cells: &mut [St], idx: usize, current: &[St], config: &Config) {
    let mut i = idx;
    for cells in current.windows(3) {
        next_cells[i] = nextcell(cells[0], cells[1], cells[2], config);
        i += 1;
    }
}

fn nextcell(left: St, center: St, right: St, config: &Config) -> St {
    config.rules[((left as usize) << (2 * BITS)) + ((center as usize) << BITS) + (right as usize)]
}

fn nextline(cur: &mut [St], nex: &mut [St], config: &Config) {
    calc_next(nex, 1, cur, config);
}

// AVX2 gather パス(u16 セル、9 ビット/次元の索引)。8 セルずつ u32 に拡張して
// 索引 (l<<18)+(c<<9)+r を作り、u16 表を scale=2 で gather した dword の下位
// 16 ビットを状態として回収する(表は末尾に 2 要素の余白を持つ)。
#[cfg(target_arch = "x86_64")]
mod layer;

mod simd {
    use super::{St, BITS};
    use std::arch::x86_64::*;

    #[target_feature(enable = "avx2")]
    pub unsafe fn step(cur: &[St], nex: &mut [St], rules: &[St]) {
        let len = cur.len();
        let mask16 = _mm256_set1_epi32(0xFFFF);
        let mut i = 1usize;
        let last = len - 1; // 中心セルの排他上限
        while i + 8 <= last {
            let base = cur.as_ptr().add(i - 1);
            let l = _mm256_cvtepu16_epi32(_mm_loadu_si128(base as *const __m128i));
            let c = _mm256_cvtepu16_epi32(_mm_loadu_si128(base.add(1) as *const __m128i));
            let r = _mm256_cvtepu16_epi32(_mm_loadu_si128(base.add(2) as *const __m128i));
            let idx = _mm256_or_si256(
                _mm256_or_si256(
                    _mm256_slli_epi32(l, (2 * BITS) as i32),
                    _mm256_slli_epi32(c, BITS as i32),
                ),
                r,
            );
            let g = _mm256_and_si256(
                _mm256_i32gather_epi32(rules.as_ptr() as *const i32, idx, 2),
                mask16,
            );
            // 8 x u32 → 8 x u16(packus は 128 ビットレーン内で畳むので並べ直す)
            let p = _mm256_packus_epi32(g, g);
            let p = _mm256_permute4x64_epi64(p, 0b00_00_10_00);
            _mm_storeu_si128(nex.as_mut_ptr().add(i) as *mut __m128i, _mm256_castsi256_si128(p));
            i += 8;
        }
        // 端数はスカラーで
        while i < last {
            nex[i] = rules[((cur[i - 1] as usize) << (2 * BITS))
                + ((cur[i] as usize) << BITS)
                + (cur[i + 1] as usize)];
            i += 1;
        }
    }
}

fn nextline_par(ary_pair: &mut AryPair, config: &Config, use_avx2: bool) {
    #[cfg(target_arch = "x86_64")]
    {
        if use_avx2 {
            unsafe { simd::step(ary_pair.cur, ary_pair.nex, &config.rules[..]) };
            return;
        }
    }
    let _ = use_avx2;
    calc_next(ary_pair.nex, 1, ary_pair.cur, config);
}

fn per_nextline(current: &[St], next_cells: &mut [St], config: &Config) {
    let mid_point = current.len() / 2;
    let (first, second) = next_cells.split_at_mut(mid_point);
    rayon::join(
        || {
            calc_next(first, 1, &current[..(mid_point + 1)], config);
        },
        || {
            calc_next(second, 0, &current[(mid_point - 1)..], config);
        },
    );
}

fn parse_begin(line: &str) -> ParseState {
    if line.starts_with("state_number") {
        let v: Vec<&str> = line.split(" ").collect();
        let i: i32 = v[1].parse().unwrap();
        return ParseState::FoundState(i);
    } else if line.starts_with("rule_number") {
        let v: Vec<&str> = line.split(" ").collect();
        let i: i32 = v[1].parse().unwrap();
        return ParseState::FoundRule(i);
    }
    ParseState::Begin
}

fn parse_states(line: &str, n: i32) -> (ParseState, State) {
    let v: Vec<&str> = line.split(&['@', ','][..]).collect();

    let state = State {
        name: v[0].to_string(),
        foreground: v[1].to_string(),
        background: v[2].to_string(),
        class: v[3].to_string(),
    };

    if n == 1 {
        (ParseState::Begin, state)
    } else {
        (ParseState::FoundState(n - 1), state)
    }
}

fn parse_rules(
    line: &str,
    n: i32,
    name_idx: &std::collections::HashMap<String, usize>,
) -> (ParseState, usize, usize) {
    let (lhs, rhs) = line.split_once("->").unwrap_or((line, ""));
    let mut idx: usize = 0;
    for rule_state in lhs.split("##") {
        let i = *name_idx.get(rule_state).unwrap_or(&0);
        idx = (idx << BITS) + i;
    }
    let n_idx = *name_idx.get(rhs).unwrap_or(&0);

    if n == 1 {
        (ParseState::Begin, idx, n_idx)
    } else {
        (ParseState::FoundRule(n - 1), idx, n_idx)
    }
}

fn parse_rule_file(s: &String) -> Config {
    let mut parse_state = ParseState::Begin;
    let mut config = Config {
        states: vec![],
        rules: vec![0 as St; TBL + 2],
        defined: vec![0u64; TBL / 64],
        general: 0,
        soldier: 0,
        firing: 0,
        external: 0,
    };

    // 状態名 → 番号(規則行の各レーンを O(1) で引く。線形探索だと 300 万行で
    // 数秒かかる)。状態の宣言は規則より前に来るので、規則行に入る時点で作る。
    let mut name_idx: std::collections::HashMap<String, usize> = std::collections::HashMap::new();
    for line in s.lines() {
        parse_state = match parse_state {
            ParseState::Begin => parse_begin(&line),
            ParseState::FoundState(n) => {
                let (next_state, state) = parse_states(&line, n);
                config.states.push(state);
                next_state
            }
            ParseState::FoundRule(n) => {
                if name_idx.len() != config.states.len() {
                    name_idx = config
                        .states
                        .iter()
                        .enumerate()
                        .map(|(i, st)| (st.name.clone(), i))
                        .collect();
                }
                let next_state = if n == 1 { ParseState::Begin } else { ParseState::FoundRule(n - 1) };
                let (_, i, j) = parse_rules(&line, n, &name_idx);
                config.rules[i] = j as St;
                config.defined[i / 64] |= 1u64 << (i % 64);
                next_state
            }
        };
    }

    config
}

fn read_file(path: String) -> Result<String, String> {
    let mut file_content = String::new();

    let mut fr = fs::File::open(path)
        .map(|f| BufReader::new(f))
        .map_err(|e| e.to_string())?;

    fr.read_to_string(&mut file_content)
        .map_err(|e| e.to_string())?;

    Ok(file_content)
}

fn fired(cells: &[St], firing: usize) -> bool {
    for i in 1..cells.len() - 1 {
        if cells[i] as usize != firing {
            return false;
        }
    }
    true
}

fn new_line(n: usize, config: &Config) -> Vec<St> {
    let mut cells: Vec<St> = vec![config.soldier as St; n + 2];
    cells[0] = config.external as St;
    cells[n + 1] = config.external as St;
    cells
}

fn first_line(n: usize, config: &Config) -> Vec<St> {
    let mut cells = new_line(n, config);
    cells[1] = config.general as St;
    cells
}

// 状態名を | でつなぐ書式(色なし)。
// -d モードの出力を diff で比較しやすくするため。
fn dump_plain(cells: &[St], config: &Config) {
    let names: Vec<&str> = cells[1..cells.len() - 1]
        .iter()
        .map(|&c| config.states[c as usize].name.as_str())
        .collect();
    println!("{}", names.join("|"));
}

// dump 行を書き出す。color なら dumpln(ルールファイルの前/背景色を
// 使った ANSI 出力、1〜発火ステップまでの実セルのみ)を用いる。
fn dump_line(cells: &[St], config: &Config, color: bool) {
    if color {
        dumpln(cells, config);
        return;
    }
    dump_plain(cells, config);
}

// ── 時空図の記録(--html / --json)──────────────────────────────────────
// -d/-c が端末に出す内容(各時刻の状態行、故障区間の R:/L: 線の内容、F: 凍結行、
// sig: 注記)をそのまま構造として持ち、ブラウザで見る自己完結 HTML(viewer.html に
// JSON を埋め込む)か JSON に書き出す。行は実セル 1..=n のみ。
struct Trace {
    rows: Vec<Vec<St>>,        // rows[t][c-1] = 時刻 t のセル c の状態
    to_right: Vec<Vec<St>>,    // 故障セルの右行き線の内容(正常セルは 0 で無視)
    to_left: Vec<Vec<St>>,     // 故障セルの左行き線の内容
    frozen: Vec<Vec<bool>>,    // F: 行相当(凍結フラグまたは凍結変状態)
    notes: Vec<(usize, String)>, // (時刻, 注記): sig: 行
    header: Vec<String>,       // a1: 行などの前置き注記
    layer: Vec<Vec<String>>,   // --layer: 各時刻・各セルの層の信号(S>、<R2、~1、!w など)
}

impl Trace {
    fn new() -> Trace {
        Trace { rows: vec![], to_right: vec![], to_left: vec![], frozen: vec![], notes: vec![], header: vec![], layer: vec![] }
    }

    // frozen: 各セル(1..=n)の凍結フラグ。notes: この時刻の注記(層の信号など)
    fn push(&mut self, current: &[St], frozen: Option<&[bool]>) {
        let n = current.len() - 2;
        self.rows.push(current[1..=n].to_vec());
        self.to_right.push(vec![0; n]);
        self.to_left.push(vec![0; n]);
        self.frozen.push(match frozen {
            Some(f) => f[1..=n].to_vec(),
            None => vec![false; n],
        });
    }
}

// 規則ファイルの色は BBGGRR の 16 進(color_code と同じ解釈)。CSS の #rrggbb にする。
fn css_color(color: &str) -> String {
    if color.len() < 6 {
        return "#808080".to_string();
    }
    format!("#{}{}{}", &color[4..6], &color[2..4], &color[0..2])
}

fn json_str(s: &str) -> String {
    let mut out = String::with_capacity(s.len() + 2);
    out.push('"');
    for ch in s.chars() {
        match ch {
            '"' => out.push_str("\\\""),
            '\\' => out.push_str("\\\\"),
            '\n' => out.push_str("\\n"),
            '<' => out.push_str("\\u003c"),
            c if (c as u32) < 0x20 => out.push_str(&format!("\\u{:04x}", c as u32)),
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

fn json_rows<T: Copy>(rows: &[Vec<T>], f: impl Fn(T) -> String) -> String {
    let mut out = String::from("[");
    for (i, row) in rows.iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        out.push('[');
        for (j, &v) in row.iter().enumerate() {
            if j > 0 {
                out.push(',');
            }
            out.push_str(&f(v));
        }
        out.push(']');
    }
    out.push(']');
    out
}

// 時空図の JSON。meta は {n, faults, layer, synced, t, rule, cmd}、
// states は規則ファイルの全状態(名前・前景・背景・種別)。
fn trace_json(trace: &Trace, config: &Config, mask: &[bool], meta: &[(&str, String)]) -> String {
    let mut out = String::from("{");
    out.push_str("\"meta\":{");
    for (i, (k, v)) in meta.iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        out.push_str(&format!("{}:{}", json_str(k), v));
    }
    out.push_str("},\"states\":[");
    for (i, st) in config.states.iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        out.push_str(&format!(
            "{{\"n\":{},\"fg\":{},\"bg\":{},\"k\":{}}}",
            json_str(st.name.trim()),
            json_str(&css_color(&st.foreground)),
            json_str(&css_color(&st.background)),
            json_str(st.class.trim())
        ));
    }
    let n = mask.len().saturating_sub(2);
    let mask_json: Vec<String> = (1..=n).map(|c| if mask[c] { "1".into() } else { "0".into() }).collect();
    out.push_str(&format!("],\"mask\":[{}]", mask_json.join(",")));
    out.push_str(&format!(",\"rows\":{}", json_rows(&trace.rows, |v: St| v.to_string())));
    out.push_str(&format!(",\"toRight\":{}", json_rows(&trace.to_right, |v: St| v.to_string())));
    out.push_str(&format!(",\"toLeft\":{}", json_rows(&trace.to_left, |v: St| v.to_string())));
    if !trace.layer.is_empty() {
        out.push_str(",\"layer\":[");
        for (i, row) in trace.layer.iter().enumerate() {
            if i > 0 {
                out.push(',');
            }
            let xs: Vec<String> = row.iter().map(|s| json_str(s)).collect();
            out.push('[');
            out.push_str(&xs.join(","));
            out.push(']');
        }
        out.push(']');
    }
    out.push_str(&format!(",\"frozen\":{}", json_rows(&trace.frozen, |v: bool| if v { "1".into() } else { "0".into() })));
    out.push_str(",\"notes\":[");
    for (i, (t, text)) in trace.notes.iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        out.push_str(&format!("{{\"t\":{},\"text\":{}}}", t, json_str(text)));
    }
    out.push_str("],\"header\":[");
    for (i, text) in trace.header.iter().enumerate() {
        if i > 0 {
            out.push(',');
        }
        out.push_str(&json_str(text));
    }
    out.push(']');
    out.push('}');
    out
}

const VIEWER_HTML: &str = include_str!("../viewer.html");

// --html / --json の書き出し。HTML は viewer.html の `/*__FSSP_DATA__*/null` を
// JSON で置き換えた自己完結ファイル。
fn write_trace_outputs(
    html: &Option<String>,
    json: &Option<String>,
    trace: &Trace,
    config: &Config,
    mask: &[bool],
    meta: &[(&str, String)],
) {
    if html.is_none() && json.is_none() {
        return;
    }
    let data = trace_json(trace, config, mask, meta);
    if let Some(path) = json {
        if let Err(e) = std::fs::write(path, &data) {
            eprintln!("--json: cannot write {}: {}", path, e);
        } else {
            println!("json: {}", path);
        }
    }
    if let Some(path) = html {
        let marker = "/*__FSSP_DATA__*/null";
        if !VIEWER_HTML.contains(marker) {
            eprintln!("--html: viewer template lacks the data marker");
            return;
        }
        let page = VIEWER_HTML.replacen(marker, &data, 1);
        if let Err(e) = std::fs::write(path, page) {
            eprintln!("--html: cannot write {}: {}", path, e);
        } else {
            println!("html: {}", path);
        }
    }
}

// -d モード用: 逐次で 1 ステップごとに途中経過を出力する。
// 出力は「初期配置 + 1〜発火ステップまでの各行」になる。
// (並列ではワーカー間のトークン同期の中で全体を一つのタイミングで
//  参照できる地点がないため、ダンプモードは逐次実行にしている)
fn simulate_dump(
    current: &mut Vec<St>,
    next_cells: &mut Vec<St>,
    config: &Config,
    n: usize,
    print: bool,
    color: bool,
    mut trace: Option<&mut Trace>,
) -> usize {
    if print {
        dump_line(current, config, color);
    }
    if let Some(tr) = trace.as_deref_mut() {
        tr.push(current, None);
    }
    let mut t = 0;
    while !fired(current, config.firing) && t <= ((n << 1) - 2) {
        nextline(current, next_cells, config);
        t += 1;
        std::mem::swap(current, next_cells);
        if print {
            dump_line(current, config, color);
        }
        if let Some(tr) = trace.as_deref_mut() {
            tr.push(current, None);
        }
    }
    t
}

fn simulate<'a>(
    mut current: &'a mut [St],
    mut next_cells: &'a mut [St],
    config: &'a Config,
    n: usize,
) -> usize {
    let mut t = 0;
    while !(fired(current, config.firing) || (t > ((n << 1) - 2))) {
        nextline(current, next_cells, config);
        t += 1;
        (current, next_cells) = (next_cells, current);

        #[cfg(debug_assertions)]
        dumpln(current, config);
    }
    t
}

struct AryPair<'a> {
    cur: &'a mut [St],
    nex: &'a mut [St],
    sender: [Option<Sender<i32>>; 2],
    receiver: [Option<Receiver<i32>>; 2],
}

fn split<'a>(ary1: &'a mut [St], ary2: &'a mut [St], n: isize) -> Vec<AryPair<'a>> {
    let ary_len = ary1.len() as isize;
    let real_len = ary_len - 2;

    // 実セル(1..real_len)を各スレッドに割り当てる。
    // slice は「左隣セル + 実セル群 + 右隣セル」で構成するため、
    // 必ず slice 長 >= 3(interior に実セルが >= 1)になるようにする。
    let segments = if n > real_len { real_len } else { n };
    let chunk = ((real_len as f64 / segments as f64).ceil() as isize).max(1);

    let mut idx_ofs = 1; // 未割り当ての実セルの先頭
    let mut splitted_ary: Vec<AryPair> = vec![];

    while idx_ofs <= real_len {
        let mut cell_end = idx_ofs + chunk;
        if cell_end > real_len + 1 {
            cell_end = real_len + 1;
        }

        let start_idx = idx_ofs - 1; // 左隣セル(先頭スライスは外部セル側の 0 から)
        let end_idx = cell_end + 1; // 右隣セル

        let ptr1 = unsafe { ary1.as_mut_ptr().offset(start_idx) };
        let ptr2 = unsafe { ary2.as_mut_ptr().offset(start_idx) };

        let size = end_idx - start_idx;

        let sp_ary1 = unsafe { from_raw_parts_mut(ptr1, size as usize) };
        let sp_ary2 = unsafe { from_raw_parts_mut(ptr2, size as usize) };

        splitted_ary.push(AryPair {
            cur: sp_ary1,
            nex: sp_ary2,
            sender: [None, None],
            receiver: [None, None],
        });

        idx_ofs = cell_end;
    }

    for i in 1..splitted_ary.len() {
        let (lsend, rrecv) = channel::<i32>();
        let (rsend, lrecv) = channel::<i32>();

        splitted_ary[i - 1].sender[1] = Some(lsend);
        splitted_ary[i].receiver[0] = Some(rrecv);
        splitted_ary[i].sender[0] = Some(rsend);
        splitted_ary[i - 1].receiver[1] = Some(lrecv);
    }

    splitted_ary
}

fn par_simulate<'a>(
    cur: &'a mut [St],
    nex: &'a mut [St],
    config: &'a Config,
    n: usize,
    use_avx2: bool,
) {
    let ary;
    if n > 100 {
        ary = split(cur, nex, rayon::current_num_threads() as isize);
    } else {
        ary = split(cur, nex, 2);
    }

    // 一斉射撃の最適ステップ数。正しい解は 2n-2 が下限で必ずここで全セルが
    // 発火するので、全セグメントを同じ回数だけ回し、判定は最後に全体で 1 回行う。
    // セグメント単位で fired() を見て早期離脱させると、先に自分の範囲が
    // 全発火した側がトークン交換をやめてしまい、隣が recv で詰まって
    // RecvError で panic する(同期しないルールセットで発生)。
    // 2n-2 は常に偶数なので、swap 回数が偶数に戻り最終状態は cur 側に載る。
    let steps = (n << 1) - 2;

    ary.into_par_iter().for_each(|mut ary_pair| {
        for _ in 0..steps {
            nextline_par(&mut ary_pair, config, use_avx2);

            for sender in &ary_pair.sender {
                if let Some(ref s) = sender {
                    s.send(0).unwrap();
                };
            }

            for receiver in &ary_pair.receiver {
                if let Some(ref r) = receiver {
                    r.recv().unwrap();
                };
            }

            (ary_pair.cur, ary_pair.nex) = (ary_pair.nex, ary_pair.cur);
        }
    });
}

// 故障区間。1 始まり inclusive (start, end)、昇順・非重複・隣接を統合済み。
// (Fault-Tolerant FSSP SPEC.md / Umeo 2004 §2.3.1 の defective segment に対応)
struct FaultSpec {
    segments: Vec<(usize, usize)>,
}

fn parse_fault_spec(spec: &str, n: usize) -> Result<FaultSpec, String> {
    if spec.trim().is_empty() {
        return Err("empty fault spec".to_string());
    }

    let mut tokens: Vec<(usize, usize)> = vec![];
    for token in spec.split(',') {
        let token = token.trim();
        let (left, right) = match token.split_once('-') {
            Some((l, r)) => (l, r),
            None => (token, token),
        };
        let (a, b) = match (left.parse::<usize>(), right.parse::<usize>()) {
            (Ok(a), Ok(b)) => (a, b),
            _ => return Err(format!("invalid fault segment: {}", token)),
        };
        if a == 0 || b > n {
            return Err(format!("cell position out of range 1..{}: {}", n, token));
        }
        if a > b {
            return Err(format!("invalid fault segment (end < start): {}", token));
        }
        tokens.push((a, b));
    }

    tokens.sort_unstable();

    for pair in tokens.windows(2) {
        if pair[1].0 <= pair[0].1 {
            return Err(format!(
                "overlapping fault segments: {}-{} and {}-{}",
                pair[0].0, pair[0].1, pair[1].0, pair[1].1
            ));
        }
    }

    // 隣接(接触)する区間は同じ故障区間なので統合する。-f 3,4 は -f 3-4 と等価。
    // 統合しないと間に空の正常区間が挟まり I_i / D_i の構造分析が壊れる。
    let mut segments: Vec<(usize, usize)> = vec![];
    for &(a, b) in &tokens {
        match segments.last_mut() {
            // 直前の区間と接触していれば 1 つの故障区間に統合する
            Some(last) if last.1 + 1 >= a => last.1 = last.1.max(b),
            _ => segments.push((a, b)),
        }
    }

    // 論文 §2.3.1: 配列は両端に正常区間を持つ配列に限って調べられる(一般性を
    // 失わない制限)。将軍は左端のセル 1 なので、セル 1 と n は正常でなければならない。
    let first = segments.first().unwrap();
    let last = segments.last().unwrap();
    if first.0 == 1 {
        return Err("cell 1 (general) must be intact".to_string());
    }
    if last.1 == n {
        return Err(format!("cell {} (right end) must be intact", n));
    }

    Ok(FaultSpec { segments })
}

// 故障セルのマスク(0..=n+1、壁込み)
fn fault_mask(spec: &FaultSpec, n: usize) -> Vec<bool> {
    let mut mask = vec![false; n + 2];
    for &(a, b) in &spec.segments {
        for c in a..=b {
            mask[c] = true;
        }
    }
    mask
}

// 凍結/解凍の制御信号(--inject、Lemma 1 の検証用)
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Ctrl {
    None,
    Freeze,
    Thaw,
}

const USAGE: &str = "usage: fssp -r <rulefile> [-s size] [-d] [-c] [--html out.html] [--json out.json]\n       fssp -r <rulefile> -s size -f faults --layer --lrule <layer rules> [-d] [--html ...]\n       fssp -r <rulefile> --layer --lrule <layer rules> --layer-sweep p,nmax\n       fssp -r <rulefile> --layer --lrule <layer rules> --layer-random pmin,pmax,count,nmax,seed\n       fssp -r <rulefile> -s size --lemma1";

const HELP: &str = concat!(
    "  -r, --rule <file>     素の FSSP 規則表(必須)\n",
    "  -s, --size <n>        セル数(既定 10)\n",
    "  -d, --dump            1 ステップごとの途中経過を出力(--layer では 2 行目に層の信号)\n",
    "  -c, --color           -d を ANSI 色付きに(-d を兼ねる。--layer 以外)\n",
    "  --html <file>         時空図ビューア(自己完結 HTML)を書き出す\n",
    "  --json <file>         時空図の JSON を書き出す\n",
    "  --layer               耐故障(層方式、Umeo A3)。--lrule で層の規則ファイル\n",
    "  --lrule <file>        層の規則ファイル(例: ../layer-a3.lay.txt)\n",
    "  -f, --fault <spec>    故障セル(1 始まり、a-b と , 区切り)。--layer と使う\n",
    "  -t, --steps <k>       --layer のステップ上限\n",
    "  --inject <k@c@t>      凍結/解凍の制御信号(freeze|thaw@セル@時刻、--layer、検証用)\n",
    "  --layer-sweep p,nmax  A3 の条件を満たす全配置を調べる\n",
    "  --layer-random pmin,pmax,count,nmax,seed  ランダム配置を調べる\n",
    "  --layer-a2 nmax       p=1 の全配置(n_1>=2)を 2n-2 で判定し、領域ごとに集計(卒論 A_2 の検証)\n",
    "  --layer-a2p p,nmax[,csv]  一般の p の全配置(n_i>=2, i<=p)を 2n-2 で判定(csv に配置ごとの結果)\n",
    "  --lemma1              Lemma 1(凍結・解凍の遅延同期)を全行照合する\n",
);

fn usage_exit(msg: &str) -> ! {
    if !msg.is_empty() {
        eprintln!("{}", msg);
    }
    eprintln!("{}", USAGE);
    std::process::exit(1);
}

fn main() {
    let args: Vec<String> = env::args().collect();

    let mut dump_mode = false;
    let mut color_mode = false;
    let mut layer_mode = false;
    let mut la2_arg: Option<String> = None;
    let mut la2p_arg: Option<String> = None;
    let mut lemma1_mode = false;
    let mut size_arg: Option<usize> = None;
    let mut rule_arg: Option<String> = None;
    let mut fault_arg: Option<String> = None;
    let mut steps_arg: Option<usize> = None;
    let mut html_arg: Option<String> = None;
    let mut json_arg: Option<String> = None;
    let mut lrule_arg: Option<String> = None;
    let mut lsweep_arg: Option<String> = None;
    let mut lrandom_arg: Option<String> = None;
    let mut injections: Vec<(Ctrl, usize, usize)> = vec![];

    let mut i = 1;
    while i < args.len() {
        let opt = args[i].as_str();
        match opt {
            "-d" | "--dump" => dump_mode = true,
            "-c" | "--color" => {
                color_mode = true;
                dump_mode = true;
            }
            "--layer" => layer_mode = true,
            "--lemma1" => lemma1_mode = true,
            "-h" | "--help" => {
                println!("{}\n\n{}", USAGE, HELP);
                std::process::exit(0);
            }
            "-r" | "--rule" | "-s" | "--size" | "-f" | "--fault" | "-t" | "--steps" | "--html" | "--json"
            | "--lrule" | "--layer-sweep" | "--layer-random" | "--layer-a2" | "--layer-a2p" | "--inject" => {
                i += 1;
                let value = match args.get(i) {
                    Some(v) => v.clone(),
                    None => usage_exit(&format!("{}: missing value", opt)),
                };
                match opt {
                    "-r" | "--rule" => rule_arg = Some(value),
                    "-s" | "--size" => match value.parse::<usize>() {
                        Ok(k) if k > 0 => size_arg = Some(k),
                        _ => usage_exit(&format!("{}: invalid size: {}", opt, value)),
                    },
                    "-f" | "--fault" => fault_arg = Some(value),
                    "-t" | "--steps" => match value.parse::<usize>() {
                        Ok(k) if k > 0 => steps_arg = Some(k),
                        _ => usage_exit(&format!("{}: invalid steps: {}", opt, value)),
                    },
                    "--html" => html_arg = Some(value),
                    "--json" => json_arg = Some(value),
                    "--lrule" => lrule_arg = Some(value),
                    "--layer-sweep" => lsweep_arg = Some(value),
                    "--layer-random" => lrandom_arg = Some(value),
                    "--layer-a2" => la2_arg = Some(value),
                    "--layer-a2p" => la2p_arg = Some(value),
                    _ => {
                        // --inject kind@cell@time
                        let parts: Vec<&str> = value.split('@').collect();
                        if parts.len() != 3 {
                            usage_exit(&format!("--inject: expect kind@cell@time: {}", value));
                        }
                        let kind = match parts[0] {
                            "freeze" | "f" => Ctrl::Freeze,
                            "thaw" | "t" => Ctrl::Thaw,
                            k => usage_exit(&format!("--inject: invalid kind (freeze|thaw): {}", k)),
                        };
                        match (parts[1].parse::<usize>(), parts[2].parse::<usize>()) {
                            (Ok(c), Ok(t)) if c >= 1 => injections.push((kind, c, t)),
                            _ => usage_exit(&format!("--inject: invalid cell or time: {}", value)),
                        }
                    }
                }
            }
            _ => usage_exit(&format!("unknown option: {}", opt)),
        }
        i += 1;
    }

    let cell_size = size_arg.unwrap_or(10);
    let rule_file = match rule_arg {
        Some(path) => path,
        None => usage_exit("rule file is not specified"),
    };
    let s = match read_file(rule_file.clone()) {
        Ok(s) => s,
        Err(e) => usage_exit(&format!("fail to read file {}: {}", rule_file, e)),
    };
    let mut config = parse_rule_file(&s);
    for (i, state) in config.states.iter().enumerate() {
        match state.class.as_str() {
            "general" => config.general = i,
            "soldier" => config.soldier = i,
            "external" => config.external = i,
            "firing" => config.firing = i,
            _ => {}
        }
    }

    // --lemma1: セル機能(凍結時に左隣を保存)で Lemma 1 を全行照合する。
    // 凍結時刻 t1 = 0..n−2、Δt = 1..12 の全組(t1 >= n−1 では凍結波が左端に届く前に
    // 素の実行が発火するので Lemma 1 の対象外)。
    if lemma1_mode {
        let n = cell_size;
        let (mut ok, mut ng) = (0, 0);
        for t1 in 0..(n.max(2) - 1) {
            for dt in 1..=12 {
                match layer::lemma1(&config, n, t1, dt) {
                    Ok(_) => ok += 1,
                    Err(e) => {
                        ng += 1;
                        println!("FAIL n={} t1={} dt={}: {}", n, t1, dt, e);
                    }
                }
            }
        }
        println!("lemma1: n={} ok={} fail={}", n, ok, ng);
        std::process::exit(if ng == 0 { 0 } else { 1 });
    }

    let want_trace = html_arg.is_some() || json_arg.is_some();

    // --layer: 層方式(Umeo A3、注入ゼロ)。故障セルは基底に対して壁。
    if layer_mode || fault_arg.is_some() || !injections.is_empty() {
        if !layer_mode {
            usage_exit("-f / --inject need --layer");
        }
        let lr = match lrule_arg.as_ref() {
            None => layer::LayerRules::empty(),
            Some(path) => {
                let text = match read_file(path.clone()) {
                    Ok(t) => t,
                    Err(e) => usage_exit(&format!("--lrule: {}", e)),
                };
                match layer::LayerRules::parse(&text) {
                    Ok(lr) => lr,
                    Err(e) => usage_exit(&format!("--lrule {}: {}", path, e)),
                }
            }
        };
        if let Some(spec) = lrandom_arg.as_ref() {
            let v: Vec<usize> = spec.split(',').filter_map(|x| x.trim().parse().ok()).collect();
            if v.len() != 5 {
                usage_exit(&format!("--layer-random: expect pmin,pmax,count,nmax,seed: {}", spec));
            }
            let start = Instant::now();
            let (total, fails) = layer::random(&config, &lr, v[0], v[1], v[2], v[3], v[4] as u64);
            for f in fails.iter().take(20) {
                println!("FAIL {}", f);
            }
            println!(
                "layer-random: p={}..{} n<={} seed={} layouts={} ok={} fail={} ({:.1}s)",
                v[0], v[1], v[3], v[4], total, total - fails.len(), fails.len(), start.elapsed().as_secs_f64()
            );
            std::process::exit(if fails.is_empty() { 0 } else { 1 });
        }
        if let Some(spec) = la2p_arg.as_ref() {
            let v: Vec<&str> = spec.split(',').collect();
            if v.len() < 2 {
                usage_exit(&format!("--layer-a2p: expect p,nmax[,csv]: {}", spec));
            }
            let p: usize = v[0].trim().parse().unwrap_or_else(|_| usage_exit("--layer-a2p: bad p"));
            let nmax: usize = v[1].trim().parse().unwrap_or_else(|_| usage_exit("--layer-a2p: bad nmax"));
            let start = Instant::now();
            let res = layer::sweep_a2p(&config, &lr, p, nmax);
            // 領域 U: 全ての i <= p で n_i > m_i(Umeo の範囲)、それ以外を E とする
            let mut cnt = std::collections::BTreeMap::new();
            let mut csv = String::from("layout,n,result\n");
            let mut shown = 0;
            for (lay, r) in &res {
                let n: usize = lay.iter().sum();
                let ok = matches!(r, Ok(t) if *t == 2 * n - 2);
                let umeo = (0..p).all(|i| lay[2 * i] > lay[2 * i + 1]);
                let region = if umeo { "U" } else { "E" };
                let e = cnt.entry(region).or_insert((0usize, 0usize));
                if ok { e.0 += 1 } else { e.1 += 1 }
                let rs = match r {
                    Ok(t) if *t == 2 * n - 2 => "ok".to_string(),
                    Ok(t) => format!("late t={}", t),
                    Err(e) => e.clone(),
                };
                csv.push_str(&format!("{},{},{}\n", lay.iter().map(|x| x.to_string()).collect::<Vec<_>>().join(" "), n, rs));
                if !ok && umeo && shown < 10 {
                    shown += 1;
                    println!("FAIL {:?} region U: {} (want {})", lay, rs, 2 * n - 2);
                }
            }
            for (k, (ok, ng)) in &cnt {
                println!("region {}: ok={} fail={}", k, ok, ng);
            }
            if v.len() >= 3 {
                std::fs::write(v[2].trim(), csv).unwrap_or_else(|e| usage_exit(&format!("--layer-a2p: write csv: {}", e)));
            }
            println!("layer-a2p: p={} n<={} layouts={} ({:.1}s)", p, nmax, res.len(), start.elapsed().as_secs_f64());
            std::process::exit(0);
        }
        if let Some(spec) = la2_arg.as_ref() {
            let nmax: usize = spec.trim().parse().unwrap_or_else(|_| usage_exit(&format!("--layer-a2: expect nmax: {}", spec)));
            let start = Instant::now();
            let res = layer::sweep_a2(&config, &lr, nmax);
            // 領域: U = n_1 > m_1(Umeo A1 の範囲)、T = n_1 <= m_1 かつ n_2 >= m_1 − n_1(卒論の条件)、
            // X = それ以外(n_1 <= m_1 かつ n_2 < m_1 − n_1)
            let mut cnt = std::collections::BTreeMap::new();
            // Δ = m_1 − n_1 ごとに、失敗した n_2 の最大値(これより大きい n_2 は全て成功か)
            let mut worst: std::collections::BTreeMap<usize, (usize, usize)> = std::collections::BTreeMap::new();
            let mut shown = 0;
            for (n1, m1, n2, r) in &res {
                let n = n1 + m1 + n2;
                let ok = matches!(r, Ok(t) if *t == 2 * n - 2);
                let region = if n1 > m1 { "U" } else if *n2 + n1 >= *m1 { "T" } else { "X" };
                let e = cnt.entry(region).or_insert((0usize, 0usize));
                if ok { e.0 += 1 } else { e.1 += 1 }
                if n1 <= m1 {
                    let d = m1 - n1;
                    let w = worst.entry(d).or_insert((0, 0));
                    if !ok { w.0 = w.0.max(*n2) } else { w.1 += 1 }
                }
                if !ok && region != "X" && shown < 15 {
                    shown += 1;
                    println!("FAIL [{} {} {}] region {}: {:?} (want {})", n1, m1, n2, region, r, 2 * n - 2);
                }
            }
            // n_1 <= m_1 の配置を、予想した条件 ceil(n_2/2) >= ceil(d/2) + 2 で分けて照合する
            let mut pred = [[0usize; 2]; 2]; // [予想 成功/失敗][実際 成功/失敗]
            for (n1, m1, n2, r) in &res {
                if n1 > m1 {
                    continue;
                }
                let n = n1 + m1 + n2;
                let ok = matches!(r, Ok(t) if *t == 2 * n - 2);
                let d = m1 - n1;
                let p_ok = (n2 + 1) / 2 >= (d + 1) / 2 + 2;
                pred[if p_ok { 0 } else { 1 }][if ok { 0 } else { 1 }] += 1;
            }
            println!(
                "n1<=m1 vs predicted ceil(n2/2)>=ceil(d/2)+2: predicted pass -> ok={} fail={}; predicted fail -> ok={} fail={}",
                pred[0][0], pred[0][1], pred[1][0], pred[1][1]
            );
            for (k, (ok, ng)) in &cnt {
                println!("region {}: ok={} fail={}", k, ok, ng);
            }
            println!("n1<=m1, by d=m1-n1: largest failing n2 (all larger n2 pass up to nmax)");
            for (d, (w, _)) in &worst {
                if *d <= 12 {
                    println!("  d={:2}: largest failing n2 = {}", d, w);
                }
            }
            println!("layer-a2: n<={} layouts={} ({:.1}s)", nmax, res.len(), start.elapsed().as_secs_f64());
            std::process::exit(0);
        }
        if let Some(spec) = lsweep_arg.as_ref() {
            let v: Vec<usize> = spec.split(',').filter_map(|x| x.trim().parse().ok()).collect();
            if v.len() != 2 {
                usage_exit(&format!("--layer-sweep: expect p,nmax: {}", spec));
            }
            let start = Instant::now();
            let (total, fails) = layer::sweep(&config, &lr, v[0], v[1]);
            for f in fails.iter().take(20) {
                println!("FAIL {}", f);
            }
            println!(
                "layer-sweep: p={} n<={} layouts={} ok={} fail={} ({:.1}s)",
                v[0], v[1], total, total - fails.len(), fails.len(), start.elapsed().as_secs_f64()
            );
            std::process::exit(if fails.is_empty() { 0 } else { 1 });
        }
        let mask = match fault_arg.as_ref() {
            None => vec![false; cell_size + 2],
            Some(spec) => match parse_fault_spec(spec, cell_size) {
                Ok(f) => fault_mask(&f, cell_size),
                Err(e) => usage_exit(&format!("--fault: {}", e)),
            },
        };
        for &(_, c, _) in &injections {
            if c > cell_size {
                usage_exit(&format!("--inject: cell out of range 1..{}: {}", cell_size, c));
            }
        }
        let p = {
            let mut p = 0;
            for c in 1..=cell_size {
                if mask[c] && !mask[c - 1] {
                    p += 1;
                }
            }
            p
        };
        let cap = steps_arg.unwrap_or(4 * cell_size + 2 * p + 64);
        let mut trace = Trace::new();
        let res = layer::run(
            &config,
            &lr,
            cell_size,
            &mask,
            &injections,
            cap,
            dump_mode,
            if want_trace { Some(&mut trace) } else { None },
        );
        let (synced, t) = match &res {
            Ok(t) => {
                println!("SYNCED (intact cells) at t={} (2n-2+p = {})", t, 2 * cell_size - 2 + p);
                (true, *t)
            }
            Err(e) => {
                println!("NOT SYNCED: {}", e);
                (false, trace.rows.len().saturating_sub(1))
            }
        };
        if want_trace {
            let meta: Vec<(&str, String)> = vec![
                ("n", cell_size.to_string()),
                ("faults", json_str(fault_arg.as_deref().unwrap_or(""))),
                ("layer", json_str(lrule_arg.as_deref().unwrap_or(""))),
                ("synced", synced.to_string()),
                ("t", t.to_string()),
                ("rule", json_str(&rule_file)),
                ("cmd", json_str(&args[1..].join(" "))),
            ];
            write_trace_outputs(&html_arg, &json_arg, &trace, &config, &mask, &meta);
        }
        std::process::exit(if synced { 0 } else { 1 });
    }

    // 故障なしの通常の FSSP(並列実行。-d / --html では逐次)
    #[cfg(target_arch = "x86_64")]
    let use_avx2 = is_x86_feature_detected!("avx2");
    #[cfg(not(target_arch = "x86_64"))]
    let use_avx2 = false;

    let mut current = first_line(cell_size, &config);
    let mut next_cells = new_line(cell_size, &config);

    let start = Instant::now();
    let end;

    if dump_mode || want_trace {
        let mut trace = Trace::new();
        let t = simulate_dump(
            &mut current,
            &mut next_cells,
            &config,
            cell_size,
            dump_mode,
            color_mode,
            if want_trace { Some(&mut trace) } else { None },
        );
        end = start.elapsed();
        let synced = fired(&current, config.firing);
        if !synced {
            println!("NOT SYNCED");
        }
        if want_trace {
            let mask = vec![false; cell_size + 2];
            let meta: Vec<(&str, String)> = vec![
                ("n", cell_size.to_string()),
                ("faults", json_str("")),
                ("layer", json_str("")),
                ("synced", synced.to_string()),
                ("t", t.to_string()),
                ("rule", json_str(&rule_file)),
                ("cmd", json_str(&args[1..].join(" "))),
            ];
            write_trace_outputs(&html_arg, &json_arg, &trace, &config, &mask, &meta);
        }
    } else {
        #[cfg(debug_assertions)]
        dumpln(&current, &config);

        par_simulate(&mut current[..], &mut next_cells[..], &config, cell_size, use_avx2);

        if !fired(&current, config.firing) {
            println!("NOT SYNCED");
        }

        end = start.elapsed();

        #[cfg(debug_assertions)]
        dumpln(&current, &config);
    }

    println!("time: {}.{:03}s", end.as_secs(), end.subsec_nanos() / 1_000_000);
}

#[cfg(test)]
mod probe_tests {
    use super::*;

    #[test]
    fn waksman_rule_index_check() {
        let s = read_file("../waksman-slim.rul.txt".to_string()).unwrap();
        let mut config = parse_rule_file(&s);
        for (i, state) in config.states.iter().enumerate() {
            match state.class.as_str() {
                "general" => config.general = i,
                "soldier" => config.soldier = i,
                "external" => config.external = i,
                "firing" => config.firing = i,
                _ => {}
            }
        }
        assert_eq!(config.general, 5, "P0 index");
        assert_eq!(config.external, 15, "www index");
        let got = nextcell(config.external as St, config.general as St, config.soldier as St, &config);
        assert_eq!(got as usize, config.general, "rule (www,P0,Q) must yield P0");
    }

    #[test]
    fn waksman_full_firing_seq() {
        use std::time::Instant;
        let s = read_file("../waksman-slim.rul.txt".to_string()).unwrap();
        let mut config = parse_rule_file(&s);
        for (i, state) in config.states.iter().enumerate() {
            match state.class.as_str() {
                "general" => config.general = i,
                "soldier" => config.soldier = i,
                "external" => config.external = i,
                "firing" => config.firing = i,
                _ => {}
            }
        }
        let _ = Instant::now();
        let mut cur = first_line(5, &config);
        let mut nex = new_line(5, &config);
        let mut t = 0;
        while !fired(&cur, config.firing) && t <= 2 * 5 - 2 {
            nextline(&mut cur, &mut nex, &config);
            std::mem::swap(&mut cur, &mut nex);
            t += 1;
        }
        assert_eq!(t, 8, "fires at 2n-2");
    }
}

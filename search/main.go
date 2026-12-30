// 5状態 最小時間FSSP の遅延評価バックトラック探索（試作）。
// 長さ n=2..N の全ラインが時刻 2n-2 で同時発火する「部分ルール」を数え上げる。
// 部分ルール = シミュレーション中に実際に現れた近傍だけを定めたルール。
package main

import (
	"flag"
	"fmt"
	"os"
	"strings"
	"time"
)

const (
	Q, G, A, B, F, X = 0, 1, 2, 3, 4, 5 // X = 境界 '#'
	NONE             = -1
)

var name = "QGABF#"

// 近傍 (l,c,r): l,r ∈ {Q,G,A,B,#}, c ∈ {Q,G,A,B}
func key(l, c, r int) int {
	if l == X {
		l = 4
	}
	if r == X {
		r = 4
	}
	return (l*4+c)*5 + r
}

func keyStr(k int) string {
	l, c, r := k/20, (k/5)%4, k%5
	m := func(x int) byte {
		if x == 4 {
			return '#'
		}
		return name[x]
	}
	return string([]byte{m(l), name[c], m(r)})
}

var (
	rule    [100]int8
	maxN    int
	symAB   bool
	nodes   int64
	leaves  int64
	defined int
	defHist [101]int64
	cur     []int8
	nxt     []int8
	firstLeaf []int8
)

const (
	rOK = iota
	rFAIL
	rNEED
)

// 全ラインをシミュレートし、最初に未定義の近傍に出会ったらその近傍を返す。
func check() (res int, k int, final bool) {
	for n := 2; n <= maxN; n++ {
		T := 2*n - 2
		c := cur[:n+2]
		x := nxt[:n+2]
		c[0], c[n+1] = X, X
		x[0], x[n+1] = X, X
		c[1] = G
		for i := 2; i <= n; i++ {
			c[i] = Q
		}
		for t := 1; t <= T; t++ {
			for i := 1; i <= n; i++ {
				kk := key(int(c[i-1]), int(c[i]), int(c[i+1]))
				v := rule[kk]
				if v == NONE {
					return rNEED, kk, t == T
				}
				if (t < T) == (v == F) {
					return rFAIL, 0, false
				}
				x[i] = v
			}
			c, x = x, c
		}
	}
	return rOK, 0, false
}

func usedA() bool {
	for _, v := range rule {
		if v == A || v == B {
			return true
		}
	}
	return false
}

func dfs() {
	nodes++
	res, k, final := check()
	switch res {
	case rFAIL:
		return
	case rOK:
		leaves++
		defHist[defined]++
		if firstLeaf == nil {
			firstLeaf = make([]int8, 100)
			copy(firstLeaf, rule[:])
		}
		return
	}
	defined++
	if final {
		rule[k] = F
		dfs()
	} else {
		ua := usedA()
		for v := int8(Q); v <= B; v++ {
			if symAB && v == B && !ua {
				continue // A/B 入れ替え対称性: 最初に現れる補助状態は A とする
			}
			rule[k] = v
			dfs()
		}
	}
	rule[k] = NONE
	defined--
}

func main() {
	flag.IntVar(&maxN, "N", 8, "長さ 2..N を同期させる")
	flag.BoolVar(&symAB, "sym", true, "A/B 対称性で枝刈り")
	from := flag.Int("from", 0, "指定時は from..N を順に実行")
	flag.Parse()
	cur = make([]int8, 600)
	nxt = make([]int8, 600)
	lo := maxN
	if *from > 0 {
		lo = *from
	}
	hi := maxN
	for N := lo; N <= hi; N++ {
		maxN = N
		for i := range rule {
			rule[i] = NONE
		}
		rule[key(Q, Q, Q)] = Q
		rule[key(Q, Q, X)] = Q
		nodes, leaves, firstLeaf = 0, 0, nil
		defHist = [101]int64{}
		st := time.Now()
		dfs()
		minD, maxD := -1, 0
		for d, c := range defHist {
			if c > 0 {
				if minD < 0 {
					minD = d
				}
				maxD = d
			}
		}
		fmt.Printf("N=%2d  nodes=%12d  solutions(partial rules)=%12d  defined=%d..%d  %.2fs\n",
			N, nodes, leaves, minD+2, maxD+2, time.Since(st).Seconds())
		if leaves == 0 {
			fmt.Println("  -> 解なし: 5状態では 2..N を最小時間で同期できない")
			os.Exit(0)
		}
		_ = strings.Builder{}
	}
}

"""lcs 算法自测：暴力枚举所有最优配对做交叉验证。"""
import itertools
import os
import random
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))
from lcs import (  # noqa: E402
    analyze, doubt_solutions, baseline_solution, validate_pins, PinError,
    _forward_table, _backward_table)


def brute_force_optimal_pairs(a, b, pins=frozenset()):
    """枚举全部可行同字配对集合，返回 (最大配对数, 所有最优配对集合的集合)。

    pins 为强制包含的钉定（已保证合法），非钉定边只能落在钉定切出的各段内。
    """
    pins = sorted(pins)
    # 钉定切出的独立段
    bounds = []
    prev_i, prev_j = 0, 0
    for pi, pj in pins:
        bounds.append((prev_i, pi, prev_j, pj))
        prev_i, prev_j = pi + 1, pj + 1
    bounds.append((prev_i, len(a), prev_j, len(b)))

    segment_edges = []
    for i0, i1, j0, j1 in bounds:
        edges = [(i, j) for i in range(i0, i1) for j in range(j0, j1)
                 if a[i] == b[j]]
        segment_edges.append(edges)

    best_len, best = len(pins), []

    def feasible(combo):
        pj, used_i, used_j = -1, set(), set()
        for i, j in combo:
            if j <= pj or i in used_i or j in used_j:
                return False
            pj, used_i, used_j = j, used_i | {i}, used_j | {j}
        return True

    def recurse(seg_idx, chosen):
        nonlocal best_len, best
        if seg_idx == len(segment_edges):
            full = frozenset(chosen) | frozenset(pins)
            if len(full) > best_len:
                best_len, best = len(full), [full]
            elif len(full) == best_len:
                best.append(full)
            return
        edges = segment_edges[seg_idx]
        for r in range(len(edges), -1, -1):
            for combo in itertools.combinations(edges, r):
                if feasible(chosen + list(combo)):
                    recurse(seg_idx + 1, chosen + list(combo))
            # 该段长度 r 只要有一个可行组合就不必再试更短的（不影响全局最优枚举，
            # 但为完整性这里仍遍历全部 r；段很小，成本可接受）

    recurse(0, [])
    return best_len, best


def check(a, b, pins=None, label=''):
    pins = validate_pins(a, b, pins or [])
    res = analyze(a, b, pins)
    best_len, all_best = brute_force_optimal_pairs(a, b, frozenset(pins))
    assert res['total'] == best_len, (label, res['total'], best_len)
    intersection = frozenset.intersection(*all_best)
    assert res['certain'] == intersection, (
        label, 'certain mismatch', res['certain'], intersection)
    union = frozenset.union(*all_best)
    assert res['candidates'] == union - intersection, (
        label, 'candidate mismatch', res['candidates'], union - intersection)
    # 默认解必须是最优解
    base = frozenset(baseline_solution(a, b, pins))
    assert base in all_best, (label, 'baseline not optimal')
    # 每个疑字的两份配法都必须真实最优且体现差异
    doubt_idx = set(res['row_candidates']) | set(res['col_candidates'])
    for idx in set(res['row_candidates']):
        out = doubt_solutions(a, b, pins, 'L', idx)
        assert out and len(out['options']) == 2, label
        for opt in out['options']:
            assert frozenset(opt['pairs']) in all_best, (
                label, 'L', idx, opt['pairs'], sorted(map(sorted, all_best)))
        p1, p2 = frozenset(out['options'][0]['pairs']), \
            frozenset(out['options'][1]['pairs'])
        assert p1 != p2
        partners1 = {j for i, j in p1 if i == idx}
        partners2 = {j for i, j in p2 if i == idx}
        assert (partners1 != partners2 or not partners2
                or (partners1 == partners2 and p1 != p2)), (label, idx)
    for idx in set(res['col_candidates']):
        out = doubt_solutions(a, b, pins, 'R', idx)
        assert out and len(out['options']) == 2
        for opt in out['options']:
            assert frozenset(opt['pairs']) in all_best
        p1, p2 = frozenset(out['options'][0]['pairs']), \
            frozenset(out['options'][1]['pairs'])
        assert p1 != p2
        partners1 = {i for i, j in p1 if j == idx}
        partners2 = {i for i, j in p2 if j == idx}
        assert (partners1 != partners2 or not partners2
                or (partners1 == partners2 and p1 != p2)), (label, idx)
    print(f"OK  {label or (a+'/'+b)}  L={best_len} 最优解数={len(all_best)} "
          f"确定={len(res['certain'])} 疑对={len(res['candidates'])}")


def test_pin_errors():
    a, b = '甲乙甲', '甲甲乙'
    for bad, reason in [
        ([(0, 0), (2, 0)], '共字'),
        ([(0, 1), (2, 0)], '交叉'),
        ([(1, 0)], '异字'),
        ([(9, 0)], '越界'),
    ]:
        try:
            validate_pins(a, b, bad)
        except PinError:
            pass
        else:
            raise AssertionError(f'应拒绝 {reason}')
    # 合法钉定后，钉对必须进入 certain
    res = analyze('甲乙甲', '甲甲乙', [(2, 1)])
    assert (2, 1) in res['certain']
    assert res['total'] == 2
    print('OK  钉定校验（共字/交叉/异字/越界）与钉对入确定集')


def test_perf():
    rng = random.Random(42)
    a = ''.join(rng.choice('道德之天') for _ in range(2000))
    b = ''.join(rng.choice('道德之天') for _ in range(2000))
    t0 = time.time()
    res = analyze(a, b, [])
    dt = time.time() - t0
    t1 = time.time()
    doubt_solutions(a, b, [], 'L', 0)
    dt2 = time.time() - t1
    print(f'PERF 2000x2000 分析 {dt:.2f}s 疑问解 {dt2:.2f}s '
          f'L={res["total"]} 确定={len(res["certain"])}')
    assert dt < 15 and dt2 < 2


if __name__ == '__main__':
    cases = [
        ('道可道非常道', '道可道常道', [], '漏字'),
        ('aaa', 'aa', [], '重字 aaa/aa'),
        ('aaaa', 'aaaa', [], '全重字'),
        ('ab', 'ba', [], 'ab/ba 无确定对'),
        ('abcab', 'abc', [], '重复后缀'),
        ('abab', 'baba', [], '交错重字'),
        ('', 'abc', [], '空录文'),
        ('abc', '', [], '空录文2'),
        ('甲乙丙甲乙', '乙甲乙丙', [], '汉字重字'),
        ('道可道', '道可道', [(0, 0)], '带钉定'),
        ('aabbaa', 'abab', [(0, 0)], '钉定分段'),
    ]
    random.seed(7)
    for _ in range(25):
        la = random.randint(0, 8)
        lb = random.randint(0, 8)
        a = ''.join(random.choice('abc') for _ in range(la))
        b = ''.join(random.choice('abc') for _ in range(lb))
        cases.append((a, b, [], f'随机 {a}/{b}'))
    for a, b, pins, label in cases:
        check(a, b, pins, label)
    test_pin_errors()
    test_perf()
    print('\n全部算法自测通过')

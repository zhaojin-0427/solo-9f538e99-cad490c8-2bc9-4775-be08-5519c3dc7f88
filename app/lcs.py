"""同字配对核心算法。

问题模型：两份无标点录文 A、B（字符序列），同字且保持字序的配对
等价于公共子序列。要求：

1. 保留全部人工钉定的同字对（pins）。合法 pins 互不共字、互不交叉，
   它们把两份文本切成若干独立段，段内做 LCS；
2. 在所有最优配对（总配对数最大）中，统计每个“配对层级”出现的字对，
   某一层级只有唯一一个字对时，它才被每一种最优配法包含 —— 标为确定；
3. 其余能出现在某条最优路径上的字对均为疑字候选，可生成两条最优配法，
   展示该字配到不同位置、或在其中一份落空。

DP 表用 array('I') 存储（单卷每侧上限 2000 字，LCS 长度 <= 2000；
uint32 留足余量），2000x2000 的正/反向两张表约占 32MB。
"""

from array import array

MAX_LEN = 2000


class PinError(ValueError):
    """钉定不合法时抛出，message 可直接展示给用户。"""


def _forward_table(a, b):
    """f[i*(n+1)+j] = a[:i] 与 b[:j] 的 LCS 长度（标准正向 DP）。"""
    m, n = len(a), len(b)
    w = n + 1
    f = array('I', [0]) * ((m + 1) * w)
    for i in range(m):
        ai = a[i]
        base = i * w
        nb = base + w
        for j in range(n):
            if ai == b[j]:
                v = f[base + j] + 1  # f[i][j] + 1
            else:
                up = f[base + (j + 1)]   # f[i][j+1]
                left = f[nb + j]         # f[i+1][j]
                v = up if up >= left else left
            f[nb + (j + 1)] = v
    return f


def _backward_table(a, b):
    """g[i*(n+1)+j] = a[i:] 与 b[j:] 的 LCS 长度（反向 DP）。"""
    m, n = len(a), len(b)
    w = n + 1
    g = array('I', [0]) * ((m + 1) * w)
    for i in range(m - 1, -1, -1):
        ai = a[i]
        base = i * w
        nb = base + w
        rp = 0  # g[i][j+1]，j=n-1 起手时 g[i][n]=0
        for j in range(n - 1, -1, -1):
            if ai == b[j]:
                v = g[nb + (j + 1)] + 1
            else:
                x = g[nb + j]
                v = x if x >= rp else rp
            g[base + j] = v
            rp = v
    return g


def validate_pins(a, b, pins):
    """校验钉定序列：越界、异字、共字、交叉均拒绝。返回排好序的 pins。"""
    m, n = len(a), len(b)
    seen_l, seen_r = set(), set()
    cleaned = []
    for p in pins:
        i, j = int(p[0]), int(p[1])
        if not (0 <= i < m and 0 <= j < n):
            raise PinError(f"钉定 ({i}, {j}) 超出录文范围")
        if a[i] != b[j]:
            raise PinError(f"钉定的两个字不同：左「{a[i]}」≠ 右「{b[j]}」")
        if i in seen_l:
            raise PinError(f"左侧第 {i + 1} 字「{a[i]}」已被其他钉定占用")
        if j in seen_r:
            raise PinError(f"右侧第 {j + 1} 字「{b[j]}」已被其他钉定占用")
        seen_l.add(i)
        seen_r.add(j)
        cleaned.append((i, j))
    cleaned.sort()
    prev_j = -1
    for i, j in cleaned:
        if j <= prev_j:
            raise PinError("新钉定与已有钉定顺序交叉：字对必须按两侧字序同时递增")
        prev_j = j
    return cleaned


def _greedy_path(a, b, f, take_first=True):
    """在正向表 f 上回溯一条（无约束）LCS 最优路径。

    take_first=True 时优先走“值不变的上下边/左右边”再配对，得到偏后的配对；
    False 时优先走配对边，得到偏前的配对。
    """
    m, n = len(a), len(b)
    w = n + 1
    pairs = []
    i, j = m, n
    while i > 0 and j > 0:
        diag_ok = (a[i - 1] == b[j - 1]
                   and f[(i - 1) * w + (j - 1)] + 1 == f[i * w + j])
        if take_first:
            if f[(i - 1) * w + j] == f[i * w + j]:
                i -= 1
            elif f[i * w + (j - 1)] == f[i * w + j]:
                j -= 1
            elif diag_ok:
                i -= 1
                j -= 1
                pairs.append((i, j))
            else:  # 保底分支，理论上不会触发
                i -= 1
        else:
            if diag_ok:
                i -= 1
                j -= 1
                pairs.append((i, j))
            elif f[(i - 1) * w + j] == f[i * w + j]:
                i -= 1
            else:
                j -= 1
    pairs.reverse()
    return pairs


def _backtrack_prefix(a, b, f, cell, take_first):
    """从 (0,0) 到匹配格 cell（不含）的最优前缀，在 f 上回溯。"""
    ci, cj = cell
    w = len(b) + 1
    i, j = ci, cj
    pairs = []
    while i > 0 and j > 0:
        diag_ok = (a[i - 1] == b[j - 1]
                   and f[(i - 1) * w + (j - 1)] + 1 == f[i * w + j])
        if take_first:
            if f[(i - 1) * w + j] == f[i * w + j]:
                i -= 1
            elif f[i * w + (j - 1)] == f[i * w + j]:
                j -= 1
            elif diag_ok:
                i -= 1
                j -= 1
                pairs.append((i, j))
            else:
                i -= 1
        else:
            if diag_ok:
                i -= 1
                j -= 1
                pairs.append((i, j))
            elif f[(i - 1) * w + j] == f[i * w + j]:
                i -= 1
            else:
                j -= 1
    pairs.reverse()
    return pairs


def _forward_suffix(a, b, g, cell, take_first):
    """从匹配格 cell（不含）到段尾的最优后缀，在反向表 g 上正向贪心。

    take_first=True 优先配对（偏前），False 优先跳过（偏后）。
    """
    m, n = len(a), len(b)
    ci, cj = cell
    w = n + 1
    i, j = ci + 1, cj + 1
    pairs = []
    target = g[(ci + 1) * w + (cj + 1)]  # 后缀 LCS 长度
    while i < m and j < n and len(pairs) < target:
        diag_ok = (a[i] == b[j]
                   and g[i * w + j] == 1 + g[(i + 1) * w + (j + 1)])
        if take_first:
            if diag_ok:
                pairs.append((i, j))
                i += 1
                j += 1
            elif g[(i + 1) * w + j] == g[i * w + j]:
                i += 1
            else:
                j += 1
        else:
            if g[(i + 1) * w + j] == g[i * w + j]:
                i += 1
            elif g[i * w + (j + 1)] == g[i * w + j]:
                j += 1
            elif diag_ok:
                pairs.append((i, j))
                i += 1
                j += 1
            else:
                i += 1
    return pairs


def _path_through(a, b, f, g, cell, take_first):
    """构造经过匹配格 cell 的一条最优路径（段内局部坐标）。

    前缀长度 f[cell]、后缀长度 g[cell 的右下]，拼起来恰为段 LCS 长度。
    """
    pre = _backtrack_prefix(a, b, f, cell, take_first)
    post = _forward_suffix(a, b, g, cell, take_first)
    return pre + [cell] + post


def _constrained_lcs(a, b, forbid_row=None, forbid_col=None):
    """禁止使用某行/某列匹配边的 LCS（独立 DP，结果精确）。

    用于判定某字能否在保持最大配对数的前提下“落空”。
    返回 (长度, 局部坐标配对列表)。
    """
    m, n = len(a), len(b)
    w = n + 1
    dp = array('I', [0]) * ((m + 1) * w)
    for i in range(m):
        ai = a[i]
        base = i * w
        nb = base + w
        for j in range(n):
            if (ai == b[j]
                    and (forbid_row is None or i != forbid_row)
                    and (forbid_col is None or j != forbid_col)):
                v = dp[base + j] + 1
            else:
                up = dp[base + (j + 1)]
                left = dp[nb + j]
                v = up if up >= left else left
            dp[nb + (j + 1)] = v
    length = dp[m * w + n]
    pairs = []
    i, j = m, n
    while i > 0 and j > 0:
        if (a[i - 1] == b[j - 1]
                and (forbid_row is None or i - 1 != forbid_row)
                and (forbid_col is None or j - 1 != forbid_col)
                and dp[(i - 1) * w + (j - 1)] + 1 == dp[i * w + j]):
            i -= 1
            j -= 1
            pairs.append((i, j))
        elif dp[(i - 1) * w + j] == dp[i * w + j]:
            i -= 1
        else:
            j -= 1
    pairs.reverse()
    return length, pairs


def analyze(a, b, pins):
    """完整分析，返回供页面与疑问接口使用的结果字典。

    结构：
    {
      'total': 最优配对总数（含钉定）,
      'pins': [(i,j)...],
      'certain': {(i,j)...},          # 所有最优解共有的字对（含 pins）
      'candidates': {(i,j)...},       # 出现在某条最优路径上但不确定的字对
      'row_candidates': {i: [(j,level)...]},
      'col_candidates': {j: [(i,level)...]},
      'segments': [段缓存，供 doubt 接口复用 DP 表],
    }
    """
    pins = validate_pins(a, b, pins)
    m, n = len(a), len(b)
    certain = set(pins)
    candidates = set()
    row_cand, col_cand = {}, {}
    segments = []
    total = len(pins)

    bounds = []
    prev_i, prev_j = 0, 0
    for pi, pj in pins:
        bounds.append((prev_i, pi, prev_j, pj))
        prev_i, prev_j = pi + 1, pj + 1
    bounds.append((prev_i, m, prev_j, n))

    for i0, i1, j0, j1 in bounds:
        sm, sn = i1 - i0, j1 - j0
        if sm == 0 or sn == 0:
            segments.append({'i0': i0, 'i1': i1, 'j0': j0, 'j1': j1,
                             'f': None, 'g': None, 'L': 0,
                             'sa': a[i0:i1], 'sb': b[j0:j1]})
            continue
        sa = a[i0:i1]
        sb = b[j0:j1]
        f = _forward_table(sa, sb)
        g = _backward_table(sa, sb)
        w = sn + 1
        L = g[0]
        total += L
        # 层级 -> 该层在所有最优路径上出现过的匹配格
        levels = {}
        for ii in range(sm):
            ai = sa[ii]
            base = ii * w
            nb = base + w
            for jj in range(sn):
                if ai != sb[jj]:
                    continue
                # 该匹配边属于某条最优路径的条件
                if f[base + jj] + 1 + g[nb + (jj + 1)] != L:
                    continue
                level = f[base + jj] + 1
                levels.setdefault(level, []).append((ii, jj))
        for level, cells in levels.items():
            if len(cells) == 1:
                ii, jj = cells[0]
                certain.add((i0 + ii, j0 + jj))
            else:
                for ii, jj in cells:
                    gi, gj = i0 + ii, j0 + jj
                    candidates.add((gi, gj))
                    row_cand.setdefault(gi, []).append((gj, level))
                    col_cand.setdefault(gj, []).append((gi, level))
        segments.append({'i0': i0, 'i1': i1, 'j0': j0, 'j1': j1,
                         'f': f, 'g': g, 'L': L, 'sa': sa, 'sb': sb})

    for lst in row_cand.values():
        lst.sort()
    for lst in col_cand.values():
        lst.sort()
    return {
        'total': total,
        'pins': pins,
        'certain': certain,
        'candidates': candidates,
        'row_candidates': row_cand,
        'col_candidates': col_cand,
        'segments': segments,
    }


def baseline_solution(a, b, pins):
    """生成一条默认最优配法（每段取最早配对），含钉定。"""
    pins = validate_pins(a, b, pins)
    res = analyze(a, b, pins)
    pairs = []
    for seg in res['segments']:
        if seg['f'] is None:
            continue
        local = _greedy_path(seg['sa'], seg['sb'], seg['f'],
                             take_first=True)
        pairs.extend((seg['i0'] + ii, seg['j0'] + jj) for ii, jj in local)
    pairs.extend(pins)
    pairs.sort()
    return pairs


def doubt_solutions(a, b, pins, side, index):
    """针对疑字生成两份最优配法。

    side='L' 时 index 为左侧字位，否则为右侧字位。
    返回 {'char': 字, 'options': [{'pairs':[(i,j)...], 'focus':(i,j)|None,
    'note': str} × 2]}。
    """
    res = analyze(a, b, pins)
    if side == 'L':
        cells = sorted((index, j) for j, _l in res['row_candidates'].get(index, []))
        ch = a[index]
        forbid_row, forbid_col = index, None
    else:
        cells = sorted((i, index) for i, _l in res['col_candidates'].get(index, []))
        ch = b[index]
        forbid_row, forbid_col = None, index
    if not cells:
        return None

    # 定位该字所在段
    seg = None
    for s in res['segments']:
        if side == 'L' and s['i0'] <= index < s['i1']:
            seg = s
            break
        if side == 'R' and s['j0'] <= index < s['j1']:
            seg = s
            break
    f, g, L = seg['f'], seg['g'], seg['L']
    sa, sb = seg['sa'], seg['sb']

    def assemble(local_pairs):
        pairs = [(seg['i0'] + ii, seg['j0'] + jj) for ii, jj in local_pairs]
        for s2 in res['segments']:
            if s2 is seg or s2['f'] is None:
                continue
            lp = _greedy_path(s2['sa'], s2['sb'], s2['f'], True)
            pairs.extend((s2['i0'] + ii, s2['j0'] + jj) for ii, jj in lp)
        pairs.extend(res['pins'])
        pairs.sort()
        return pairs

    first_cell = (cells[0][0] - seg['i0'], cells[0][1] - seg['j0'])
    last_cell = (cells[-1][0] - seg['i0'], cells[-1][1] - seg['j0'])

    # 用独立约束 DP 精确判定该字能否在保持最大配对数时落空
    empty_len, empty_local = _constrained_lcs(
        sa, sb,
        forbid_row=forbid_row - seg['i0'] if forbid_row is not None else None,
        forbid_col=forbid_col - seg['j0'] if forbid_col is not None else None)

    options = []
    sol_first = assemble(_path_through(sa, sb, f, g, first_cell,
                                       take_first=True))
    focus1 = cells[0]
    options.append({
        'pairs': sol_first,
        'focus': focus1,
        'note': f"配法一：「{ch}」配到{'左' if side == 'R' else '右'}"
                f"侧第 {focus1[1 if side == 'L' else 0] + 1} 字",
    })
    if empty_len == L:
        options.append({
            'pairs': assemble(empty_local),
            'focus': None,
            'note': f"配法二：「{ch}」在本配法中落空（不与任何字配对，"
                    f"总配对数仍为最大值 {res['total']}）",
        })
    elif last_cell != first_cell:
        sol_last = assemble(_path_through(sa, sb, f, g, last_cell,
                                          take_first=False))
        focus2 = cells[-1]
        options.append({
            'pairs': sol_last,
            'focus': focus2,
            'note': f"配法二：「{ch}」改配到{'左' if side == 'R' else '右'}"
                    f"侧第 {focus2[1 if side == 'L' else 0] + 1} 字",
        })
    else:
        # 只有一个可配位置且不能落空：取一条经过该格、但与配法一在其余字上
        # 不同的最优解（反向偏好构造）
        sol_alt = assemble(_path_through(sa, sb, f, g, last_cell,
                                         take_first=False))
        options.append({
            'pairs': sol_alt,
            'focus': focus1,
            'note': f"配法二：「{ch}」仍配到同一位置，但其余字的配对不同",
        })
    return {'char': ch, 'options': options, 'total': res['total']}

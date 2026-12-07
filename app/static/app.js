/* 古籍对读页交互 */
const payload0 = JSON.parse(document.getElementById('payload').textContent);
const VID = payload0.volume_id;
let state = payload0;
let selected = { L: null, R: null };

const $ = (sel) => document.querySelector(sel);
const grid = (side) => document.getElementById(`grid-${side}`);

function charAt(side, idx) {
  return (side === 'L' ? state.left_text : state.right_text)[idx] || '';
}

function classify(side, idx) {
  /* 返回字符格的状态集合：pinned / certain / candidate / unmatched */
  const cls = [];
  const isPin = state.pins.some(
    p => side === 'L' ? p.left_idx === idx : p.right_idx === idx);
  if (isPin) cls.push('pinned');
  const inCertain = state.certain.some(
    p => side === 'L' ? p.left_idx === idx : p.right_idx === idx);
  const inCand = state.candidates.some(
    p => side === 'L' ? p.left_idx === idx : p.right_idx === idx);
  if (inCertain) cls.push('certain');
  if (inCand) cls.push('candidate');
  const map = side === 'L'
    ? state.baseline.pair_by_left : state.baseline.pair_by_right;
  if (map[idx] === undefined) cls.push('unmatched');
  return cls;
}

function renderStats() {
  const s = state.stats;
  $('#stats-line').textContent =
    `最优配对总数 ${s.total_pairs}（含钉定 ${s.pin_count}）｜` +
    `确定对 ${s.certain_count}｜疑字对 ${s.candidate_count}｜` +
    `左 ${s.left_len} 字 / 右 ${s.right_len} 字`;
}

function renderGrids() {
  for (const side of ['L', 'R']) {
    const text = side === 'L' ? state.left_text : state.right_text;
    const host = grid(side);
    host.innerHTML = '';
    Array.from(text).forEach((ch, idx) => {
      const cell = document.createElement('button');
      cell.type = 'button';
      cell.className = 'char ' + classify(side, idx).join(' ');
      cell.dataset.side = side;
      cell.dataset.idx = idx;
      cell.textContent = ch;
      cell.title = `${side === 'L' ? '左' : '右'}第 ${idx + 1} 字「${ch}」`;
      cell.addEventListener('click', () => onCellClick(side, idx));
      host.appendChild(cell);
    });
  }
  applySelection();
}

function applySelection() {
  document.querySelectorAll('.char.selected').forEach(el =>
    el.classList.remove('selected'));
  for (const side of ['L', 'R']) {
    if (selected[side] !== null) {
      const el = grid(side).querySelector(
        `[data-idx="${selected[side]}"]`);
      if (el) el.classList.add('selected');
    }
  }
  renderDetail();
}

function candidateInfo(side, idx) {
  const key = String(idx);
  const raw = side === 'L' ? state.row_candidates[key]
                           : state.col_candidates[key];
  return raw || [];
}

function renderDetail() {
  const body = $('#detail-body');
  if (selected.L === null && selected.R === null) {
    body.innerHTML = '<p class="hint">点选左右各一个字，可钉定为同字对；点疑字可展开两份最优配法。</p>';
    return;
  }
  const parts = [];
  for (const side of ['L', 'R']) {
    const idx = selected[side];
    if (idx === null) {
      parts.push(`<div class="pick"><strong>${side === 'L' ? '左' : '右'}</strong>：未选</div>`);
      continue;
    }
    const cls = classify(side, idx);
    const tag = cls.includes('pinned') ? '钉定'
      : cls.includes('certain') ? '确定'
      : cls.includes('candidate') ? '疑字' : '默认落空';
    const map = side === 'L' ? state.baseline.pair_by_left
                             : state.baseline.pair_by_right;
    const partner = map[idx];
    const partnerText = partner === undefined
      ? '默认配法中落空'
      : `默认配到${side === 'L' ? '右' : '左'}第 ${partner + 1} 字「${charAt(side === 'L' ? 'R' : 'L', partner)}」`;
    const cands = candidateInfo(side, idx);
    const candText = cands.length
      ? cands.map(([j, lvl]) => `第 ${j + 1} 字（层级 ${lvl}）`).join('、')
      : '无可切换的候选位置';
    parts.push(`<div class="pick">
      <strong>${side === 'L' ? '左' : '右'}</strong>：
      第 ${idx + 1} 字「<span class="bigchar">${charAt(side, idx)}</span>」
      <span class="tag tag-${cls[0] || 'none'}">${tag}</span>
      <div class="sub">${partnerText}</div>
      ${cls.includes('candidate') ? `<div class="sub">候选：${candText}</div>` : ''}
      <div class="row-actions">
        ${cls.includes('candidate') ? `<button type="button" class="ghost" data-doubt="${side}">看两份最优配法</button>` : ''}
        ${cls.includes('pinned') ? `<button type="button" class="danger" data-unpin="${side}">取消此钉定</button>` : ''}
      </div>
    </div>`);
  }
  const canPin = selected.L !== null && selected.R !== null;
  const sameChar = canPin && charAt('L', selected.L) === charAt('R', selected.R);
  let pinBlock = '';
  if (canPin) {
    pinBlock = `<div class="pinbox">
      <button type="button" id="pin-btn" ${sameChar ? '' : 'disabled'}>
        钉定：左${selected.L + 1}「${charAt('L', selected.L)}」 ↔ 右${selected.R + 1}「${charAt('R', selected.R)}」
      </button>
      ${sameChar ? '' : '<p class="hint warn">两字不同，不能钉定。</p>'}
    </div>`;
  }
  body.innerHTML = parts.join('') + pinBlock;
  body.querySelectorAll('[data-doubt]').forEach(btn =>
    btn.addEventListener('click', () => openDoubt(btn.dataset.doubt, selected[btn.dataset.doubt])));
  body.querySelectorAll('[data-unpin]').forEach(btn =>
    btn.addEventListener('click', () => unpinFor(btn.dataset.unpin)));
  const pinBtn = $('#pin-btn');
  if (pinBtn) pinBtn.addEventListener('click', submitPin);
}

function onCellClick(side, idx) {
  selected[side] = (selected[side] === idx) ? null : idx;
  applySelection();
}

function showAlert(text, ok) {
  const box = $('#alert-box');
  box.innerHTML = `<div class="alert ${ok ? 'ok' : 'error'}">${text}</div>`;
  clearTimeout(showAlert._t);
  showAlert._t = setTimeout(() => { box.innerHTML = ''; }, 8000);
}

async function submitPin() {
  const body = { left_idx: selected.L, right_idx: selected.R };
  const r = await fetch(`/api/volumes/${VID}/pins`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  });
  const data = await r.json();
  if (data.ok) {
    state = data.analysis;
    selected = { L: null, R: null };
    hideDoubt();
    renderAll();
    showAlert('钉定已入账，已在保留全部钉定的前提下重新求最优配对。', true);
  } else {
    // 服务端拒绝：明确原因，并保留当前结果不变
    if (data.analysis) state = data.analysis;
    renderAll();
    showAlert(`钉定被拒绝：${data.reason}`, false);
  }
}

async function unpinFor(side) {
  const idx = selected[side];
  const pin = state.pins.find(p =>
    side === 'L' ? p.left_idx === idx : p.right_idx === idx);
  if (!pin) return;
  const r = await fetch(
    `/api/volumes/${VID}/pins/${pin.left_idx}/${pin.right_idx}`,
    { method: 'DELETE' });
  const data = await r.json();
  if (data.ok) {
    state = data.analysis;
    hideDoubt();
    renderAll();
    showAlert('钉定已取消并重新计算。', true);
  }
}

async function openDoubt(side, idx) {
  const url = `/api/volumes/${VID}/doubt?side=${side}&index=${idx}`;
  const r = await fetch(url);
  const data = await r.json();
  if (!data.ok) {
    showAlert(data.reason, false);
    return;
  }
  $('#doubt-char').textContent = data.char;
  $('#doubt-meta').textContent =
    `两种配法的配对总数都等于最大值 ${data.total}，区别只在「${data.char}」的去向。`;
  const host = $('#doubt-options');
  host.innerHTML = '';
  data.options.forEach((opt, k) => {
    const sec = document.createElement('div');
    sec.className = 'doubt-option';
    const pairs = opt.pairs.map(([i, j]) =>
      `<li>${focusHtml(opt.focus, i, j)} 左${i + 1}「${charAt('L', i)}」 ↔ 右${j + 1}「${charAt('R', j)}」</li>`
    ).join('');
    sec.innerHTML = `
      <h4>${opt.note}</h4>
      <ol class="pairlist">${pairs}</ol>
      <button type="button" class="ghost" data-preview="${k}">在上方字格高亮此配法</button>`;
    host.appendChild(sec);
  });
  host.querySelectorAll('[data-preview]').forEach(btn =>
    btn.addEventListener('click', () => previewSolution(data.options[+btn.dataset.preview])));
  $('#doubt-panel').hidden = false;
  $('#doubt-panel').scrollIntoView({ behavior: 'smooth' });
}

function focusHtml(focus, i, j) {
  if (focus && focus[0] === i && focus[1] === j) return '<span class="focus-mark">★</span>';
  return '';
}

function previewSolution(opt) {
  // 用该配法覆盖默认配对映射，做临时高亮（不写库）
  const byL = {}, byR = {};
  opt.pairs.forEach(([i, j]) => { byL[i] = j; byR[j] = i; });
  state.baseline = { pair_by_left: byL, pair_by_right: byR };
  renderGrids();
  showAlert(`已临时高亮：${opt.note}（再次钉定/取消会恢复服务端结果）`, true);
}

function hideDoubt() {
  $('#doubt-panel').hidden = true;
}

function renderAll() {
  renderStats();
  renderGrids();
}

$('#doubt-close').addEventListener('click', hideDoubt);
renderAll();

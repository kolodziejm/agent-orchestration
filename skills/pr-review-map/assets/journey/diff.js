function parseInlineDiff(diff) {
  let oldNo = null, newNo = null;
  return String(diff || '').split('\n').map((raw) => {
    const hunk = raw.match(/^@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@/);
    if (hunk) {
      oldNo = Number(hunk[1]);
      newNo = Number(hunk[2]);
      return { raw, kind: 'hunk', oldNo: null, newNo: null };
    }
    if (oldNo === null || newNo === null) return { raw, kind: 'hunk', oldNo: null, newNo: null };
    if (raw.startsWith('+') && !raw.startsWith('+++')) {
      return { raw, kind: 'add', oldNo: null, newNo: newNo++ };
    }
    if (raw.startsWith('-') && !raw.startsWith('---')) {
      return { raw, kind: 'del', oldNo: oldNo++, newNo: null };
    }
    if (raw.startsWith(' ')) return { raw, kind: 'context', oldNo: oldNo++, newNo: newNo++ };
    return { raw, kind: 'hunk', oldNo: null, newNo: null };
  });
}

function diffTarget(rows, line, side) {
  const wanted = Number(line);
  if (!Number.isFinite(wanted) || wanted < 1) return -1;
  const key = side === 'old' ? 'oldNo' : 'newNo';
  const exact = rows.findIndex((row) => row[key] === wanted && row.kind !== 'hunk');
  return exact;
}

function diffLineHtml(id, row, line, side, isTarget = false, codeHtml) {
  const oldNo = row.oldNo;
  const newNo = row.newNo;
  const oldSide = row.kind === 'del' || row.kind === 'context';
  const newSide = row.kind === 'add' || row.kind === 'context';
  const oldMark = oldNo !== null && oldSide
    ? `<button type="button" title="Add a note on old line ${oldNo}" data-manual-open="${e(id)}" data-side="old" data-line="${oldNo}">${oldNo}</button>`
    : '<i></i>';
  const newMark = newNo !== null && newSide
    ? `<button type="button" title="Add a note on new line ${newNo}" data-manual-open="${e(id)}" data-side="new" data-line="${newNo}">${newNo}</button>`
    : '<i></i>';
  const targetLine = line || '';
  const safeCodeHtml = typeof codeHtml === 'string' ? codeHtml : e(row.raw);
  return `<div class="${row.kind}${isTarget ? ' target' : ''}" tabindex="-1"${isTarget ? ` data-focus-line="true" data-line="${e(targetLine)}" data-side="${e(side)}"` : ''}>${oldMark}${newMark}${safeCodeHtml}${targetLine && isTarget ? `<span class="sr-only"> Selected ${e(side)} line ${e(targetLine)}</span>` : ''}</div>`;
}

const highlightedDiffCache = new WeakMap();
function highlightedDiffRows(file, rows) {
  const cached = highlightedDiffCache.get(file);
  if (cached?.diff === file.diff && cached.rows.length === rows.length) return cached.rows;
  let htmlRows;
  let highlighted = false;
  try {
    if (typeof highlightDiffRows === 'function') {
      const result = highlightDiffRows(file.path, rows);
      if (Array.isArray(result) && result.length === rows.length && result.every((value) => typeof value === 'string')) {
        htmlRows = result;
        highlighted = true;
      }
    }
  } catch (error) {
    // Keep the readable plain diff if the optional highlighter cannot process a file.
  }
  if (!htmlRows) htmlRows = rows.map((row) => e(row.raw));
  if (highlighted) highlightedDiffCache.set(file, { diff: file.diff, rows: htmlRows });
  return htmlRows;
}

function lineNoteKey(id, side, line) {
  return `${id}@${side}@${line}`;
}

function activeNoteMarkup(id, side, line) {
  const key = lineNoteKey(id, side, line);
  if (!activeManual || activeManual.id !== id || activeManual.side !== side || String(activeManual.line) !== String(line)) return '';
  return `<div class="manual-editor"><label for="manual-${e(id)}-${side}-${line}">Review note · ${side} line ${e(line)}</label><textarea id="manual-${e(id)}-${side}-${line}" rows="3" data-manual-key="${e(key)}" placeholder="Add a local review note…">${e(state.manual[key] || '')}</textarea></div>`;
}

function scenarioRefsHtml(id) {
  if (!Array.isArray(refs)) return '';
  const links = refs.reduce((out, ids, i) => {
    if (Array.isArray(ids) && ids.includes(id) && stories[i]) out.push(link(`story/${i}`, e(stories[i].short)));
    return out;
  }, []);
  return links.length ? `<span class="diff-scenarios"><span class="dim">Scenarios:</span> ${links.join(' ')}</span>` : '';
}

function renderDiffRows(id, rows, { targetIndex = -1, targetLine = '', side = 'new', inline = false, highlights = [], offset = 0 } = {}) {
  return rows.map((row, i) => {
    const target = i === targetIndex;
    const codeHtml = typeof highlights[offset + i] === 'string' ? highlights[offset + i] : undefined;
    const html = diffLineHtml(id, row, targetLine, side, target, codeHtml);
    if (!target || row.kind === 'hunk') return html;
    const lineNumber = side === 'old' ? row.oldNo : row.newNo;
    const editor = lineNumber && !inline ? activeNoteMarkup(id, side, lineNumber) : '';
    return html + editor;
  }).join('');
}

function snippet(step) {
  const file = fileMap.get(step.file);
  if (!file || !file.diff) return '<div class="box snip"><p class="dim">No diff is available for this file.</p></div>';
  const side = step.side === 'old' ? 'old' : 'new';
  const targetLine = step.line === '' || step.line == null ? '' : Number(step.line);
  const rows = parseInlineDiff(file.diff);
  const highlights = highlightedDiffRows(file, rows);
  let targetIndex = diffTarget(rows, targetLine, side);
  if (targetIndex < 0) targetIndex = rows.findIndex((row) => row.kind === 'add' || row.kind === 'del');
  if (targetIndex < 0) targetIndex = 0;
  const start = Math.max(0, targetIndex - 3);
  const end = Math.min(rows.length, start + 7);
  const slice = rows.slice(start, end);
  const localTarget = targetIndex >= start && targetIndex < end ? targetIndex - start : -1;
  return `<div class="box snip"><div class="bar"><span class="mono">${e(file.path)}${targetLine ? `:${e(targetLine)}` : ''}</span>${fileButton(step.file, 'Full diff', targetLine, side, 'link')}</div><div class="diff"><pre>${renderDiffRows(step.file, slice, { targetIndex: localTarget, targetLine, side, inline: true, highlights, offset: start })}</pre></div>${scenarioRefsHtml(step.file)}</div>`;
}

function openFile(id, line, side) {
  const file = fileMap.get(id);
  if (!file) return false;
  const selectedSide = side === 'old' ? 'old' : 'new';
  const targetLine = line === '' || line == null ? '' : Number(line);
  const rows = parseInlineDiff(file.diff);
  const highlights = highlightedDiffRows(file, rows);
  const targetIndex = diffTarget(rows, targetLine, selectedSide);
  const readLabel = state.read[id] ? 'Mark as unread' : 'Mark as reviewed';
  const readIcon = icon(state.read[id] ? 'check' : 'empty');
  const readButton = `<button type="button" class="btn${state.read[id] ? ' on' : ''}" data-read="${e(id)}" aria-pressed="${!!state.read[id]}">${readIcon}${readLabel}</button>`;
  const refsHtml = scenarioRefsHtml(id);
  const body = `<div class="file-dialog"><div class="between"><div><p class="dim">${tag(file.pr)}</p><p class="mono">${e(file.path)}</p></div>${readButton}</div>${refsHtml}<div class="diff full-diff" data-file-diff="${e(id)}"><pre>${renderDiffRows(id, rows, { targetIndex, targetLine, side: selectedSide, highlights })}</pre></div></div>`;
  show(file.path, body);
  const focusTarget = () => {
    const diff = $('.dialogBody .diff');
    const target = diff?.querySelector('[data-focus-line="true"]');
    if (target) {
      target.scrollIntoView({ block: 'center', inline: 'nearest' });
      target.focus({ preventScroll: true });
    }
    if (activeManual && activeManual.id === id) $('.dialogBody [data-manual-key]')?.focus({ preventScroll: true });
  };
  requestAnimationFrame(focusTarget);
  bindDiffControls();
  return true;
}

let activeManual = null;
let diffControlsBound = false;
function bindDiffControls() {
  if (diffControlsBound) return;
  diffControlsBound = true;
  document.addEventListener('click', (event) => {
    const read = event.target.closest('[data-read]');
    if (read) {
      event.preventDefault();
      event.stopPropagation();
      const id = read.dataset.read;
      const line = $('.dialogBody .diff [data-focus-line="true"]')?.dataset.line || '';
      const selectedSide = $('.dialogBody .diff [data-focus-line="true"]')?.dataset.side || 'new';
      state.read[id] = !state.read[id];
      save();
      render(true);
      openFile(id, line, selectedSide);
      return;
    }
    const marker = event.target.closest('[data-manual-open]');
    if (marker) {
      event.preventDefault();
      event.stopPropagation();
      activeManual = { id: marker.dataset.manualOpen, side: marker.dataset.side, line: marker.dataset.line };
      openFile(activeManual.id, activeManual.line, activeManual.side);
      return;
    }

  });
  document.addEventListener('input', (event) => {
    const field = event.target.closest('.dialogBody [data-manual-key]');
    if (!field) return;
    state.manual[field.dataset.manualKey] = field.value;
    save();
  });
  document.addEventListener('change', (event) => {
    const field = event.target.closest('.dialogBody [data-manual-key]');
    if (!field) return;
    state.manual[field.dataset.manualKey] = field.value;
    save();
    render(true);
  });
}

function renderInlineDiffTest(step) {
  return snippet(step);
}

bindDiffControls();

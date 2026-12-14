/* Offline syntax highlighting for inline unified-diff rows. */
(function (root) {
  'use strict';

  const highlighter = root.hljs;
  const escapeHtml = (value) => String(value).replace(/[&<>"']/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
  })[char]);

  function languageForPath(path, sample) {
    const name = String(path || '').toLowerCase();
    const base = name.split('/').pop() || '';
    if (/\.blade\.php$/.test(name)) return 'php-template';
    if (/\.(php\d*|phtml)$/.test(name)) return 'php';
    if (/\.(tsx|ts|mts|cts)$/.test(name)) return 'typescript';
    if (/\.(jsx|js|mjs|cjs)$/.test(name)) return 'javascript';
    if (/\.(json|jsonc|lock)$/.test(name) || /^(composer|package-lock)\.json$/.test(base)) return 'json';
    if (/\.(md|markdown|mdx)$/.test(name)) return 'markdown';
    if (/\.(css|scss|less)$/.test(name)) return name.endsWith('.scss') ? 'scss' : name.endsWith('.less') ? 'less' : 'css';
    if (/\.(html|htm|xml|svg|vue)$/.test(name)) return 'xml';
    if (/\.(ya?ml)$/.test(name)) return 'yaml';
    if (/\.(sh|bash|zsh)$/.test(name)) return 'bash';
    if (/\.(sql)$/.test(name)) return 'sql';
    if (/\.(ini|conf|properties)$/.test(name) || /\.env(?:\.|$)/.test(base)) return 'ini';
    if (/\.example$/.test(name)) return /^\s*[{[]/.test(sample) ? 'json' : 'ini';
    return null;
  }

  // Split highlighter output into independently balanced line fragments. When a
  // token spans lines, close it on the current line and reopen it on the next.
  function splitBalancedLines(markup) {
    const tokens = String(markup).match(/<span class="[^"]*">|<\/span>|\n|[^<\n]+|<(?!span\b|\/span>)/g) || [];
    const lines = [''];
    const stack = [];
    for (const token of tokens) {
      if (token === '\n') {
        lines[lines.length - 1] += '</span>'.repeat(stack.length);
        lines.push(stack.join('') + '');
      } else if (token.startsWith('<span class="')) {
        stack.push(token);
        lines[lines.length - 1] += token;
      } else if (token === '</span>') {
        if (stack.length) stack.pop();
        lines[lines.length - 1] += token;
      } else {
        lines[lines.length - 1] += token;
      }
    }
    // Reopened spans at the start of each line are already pushed as markup;
    // keep the logical stack independent from those emitted tags.
    return lines;
  }

  function highlightCodeLines(lines, language) {
    if (!lines.length) return [];
    if (!highlighter || !language || !highlighter.getLanguage(language)) return lines.map(escapeHtml);
    const source = lines.join('\n');
    const needsPhpPrefix = (language === 'php' || language === 'php-template') && !/^\s*<\?php\b/.test(source);
    const input = needsPhpPrefix ? `<?php\n${source}` : source;
    try {
      const result = highlighter.highlight(input, { language, ignoreIllegals: true }).value;
      const rendered = splitBalancedLines(result);
      return needsPhpPrefix ? rendered.slice(1) : rendered;
    } catch (_) {
      return lines.map(escapeHtml);
    }
  }

  function highlightDiffRows(path, rows) {
    if (!Array.isArray(rows)) return [];
    const output = rows.map((row) => escapeHtml(row && row.raw != null ? row.raw : ''));
    const language = languageForPath(path, rows.map((row) => String(row?.raw || '')).join('\n'));
    let start = 0;
    while (start < rows.length) {
      if (!rows[start] || rows[start].kind === 'hunk') {
        start++;
        continue;
      }
      let end = start;
      while (end < rows.length && rows[end] && rows[end].kind !== 'hunk') end++;
      const oldIndexes = [], oldLines = [], newIndexes = [], newLines = [];
      for (let i = start; i < end; i++) {
        const row = rows[i];
        const raw = String(row.raw || '');
        const code = raw.slice(1);
        if (row.kind === 'del' || row.kind === 'context') {
          oldIndexes.push(i); oldLines.push(code);
        }
        if (row.kind === 'add' || row.kind === 'context') {
          newIndexes.push(i); newLines.push(code);
        }
      }
      const oldHtml = highlightCodeLines(oldLines, language);
      const newHtml = highlightCodeLines(newLines, language);
      const oldByIndex = new Map(oldIndexes.map((index, i) => [index, oldHtml[i] || '']));
      const newByIndex = new Map(newIndexes.map((index, i) => [index, newHtml[i] || '']));
      for (let i = start; i < end; i++) {
        const row = rows[i];
        const raw = String(row.raw || '');
        const prefix = raw.slice(0, 1);
        const codeHtml = row.kind === 'del' ? oldByIndex.get(i) : newByIndex.get(i) ?? oldByIndex.get(i);
        output[i] = escapeHtml(prefix) + (codeHtml == null ? escapeHtml(raw.slice(1)) : codeHtml);
      }
      start = end;
    }
    return output;
  }

  root.highlightDiffRows = highlightDiffRows;
})(globalThis);

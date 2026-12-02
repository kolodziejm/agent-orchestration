'use strict';
// REQUIREMENT: a colleague's change (assemble.py --mode review --context KEY=PATH, scripts/pr_context.py) shows what GitHub already
// knows and sends the review back. CI: a generated block in "Before merging", one entry per PR with the head commit (and whether
// it is the mapped tip), passed / failed / pending counts, and the failed and pending checks, a check linked only when its address is
// https:. Review threads: unresolved, not outdated ones sit under their line in the diff (side-aware, collapsed to the author and
// the first line, expandable, text only), resolved and outdated ones are counted but hidden, and the file row and the diff header
// show the count. Since the last posted review (refresh.py): a banner line and a "since review" badge on the changed files. "Copy for
// GitHub" copies JSON {schema, prKey, tip, event, body, comments}: the event from the gate (Approve, Request changes, else COMMENT),
// the body the review without the line notes, a comment for each line note that still marks code; one button per PR with a context.
const fs = require('fs');
const path = require('path');
const { sleep } = require('./lib');

module.exports = {
  name: 'github',
  weight: 5,
  needs: ['chrome'],
  async run(t) {
    const B = t.B;
    const PAGE = t.url(t.fixtures, 'github', 'review.html');
    const SINCE = t.url(t.fixtures, 'github', 'since.html');
    const SINGLE = t.url(t.fixtures, 'github', 'single.html');
    const PLAIN = t.url(t.fixtures, 'brief', 'review-mode', 'review.html');
    const tips = JSON.parse(fs.readFileSync(path.join(t.fixtures, 'github', 'tips.json'), 'utf8'));
    const open = async (path, pr) => { await B.ev(`T.tabTo(${JSON.stringify(pr)})`); await sleep(150); await B.ev(`T.pick(T.id(${JSON.stringify(path)},${JSON.stringify(pr)}))`); await sleep(300); };
    const mode = async (m) => { await B.ev(`document.querySelector('[data-m="${m}"]').click()`); await sleep(200); };
    // The thread rows of the open diff: [{id, after, text}] where `after` names the line cell of the row above.
    const ROWS = `[].map.call(document.querySelectorAll('#dv-files tr.th-row'),function(r){var p=r.previousElementSibling,c=p&&p.querySelectorAll('td.ln[data-l]'),th=r.querySelector('details.th');
      return {id:th.dataset.th,above:[].map.call(c||[],function(x){return x.dataset.s+':'+x.dataset.l;}).join(','),first:r.querySelector('.th-first').textContent,who:r.querySelector('summary strong').textContent,open:th.open};})`;
    const COPY = (id) => `(function(){window.__copied=null;navigator.clipboard.writeText=function(t){window.__copied=t;return Promise.resolve();};document.getElementById(${JSON.stringify(id)}).click();
      return new Promise(function(r){var n=0;(function w(){if(window.__copied!==null||++n>20)r(window.__copied);else setTimeout(w,50);})();});})()`;
    const press = (sel, v) => B.ev(`document.querySelector(${JSON.stringify(sel + ' .vd-b[data-vd="' + v + '"]')}).click()`);
    const BTN = (id) => `(function(){var b=document.getElementById(${JSON.stringify(id)});return b?{text:b.textContent,disabled:b.disabled,title:b.title}:null;})()`;
    // A line note through the editor (a range with shift+click on the second line).
    const note = async (path, side, a, b, kind, text) => {
      await B.ev(`(function(){T.cell(${JSON.stringify(path)},${JSON.stringify(side)},${a}).click();${b !== a ? `T.cell(${JSON.stringify(path)},${JSON.stringify(side)},${b}).dispatchEvent(new MouseEvent('click',{bubbles:true,shiftKey:true}));` : ''}
        document.querySelector('#dv-files [data-nt=add]').click();T.save(document.querySelector('#dv-files .nt-ed'),${JSON.stringify(kind)},${JSON.stringify(text)});})()`);
      await sleep(150);
    };

    for (const dark of [false, true]) {
      const th = dark ? 'dark' : 'light';

      /* 1. Threads on their lines. */
      await t.fresh(PAGE, { dark });
      await open('src/a.ts', 'A');
      await mode('uni');
      let rows = await B.ev(ROWS);
      t.check(`threads ${th}: the two open threads of src/a.ts sit under their lines; the resolved, the outdated, and the one off the diff are not drawn`, rows.length === 2
        && rows.map((r) => r.id).sort().join() === 'T1,T4', rows);
      const byId = Object.fromEntries(rows.map((r) => [r.id, r]));
      t.check(`threads ${th}: unified, each is under the row of its own side (new line 20 for RIGHT, old line 20 for LEFT)`, /new:20$/.test(byId.T1.above) && /^old:20/.test(byId.T4.above) && byId.T1.above !== byId.T4.above, rows);
      t.check(`threads ${th}: collapsed to the author and the first line, with the number of further comments`, byId.T1.first.startsWith('<img src=x onerror=') && byId.T1.first.endsWith('(+1)') && byId.T1.who.startsWith('<img src=x')
        && byId.T4.who === 'c' && byId.T4.first === 'Was 20 used elsewhere?' && !byId.T1.open && !byId.T4.open, rows);
      await mode('sbs');
      rows = await B.ev(ROWS);
      t.check(`threads ${th}: side by side, both sit under the one row that holds old and new line 20, in order`, rows.length === 2 && rows[0].above === 'old:20,new:20' && rows[1].above === '' && rows.map((r) => r.id).join() === 'T1,T4', rows);  // the second follows the first thread row
      await mode('uni');

      /* Expanding shows every comment as text and only an https link; markup and scripts never run. */
      await B.ev(`document.querySelector('#dv-files details.th[data-th="T1"] summary').click()`);
      const exp = await B.ev(`(function(){var d=document.querySelector('#dv-files details.th[data-th="T1"]');return {open:d.open,comments:d.querySelectorAll('.th-c').length,body:d.querySelector('.th-b').textContent,head:d.querySelector('.th-h').textContent,
        links:[].map.call(d.querySelectorAll('a'),function(a){return a.getAttribute('href')+'|'+a.rel+'|'+a.target;}),imgs:document.querySelectorAll('img').length,pwn:window.__pwn||null,second:d.querySelectorAll('.th-b')[1].textContent};})()`);
      t.check(`threads ${th}: an expanded thread lists its comments as text, with a link for the https address only`, exp.open && exp.comments === 2 && exp.body.startsWith('<img src=x onerror=') && exp.body.endsWith('Why 200?')
        && exp.second === 'Because.' && exp.links.length === 1 && exp.links[0] === 'https://github.com/acme/items/pull/12#discussion_r1|noopener noreferrer|_blank' && exp.imgs === 0 && exp.pwn === null && /2026-11-02/.test(exp.head), exp);
      await B.ev(`T.cell('src/a.ts','new',24).click()`); await sleep(150);
      t.check(`threads ${th}: a thread stays open when the diff is redrawn (a line selected)`, await B.ev(`document.querySelector('#dv-files details.th[data-th="T1"]').open`) && (await B.ev(ROWS)).length === 2);
      await B.ev(`document.querySelector('#dv-files [data-nt=clear]').click()`);

      /* The count: the diff header and the file row. */
      const cnt = await B.ev(`(function(){var d=T.df('src/a.ts'),c=d.querySelector('.th-chip'),h=d.querySelector('.th-hid'),r=T.row(T.id('src/a.ts','A')).querySelector('.g-th');
        return {chip:c&&c.textContent,title:c&&c.title,hid:h&&h.textContent,row:r&&r.textContent,rowTitle:r&&r.title};})()`);
      t.check(`threads ${th}: the diff header counts the open threads and the hidden ones; the file row counts the open ones`, cnt.chip === '💬 3' && cnt.title === '3 open review threads on GitHub. 2 resolved or outdated, hidden'
        && cnt.hid === '2 hidden' && cnt.row === '💬 3' && cnt.rowTitle === cnt.title, cnt);
      const other = await B.ev(`(function(){var r=document.querySelector('#g-order li.g-row:not([data-id="${await B.ev(`T.id('src/a.ts','A')`)}"]) .g-th');return !!r;})()`);
      t.check(`threads ${th}: a file with no thread has no count`, !other);

      /* A deleted file's thread sits on its old side. */
      await open('src/old.ts', 'B');
      rows = await B.ev(ROWS);
      t.check(`threads ${th}: a thread on the old side of a deleted file sits under old line 2`, rows.length === 1 && rows[0].id === 'T6' && rows[0].above.startsWith('old:2'), rows);
      await t.shot(`threads-${th}`, '#graph', 1400);
      t.noErrors(`threads ${th}: no page errors`);

      /* 2. CI block. */
      await t.fresh(PAGE, { dark, steps: false });
      const ci = await B.ev(`(function(){var b=document.getElementById('ci');if(!b)return null;return {inside:!!b.closest('#before-merging'),head:b.previousElementSibling&&b.previousElementSibling.textContent,
        prs:[].map.call(b.querySelectorAll('.ci-pr'),function(p){return {pr:p.dataset.pr,state:p.dataset.state,sum:p.querySelector('.ci-sum').textContent.replace(/\\s+/g,' ').trim(),items:[].map.call(p.querySelectorAll('li'),function(l){return l.className+'|'+l.textContent.replace(/\\s+/g,' ').trim();}),
          links:[].map.call(p.querySelectorAll('a'),function(a){return a.getAttribute('href');}),color:getComputedStyle(p).borderLeftColor};}),pwn:window.__pwn||null};})()`);
      t.check(`ci ${th}: the generated block is in Before merging under a CI heading`, !!ci && ci.inside && ci.head === 'CI', ci);
      const a = ci && ci.prs[0], b = ci && ci.prs[1];
      t.check(`ci ${th}: A has its head, the counts, and only the failed and pending checks; B all passed`, !!a && a.pr === 'A' && a.state === 'failed' && /^A [0-9a-f]{7} the mapped tip · 1 passed · 2 failed · 1 pending$/.test(a.sum)
        && a.items.join('#') === 'ci-failed|failed lint ci#ci-failed|failed e2e ci#ci-pending|pending slow ci' && b.pr === 'B' && b.state === 'passed' && /· 1 passed$/.test(b.sum) && b.items.length === 0, ci);
      t.check(`ci ${th}: a check links only when its address is https (not javascript:, not an empty one)`, a.links.join() === 'https://ci.example.com/lint' && ci.pwn === null, a.links);
      t.check(`ci ${th}: a failed run reads red, a passed one green`, a.color !== b.color, [a.color, b.color]);
      await B.ev(`document.getElementById('ci').scrollIntoView()`); await sleep(150);
      await t.shot(`ci-${th}`, '#ci', 600);
      t.noErrors(`ci ${th}: no page errors`);

      /* 3. Since your review. */
      await t.fresh(PAGE, { dark });
      t.check(`since ${th}: a page with no posted review has no banner line and no badge`, await B.ev(`document.querySelectorAll('.g-cb.since').length===0&&!/Since your review/.test(document.getElementById('g-chg').textContent)`));
      await t.fresh(SINCE, { dark });
      const since = await B.ev(`(function(){var c=document.getElementById('g-chg');return {hidden:c.hidden,text:c.textContent,badges:[].map.call(document.querySelectorAll('.g-cb.since'),function(b){return b.textContent+'|'+b.closest('li').dataset.id;}),title:(document.querySelector('.g-cb.since')||{}).title};})()`);
      t.check(`since ${th}: the banner says which commit the review was at and how many commits and files came since`, !since.hidden && since.text.includes(`Since your review at ${tips.reviewed.slice(0, 12)}: 2 commits, 1 file.`), since);
      t.check(`since ${th}: the changed file carries a "since review" badge, no other does`, since.badges.length === 1 && since.badges[0] === 'since review|' + await B.ev(`T.id('src/a.ts','A')`) && /Changed since your last posted review/.test(since.title), since);
      t.noErrors(`since ${th}: no page errors`);

      /* 4. Copy for GitHub: one button per PR with a context, named by the PR when there are several. */
      await t.fresh(PAGE, { dark, steps: false });
      t.check(`github ${th}: two contexts give a button each, named by their PR, off while there is nothing to say`, JSON.stringify(await B.ev(BTN('vd-gh-A'))) === JSON.stringify({ text: 'Copy for GitHub (A #12)', disabled: true, title: 'JSON for the agent to post as a GitHub review (event, body, line comments)' })
        && (await B.ev(BTN('vd-gh-B'))).text === 'Copy for GitHub (B #13)' && (await B.ev(BTN('vd-gh'))) === null);
      await t.fresh(PLAIN, { dark, steps: false });
      t.check(`github ${th}: a review page with no context has no such button`, await B.ev(`!document.querySelector('[id^="vd-gh"]')&&!!document.getElementById('vd-copy')`));

      await t.fresh(SINGLE, { dark });
      t.check(`github ${th}: one context gives one button named "Copy for GitHub", beside Copy review`, (await B.ev(BTN('vd-gh'))).text === 'Copy for GitHub' && (await B.ev(BTN('vd-gh'))).disabled
        && await B.ev(`document.getElementById('vd-copy').nextElementSibling.id==='vd-gh'`));
      // The event follows the gate.
      await press('#risk-1', 'fix');
      let js = JSON.parse(await B.ev(COPY('vd-gh')));
      t.check(`github ${th}: a risk that needs a fix is REQUEST_CHANGES, with the review as the body and the tip of the PR`, js.event === 'REQUEST_CHANGES' && js.schema === 1 && js.prKey === 'A' && js.tip === tips.tipA
        && Object.keys(js).join() === 'schema,prKey,tip,event,body,comments' && /^# Review: GitHub sample\n/.test(js.body) && /## Request changes \(1\)/.test(js.body) && js.comments.length === 0, js);
      t.check(`github ${th}: the button confirms and goes back to its name`, (await B.ev(BTN('vd-gh'))).text === 'Copied ✓' && (await (async () => { await sleep(2300); return (await B.ev(BTN('vd-gh'))).text; })()) === 'Copy for GitHub');
      await press('#risk-1', 'fix'); await press('#risk-1', 'q');
      js = JSON.parse(await B.ev(COPY('vd-gh')));
      t.check(`github ${th}: a question only is COMMENT`, js.event === 'COMMENT' && /## Questions \(1\)/.test(js.body) && !/Request changes/.test(js.body), js);
      await press('#risk-1', 'ok');
      t.check(`github ${th}: "Not ready" with nothing to say leaves the button off`, (await B.ev(BTN('vd-gh'))).disabled);
      await press('#risk-2', 'ok'); await press('#dec-1', 'agree');
      js = JSON.parse(await B.ev(COPY('vd-gh')));
      t.check(`github ${th}: every verdict given reads APPROVE, with an empty body and no comments`, js.event === 'APPROVE' && js.body === '' && js.comments.length === 0, js);

      // Line notes become comments (side and range as GitHub wants them); file and PR notes go to the body; another PR's notes stay out.
      await open('src/a.ts', 'A');
      await note('src/a.ts', 'new', 20, 20, 'issue', 'Off by one.');
      await note('src/a.ts', 'old', 20, 20, 'question', 'Was 20 used elsewhere?');
      await note('src/a.ts', 'new', 18, 19, 'suggestion', 'Name it.\nSecond line.');
      await B.ev(`document.querySelector('#dv-files .nt-fadd').click()`); await sleep(100);
      await B.ev(`T.save(document.querySelector('#dv-files .nt-fed'),'issue','A file note.')`); await sleep(100);
      await open('src/c.ts', 'B');
      await note('src/c.ts', 'new', 1, 1, 'issue', 'A note on the other PR.');
      const stored = await B.ev(`T.stored('notes')`);
      const lineIds = Object.fromEntries(stored.filter((n) => n.scope === 'line').map((n) => [n.text.split('\n')[0], n.id]));
      js = JSON.parse(await B.ev(COPY('vd-gh')));
      t.check(`github ${th}: each line note is a comment {noteId, path, line, startLine?, side, body} with the note's id (RIGHT is the new side, LEFT the old, a range has startLine)`,
        js.comments.length === 3 && JSON.stringify(js.comments.map((c) => Object.keys(c).join())) === JSON.stringify(['noteId,path,line,side,body', 'noteId,path,line,side,body', 'noteId,path,line,startLine,side,body'])
        && js.comments.every((c) => c.path === 'src/a.ts') && JSON.stringify(js.comments.map((c) => [c.noteId, c.line, c.side, c.startLine || null])) === JSON.stringify([
          [lineIds['Off by one.'], 20, 'RIGHT', null], [lineIds['Was 20 used elsewhere?'], 20, 'LEFT', null], [lineIds['Name it.'], 19, 'RIGHT', 18]])
        && js.comments[0].body === '**Issue**: Off by one.' && js.comments[2].body === '**Suggestion**: Name it.\nSecond line.', js.comments);
      t.check(`github ${th}: the body is the review without the line notes: the file note is in it, the line notes and the other PR's note are not`, /A file note\./.test(js.body) && !/Off by one|Was 20 used|Name it|other PR/.test(js.body), js.body);
      t.noErrors(`github ${th}: no page errors`);

      /* 5. Two contexts: each button carries its own PR's key, tip, and notes. */
      await t.fresh(PAGE, { dark, steps: false });
      await open('src/old.ts', 'B');
      await note('src/old.ts', 'old', 3, 3, 'issue', 'Why remove this?');
      await open('src/a.ts', 'A');
      await note('src/a.ts', 'new', 20, 20, 'issue', 'Only on A.');
      const ja = JSON.parse(await B.ev(COPY('vd-gh-A'))), jb = JSON.parse(await B.ev(COPY('vd-gh-B')));
      t.check(`github ${th}: with two contexts each button copies its own PR (key, tip, and only its notes)`, ja.prKey === 'A' && ja.tip === tips.tipA && jb.prKey === 'B' && jb.tip === tips.tipB
        && ja.comments.length === 1 && ja.comments[0].path === 'src/a.ts' && jb.comments.length === 1 && jb.comments[0].path === 'src/old.ts' && jb.comments[0].side === 'LEFT' && jb.comments[0].line === 3, [ja.comments, jb.comments]);
    }
  },
};

'use strict';
// The guided review groups authored scenarios by PR, keeps the full report reachable,
// and exports only reviewer decisions/comments (never explanatory examples).
module.exports = {
  name: 'guided',
  weight: 5,
  needs: ['chrome'],
  async run(t) {
    const B = t.B;
    const fileSmoke = t.url(t.fixtures, 'guided', 'guided.html');
    const stack = fileSmoke;
    const peer = t.url(t.fixtures, 'guided', 'peer.html');
    const singleSelf = t.url(t.fixtures, 'guided', 'single-self.html');
    const F = "document.querySelector('#journey-frame').contentDocument";
    const ev = (expression) => B.ev(expression.replaceAll('$F', F));
    const hashIs = async (value) => {
      for (let i = 0; i < 40; i++) {
        if (await ev(`$F.location.hash===${JSON.stringify(value)}`)) {
          await new Promise((resolve) => setTimeout(resolve, 100));
          return true;
        }
        await new Promise((resolve) => setTimeout(resolve, 50));
      }
      return false;
    };
    const openPage = async (url) => {
      await B.viewport(1440, 900);
      await B.open(url);
      for (let i = 0; i < 40; i++) {
        if (await B.ev("!!document.querySelector('#journey-frame')?.contentDocument?.querySelector('#content h1')")) return;
        await new Promise((resolve) => setTimeout(resolve, 50));
      }
      throw new Error('guided review iframe did not render: '+JSON.stringify(B.errors));
    };

    await openPage(fileSmoke);
    t.check('file protocol assembles the guided review iframe', await B.ev("!!document.querySelector('#journey-frame')&&!!document.querySelector('#journey-frame').contentDocument.querySelector('#content h1')"));
    await openPage(stack);
    t.check('guided stack opens on overview and starts with first PR', await ev(`$F.location.hash==='#overview'&&!!$F.querySelector('[data-continue][href="#pr/A"]')`));
    t.check('overview links each PR to its own route', await ev(`!!$F.querySelector('#side a[href="#pr/A"]')&&!!$F.querySelector('#side a[href="#pr/B"]')&&!!$F.querySelector('#side a[href="#pr/C"]')`));
    await ev(`$F.querySelector('[data-continue]').click()`);
    t.check('start review opens PR A intent', await hashIs('#pr/A') && await ev(`!!$F.querySelector('.j-premeta')&&$F.querySelectorAll('.j-layer').length===1`));
    t.check('intent example shows its first case and folds remaining examples', await ev(`!!$F.querySelector('.example-set[data-example-kind="intent"] .example-case')&&$F.querySelector('.example-set[data-example-kind="intent"] .example-case').textContent.includes('Single item')&&$F.querySelectorAll('.example-set[data-example-kind="intent"] .example-more .example-case').length===1&&!$F.querySelector('.example-more').open`));
    await ev(`$F.querySelector('.example-more summary').click()`);
    t.check('additional examples expand on demand', await ev(`$F.querySelector('.example-more').open&&!!$F.querySelector('.example-more .example-case').offsetParent`));
    await ev(`$F.location.hash='#pr/B'`);
    t.check('two-layer PR keeps both code layers visible', await hashIs('#pr/B') && await ev(`$F.querySelectorAll('.j-layer').length===2`));
    await ev(`$F.location.hash='#pr/C'`);
    t.check('five-layer PR keeps all layers visible', await hashIs('#pr/C') && await ev(`$F.querySelectorAll('.j-layer').length===5`));
    await ev(`$F.location.hash='#pr/A'`);
    await hashIs('#pr/A');
    await ev(`$F.querySelector('[data-complete="A"]').click()`);
    t.check('completing a walkthrough advances to the next PR', await hashIs('#pr/B'));
    await openPage(stack);
    t.check('walkthrough progress survives a page reload', await ev(`$F.location.hash==='#overview'&&$F.querySelector('#side .j-progress').textContent.includes('1 of 3')`));
    await ev(`$F.location.hash='#overview'`);
    t.check('overview continue resumes at the first incomplete PR', await ev(`$F.querySelector('[data-continue]').getAttribute('href')==='#pr/B'`));

    await ev(`$F.location.hash='#findings'`);
    t.check('stack findings include a representative example', await hashIs('#findings') && await ev(`!!$F.querySelector('.issue .example-set[data-example-kind="finding"] .example-case')`));
    await ev(`$F.querySelector('[data-note]').value='Keep the request bounded';$F.querySelector('[data-note]').dispatchEvent(new Event('input',{bubbles:true}))`);
    await ev(`$F.querySelector('[data-decision="accept"]').click()`);
    t.check('decision rerender retains reviewer note and selection', await ev(`$F.querySelector('[data-note]').value==='Keep the request bounded'&&$F.querySelector('[data-decision="accept"]').getAttribute('aria-pressed')==='true'`));
    const saved = await B.ev("Object.keys(localStorage).some(k=>k.startsWith('review-map:journey:self:'))&&Object.values(localStorage).some(x=>x.includes('Keep the request bounded'))");
    t.check('decision and note are saved under the self-review namespace', saved);
    await ev(`$F.querySelector('#preview').click()`);
    t.check('decision export opens editable Markdown without explanatory examples', await ev(`!!$F.querySelector('#draft')&&$F.querySelector('#draft').value.includes('Keep the request bounded')&&!$F.querySelector('#draft').value.includes('Single item')&&!$F.querySelector('#draft').value.includes('Unexpected response')`));
    await ev(`$F.querySelector('[data-download-draft]').click()`);
    t.check('decision export offers Markdown download', await ev(`!!$F.querySelector('[data-download-draft]')`));
    await ev(`$F.querySelector('#close').click();$F.location.hash='#summary'`);
    t.check('accepted recommendation appears in agent-task preview without notes or examples', await hashIs('#summary') && await ev(`!!$F.querySelector('[data-agent-preview]')`));
    await ev(`$F.querySelector('[data-agent-preview]').click()`);
    t.check('agent preview contains only the accepted action', await ev(`$F.querySelector('#draft').value.includes('Handle an absent item list as an empty array.')&&!$F.querySelector('#draft').value.includes('Keep the request bounded')&&!$F.querySelector('#draft').value.includes('Unexpected response')`));
    await ev(`$F.querySelector('#close').click()`);
    await ev(`$F.querySelector('[data-full-report]').click()`);
    t.check('full report escape opens classic report', await B.ev("location.hash==='#classic'&&document.querySelector('#classic-report')&&!document.querySelector('#classic-report').hidden"));
    await B.ev("location.hash='#guided'");
    t.check('return from classic report restores guided UI', await B.ev("document.querySelector('#scenario-host').hidden===false&&document.querySelector('#classic-report').hidden"));

    await openPage(singleSelf);
    t.check('a self-review report with one PR opens its intent directly', await ev(`$F.location.hash==='#pr/P'&&!!$F.querySelector('.j-premeta')&&$F.querySelector('h1')?.textContent.includes('Stock limit')`));

    await openPage(peer);
    t.check('peer page opens directly on its single PR intent', await ev(`$F.location.hash==='#overview'&&!!$F.querySelector('.j-premeta')&&$F.querySelectorAll('.j-layer').length===2`));
    t.check('peer intent has an example', await ev(`!!$F.querySelector('.example-set[data-example-kind="intent"] .example-case')`));
    await ev(`$F.location.hash='#findings'`);
    t.check('peer comment has a finding example', await hashIs('#findings') && await ev(`!!$F.querySelector('.example-set[data-example-kind="finding"] .example-case')`));
    await ev(`$F.querySelector('[data-edit]').value='Please validate the missing case.';$F.querySelector('[data-edit]').dispatchEvent(new Event('input',{bubbles:true}));$F.querySelector('[data-include]').checked=true;$F.querySelector('[data-include]').dispatchEvent(new Event('change',{bubbles:true}))`);
    await ev(`$F.querySelector('#preview').click()`);
    t.check('peer export includes selected comment and excludes examples', await ev(`$F.querySelector('#draft').value.includes('Please validate the missing case.')&&!$F.querySelector('#draft').value.includes('Example input')`));
    t.check('peer export exposes copy and Markdown download actions', await ev(`!!$F.querySelector('[data-copy-draft]')&&!!$F.querySelector('[data-download-draft]')`));
    await ev(`Object.defineProperty($F.defaultView.navigator.clipboard,'writeText',{configurable:true,value:(text)=>{$F.defaultView.__copied=text;return Promise.resolve()}});$F.querySelector('[data-copy-draft]').click()`);
    await new Promise((resolve) => setTimeout(resolve, 100));
    const clipboard = await ev(`$F.defaultView.__copied`);
    t.check('copy exports the selected peer comment without examples', clipboard.includes('Please validate the missing case.') && !clipboard.includes('Over stock'), clipboard);
    await ev(`$F.querySelector('#close').click()`);

    await B.viewport(390, 844);
    await ev("$F.location.hash='#overview'");
    await new Promise((resolve) => setTimeout(resolve, 200));
    const mobile = await ev(`({doc:$F.documentElement.scrollWidth,win:$F.defaultView.innerWidth,body:$F.body.scrollWidth})`);
    t.check('peer overview has no mobile horizontal overflow', mobile.doc <= mobile.win && mobile.body <= mobile.win, mobile);
    await t.shot('guided-peer-mobile', '#journey-frame');
    for (const [page, count] of [['single-v2', 1], ['peer-v2', 1], ['stack-v2', 3]]) {
      await openPage(t.url(t.fixtures, 'guided', page + '.html'));
      const click = async sel => ev(`$F.querySelector(${JSON.stringify(sel)}).click()`);
      const navigate = async route => {
        await click(`.prototype a[href="#${route}"]`);
        t.check(page + ' opens ' + route, await hashIs('#' + route));
      };
      t.check(page + ' starts on Glance', await hashIs('#glance'));
      await click('.audit > details > summary');
      t.check(page + ' shows scoped decisions and honest coverage', await ev(`
        $F.querySelectorAll('.audit > details').length === 3 &&
        $F.querySelector('.audit details[open]').textContent.includes('Boundary </script>') &&
        $F.querySelector('.audit details:last-child summary').textContent.includes('unavailable')`));
      t.check(page + ' adapts its dependency graph', await ev(`$F.querySelectorAll('.v2-node').length`) === (count === 1 ? 0 : count));
      t.check(page + ' has one primary navigation', await ev(`$F.querySelector('#side').hidden &&
        $F.querySelector('#top').hidden && $F.querySelectorAll('.v2-tabs a').length === ${count === 1 ? 3 : 4}`));
      if (count === 1) {
        await click('[data-v2="version:0"]');
        t.check(page + ' switches the flow to before', await ev(`$F.querySelector('[data-v2="version:0"]').getAttribute('aria-pressed')==='true' && !!$F.querySelector('.cols .table')`));
        await click('[data-v2="version:1"]');
      } else {
        t.check('risk comes from findings, including unassessed PRs', await ev(`Array.from($F.querySelectorAll('.v2-node'), n => n.dataset.risk).join(',')`) === 'Unrated,Unrated,Medium');
      }
      if (count > 1) {
        await click('[data-v2="node:2"]');
        t.check('stack selects last PR', await ev(`!!$F.querySelector('[data-v2="review-pr:2"]')`));
      }
      await navigate('review');
      t.check(page + ' starts on the first risk-ranked hunk', await ev(`$F.querySelector('.v2-queue button').getAttribute('aria-pressed')==='true'`));
      t.check(page + ' review has no global verification list', await ev(`!$F.querySelector('.expected-behaviors,.verification-evidence,.failed-cases')`));
      await navigate('understand');
      t.check(page + ' shows the correct diagram', await ev(`!!$F.querySelector('${count === 1 ? '.flow .box' : '.seq .shaft'}')`));
      t.check(page + ' keeps verification out of the global walkthrough', await ev(`!$F.body.textContent.includes('Invariants & evidence')`));
      await click(`[data-v2="step:${count === 1 ? 0 : 2}"]`);
      t.check(page + ' shows the current expected behavior', await ev(`!!$F.querySelector('.expected-behaviors')&&$F.querySelector('.expected-behaviors').textContent.includes('The boundary stays visible.')`));
      if (count > 1) t.check('expectations follow the selected step', await ev(`!$F.querySelector('.expected-behaviors').textContent.includes('Valid input is accepted.')`));
      await ev(`$F.location.hash='#checks'`);
      await new Promise((resolve) => setTimeout(resolve, 150));
      t.check(page + ' separates verification results', await ev(`Array.from($F.querySelectorAll('.verification-evidence'),x=>x.textContent).join(' ').includes('Valid input passed.')&&Array.from($F.querySelectorAll('.verification-evidence'),x=>x.textContent).join(' ').includes('No browser run recorded.')`));
      t.check(page + ' links the failed check to its specific finding', await ev(`!!$F.querySelector('.verification-pr a[href="#findings/0"]')`));
      await ev(`Array.from($F.querySelectorAll('.verification-evidence')).find(x=>x.textContent.includes('No browser run recorded.')).querySelector('[data-v2^="trace:"]').click()`);
      t.check(page + ' traces to the selected local step', await hashIs('#understand') && await ev(`!!$F.querySelector('.expected-behaviors')&&$F.querySelector('.expected-behaviors').textContent.includes('The boundary stays visible.')`));
      await ev(`$F.location.hash='#checks'`);
      await new Promise((resolve) => setTimeout(resolve, 150));
      await ev(`$F.querySelector('.verification-pr a[href="#findings/0"]').click()`);
      await new Promise((resolve) => setTimeout(resolve, 150));
      t.check(page + ' opens the linked failed evidence', await hashIs('#findings/0') && await ev(`!!$F.querySelector('.failed-cases')&&$F.querySelector('.failed-cases').textContent.includes('Retry produced duplicates.')&&$F.querySelector('.evidence-methods').textContent.includes('Integration test')`));
      await ev(`$F.location.hash='#understand'`);
      await new Promise((resolve) => setTimeout(resolve, 150));
      await ev(`(() => {const s=$F.querySelector('[data-v2-select="case"]');s.value='1';s.dispatchEvent(new ($F.defaultView.Event)('change',{bubbles:true}))})()`);
      t.check(page + ' replays retry steps', await ev(`$F.querySelectorAll('[data-v2^="step:"]').length===2`));
      if (count > 1) {
        const comparison = () => ev(`(() => {
          const cards = [...$F.querySelectorAll('.scenario-comparison > div')];
          const [before, after] = cards.map(c => c.getBoundingClientRect());
          return {
            values: cards.map(c => c.querySelector('dd').textContent),
            stacked: after.top > before.bottom,
            adjacent: after.left > before.right && after.top === before.top,
            fits: cards.every(c => c.scrollWidth <= c.clientWidth)
          };
        })()`);
        await B.viewport(390, 844);
        const phone = await comparison();
        t.check('stacks scenario outcomes on mobile', phone.stacked && phone.fits && phone.values.join('|') === 'Absent|Repeated', phone);
        await B.viewport(1440, 900);
        const desktop = await comparison();
        t.check('compares outcomes side by side on desktop', desktop.adjacent && desktop.fits, desktop);
      }
      await click('[data-v2^="mark:"]');
      await ev(`(() => {const n=$F.querySelector('[data-manual]');n.value='Check retry safety';n.dispatchEvent(new ($F.defaultView.Event)('input',{bubbles:true}))})()`);
      await click('[data-v2^="open:"]');
      t.check(page + ' opens shared hunk', await hashIs('#review') && await ev(`!!$F.querySelector('[data-v2^="mark:"][aria-pressed=true]')`));
      await click('[data-v2="mode:0"]');
      t.check(page + ' deduplicates retry, retains notes', await ev(`$F.querySelectorAll('[data-v2^="pick:"]').length===1 && $F.querySelector('[data-manual]').value==='Check retry safety'`));
      await click('[data-v2="mode:1"]');
      t.check(page + ' shares progress with risk queue', await ev(`!!$F.querySelector('[data-v2^="mark:"][aria-pressed=true]')`));
      await navigate('release');
      t.check(page + ' shows rollout controls', await ev(`$F.querySelectorAll('.deploy input').length`) === count);
      await click('[data-v2="none"]');
      await click('[data-v2="flag"]');
      t.check(page + ' detects incompatible rollout', await ev(`$F.querySelector('.v2-detail').textContent.includes('Required API is missing')`));
      await click('[data-v2="all"]');
      t.check(page + ' recomputes after deployment', await ev(`!$F.querySelector('.v2-detail').textContent.includes('Required API is missing')`));
      await B.viewport(390, 844);
      await navigate('glance');
      t.check(page + ' fits mobile', await ev(`$F.documentElement.scrollWidth <= $F.defaultView.innerWidth`));
    }

    for (const [page, prCount] of [['single-v2-reader', 1], ['peer-v2-reader', 1], ['stack-v2-reader', 3], ['independent-reader', 3]]) {
      await openPage(t.url(t.fixtures, 'guided', page + '.html'));
      const go = async route => { await ev(`$F.location.hash=${JSON.stringify('#'+route)}`); return hashIs('#'+route); };
      const click = async sel => { await ev(`$F.querySelector(${JSON.stringify(sel)}).click()`); await new Promise(r=>setTimeout(r,150)); };
      t.check(page + ' defaults to the reader', await hashIs('#reader') && await ev(`!!$F.querySelector('.rm-reader .route')`));
      t.check(page + ' exposes full report', await ev(`!!$F.querySelector('[data-full-report]')`));
      if(page==='independent-reader') t.check('independent PRs have no forced links',await ev(`!!$F.querySelector('.rm-independent')&&!$F.querySelector('.rm-relation')`));
      if(page==='stack-v2-reader') t.check('dependent PRs explain their links',await ev(`$F.querySelectorAll('.rm-relation').length===3`));
      await go('reader/story/0');
      t.check(page + ' orders context, problem, change and example', await ev(`(() => {
        const nodes=['.context','.problem','.change','.sample'].map(s=>$F.querySelector(s));
        return nodes.every(Boolean)&&nodes.slice(1).every((n,i)=>!!(nodes[i].compareDocumentPosition(n)&4));
      })()`));
      t.check(page + ' keeps other examples collapsed', await ev(`!!$F.querySelector('details.examples')&&!$F.querySelector('details.examples').open`));
      await click('details.examples summary');
      t.check(page + ' expands examples', await ev(`$F.querySelector('details.examples').open`));
      await click('details.reader-implementation summary');
      t.check(page + ' expands actual diff', await ev(`!!$F.querySelector('details.reader-implementation[open] .target')`));
      await go('reader/review/0');
      t.check(page + ' finding has evidence, recommendation and code', await ev(`!!$F.querySelector('.reader-evidence .reader-implementation')&&!!$F.querySelector('.reader-recommendation')&&!!$F.querySelector('.reader-work')`));
      const choose = async mode => click('[data-reader-decision="'+mode+'"]');
      const input = async (selector, value) => ev(`(() => {
        const n=$F.querySelector(${JSON.stringify(selector)});
        n.value=${JSON.stringify(value)};
        n.dispatchEvent(new ($F.defaultView.Event)('input',{bubbles:true}));return true
      })()`);
      const value = async selector => ev(`$F.querySelector(${JSON.stringify(selector)}).value`);
      const markdown = async () => ev(`$F.defaultView.eval('readerMarkdown()')`);
      const count = async () => ev(`Number($F.querySelector('.reader-queue b').textContent)`);
      await go('reader/decision');
      t.check(page + ' disables copying an empty review', await ev(`$F.querySelector('[data-reader-copy]').disabled&&!!$F.querySelector('.reader-draft-empty')`));
      await go('reader/review/0');
      t.check(page + ' shows authored verification and four unselected choices', await ev(`
        $F.querySelector('.reader-evidence').textContent.includes('Use a disposable test account.') &&
        $F.querySelector('.reader-evidence').textContent.includes('The saved boundary remains visible.') &&
        [...$F.querySelectorAll('.reader-decisions [data-reader-decision]')].map(b=>b.dataset.readerDecision).join(',')==='question,fix,later,dismissed' &&
        [...$F.querySelectorAll('.reader-decisions button')].every(b=>b.getAttribute('aria-pressed')==='false') &&
        !$F.querySelector('#reader-comment') && !!$F.querySelector('.reader-alternatives')
      `));
      t.check(page + ' offers a scoped verification prompt', await ev(`!!$F.querySelector('.reader-evidence [data-verification-copy]')`));
      await click('.reader-evidence [data-verification-preview]');
      const prompt = await value('.reader-evidence .agent-preview-body textarea');
      t.check(page + ' previews pinned verification instructions', ['Use a disposable test account.','Open the editor.','Save and reopen the task.','The saved boundary remains visible.','PASS, FAIL or BLOCKED','Reviewed revision'].every(s=>prompt.includes(s)), prompt);
      const head = await ev(`$F.defaultView.eval('byPR.get(readerFindingPr(findings[0])).head || byPR.get(readerFindingPr(findings[0])).sha')`);
      t.check(page + ' pins the exact finding revision', !!head && prompt.includes(head), head);
      await ev(`Object.defineProperty($F.defaultView.navigator,'clipboard',{configurable:true,value:{writeText:async text=>{$F.defaultView.__promptCopy=text}}});$F.querySelector('[data-verification-copy]').click()`);
      await new Promise(r=>setTimeout(r,150));
      t.check(page + ' copies the exact prompt without adding a review comment', await ev(`$F.defaultView.__promptCopy===$F.querySelector('.reader-evidence .agent-preview-body textarea').value&&Number($F.querySelector('.reader-queue b').textContent)===0`));
      await choose('question');
      t.check(page + ' immediately includes a question', await count()===1 && !!(await value('#reader-comment')) && await ev(`$F.querySelector('[data-reader-decision="question"]').getAttribute('aria-pressed')==='true'`));
      await input('#reader-comment','Question draft for boundary');
      await input('#reader-private-note','Private reviewer note');
      t.check(page + ' autosaves without copying private notes', (await markdown()).includes('Question draft for boundary') && !(await markdown()).includes('Private reviewer note'));
      await choose('fix');
      await input('#reader-comment','Fix draft for boundary');
      t.check(page + ' switching mode replaces the included comment', await count()===1 && (await markdown()).includes('Fix draft for boundary') && !(await markdown()).includes('Question draft for boundary'));
      await choose('question');
      t.check(page + ' keeps independent mode drafts', await value('#reader-comment')==='Question draft for boundary');
      await input('#reader-comment','');
      t.check(page + ' removes an empty comment immediately', await count()===0 && !(await markdown()).includes('Question draft for boundary'));
      await input('#reader-comment','Final boundary question');
      for(const mode of ['later','dismissed']){
        await choose(mode);
        t.check(page + ' excludes '+mode+' and private text', await count()===0 && !(await markdown()).includes('Final boundary question') && !(await markdown()).includes('Private reviewer note') && await ev(`!$F.querySelector('#reader-comment')`));
      }
      await choose('question');
      t.check(page + ' restores the selected draft', await count()===1 && await value('#reader-comment')==='Final boundary question');
      await click('.reader-alternatives summary');
      await choose('alt0');
      await input('#reader-comment','Alternative boundary approach');
      t.check(page + ' includes an alternative in one click', await count()===1 && (await markdown()).includes('Alternative boundary approach') && !(await markdown()).includes('Final boundary question'));
      await choose('open');
      t.check(page + ' clear keeps the draft private', await count()===0 && !(await markdown()).includes('Alternative boundary approach'));
      await choose('question');
      if(page==='stack-v2-reader'){
        await go('reader/review/1');await choose('fix');await input('#reader-comment','Sibling client fix');
        await go('reader/review/2');await choose('question');await input('#reader-comment','Service question');
      }
      await go('reader/decision');
      t.check(page + ' has an editable local review without verdicts', await ev(`!!$F.querySelector('[data-reader-copy]')&&!$F.querySelector('[data-reader-verdict]')`));
      const md=await markdown();
      t.check(page + ' exports only selected comments', md.includes('Final boundary question') && !md.includes('Private reviewer note') && !md.includes('Fix draft for boundary') && !md.includes('Alternative boundary approach'),md);
      if(page==='stack-v2-reader') t.check('review groups sibling file comments across PRs',md.includes('Sibling client fix')&&md.includes('Service question'),md);
      await click('[data-reader-edit]');
      await input('#reader-draft-edit','Edited review comment');
      await click('[data-reader-save]');
      t.check(page + ' saves review edits', (await markdown()).includes('Edited review comment'));
      await click('[data-reader-remove]');
      t.check(page + ' removes a review comment', !(await markdown()).includes('Edited review comment'));
      await click('[data-reader-undo]');
      t.check(page + ' undoes removal', (await markdown()).includes('Edited review comment'));
      await ev(`Object.defineProperty($F.defaultView.navigator,'clipboard',{configurable:true,value:{writeText:async text=>{$F.defaultView.__reviewCopy=text}}});$F.querySelector('[data-reader-copy]').click()`);
      await new Promise(r=>setTimeout(r,150));
      t.check(page + ' copies the full Markdown review', await ev(`$F.defaultView.__reviewCopy=== $F.defaultView.eval('readerMarkdown()')`));
      await ev(`Object.defineProperty($F.defaultView.navigator,'clipboard',{configurable:true,value:{writeText:async()=>{throw Error('denied')}}});$F.execCommand=()=>false;$F.querySelector('[data-reader-copy]').click()`);
      await new Promise(r=>setTimeout(r,150));
      t.check(page + ' offers selected text when copy is denied', await ev(`!$F.querySelector('.reader-copy-fallback').hidden && $F.querySelector('#reader-copy-text').selectionStart===0 && $F.querySelector('#reader-copy-text').selectionEnd===$F.querySelector('#reader-copy-text').value.length`));
      await openPage(t.url(t.fixtures, 'guided', page + '.html'));
      await go('reader/decision');
      t.check(page + ' restores saved review after reload', (await markdown()).includes('Edited review comment'));
      await go('checks');
      t.check(page + ' only offers verification prompts for unverified checks', await ev(`[...$F.querySelectorAll('.verification-evidence')].every(c=>!!c.querySelector('[data-verification-copy]')===(c.querySelector('.check-heading .badge')?.textContent.trim()==='unverified'))`));
      t.check(page + ' includes unlinked verification prompts', await ev(`[...$F.querySelectorAll('.verification-evidence')].some(c=>c.textContent.includes('Keyboard navigation works')&&!!c.querySelector('[data-verification-copy]'))`));
      if(page==='stack-v2-reader'){
        t.check('verification prompts stay on the owning PR and step', await ev(`(() => {
          const cards=[...$F.querySelectorAll('.verification-evidence')];
          const linked=cards.find(c=>c.textContent.includes('Boundary remains visible'))?.querySelector('.agent-preview-body textarea')?.value;
          const standalone=cards.find(c=>c.textContent.includes('Keyboard navigation works'))?.querySelector('.agent-preview-body textarea')?.value;
          const heads=$F.defaultView.eval("['A','C'].map(id=>byPR.get(id).head||byPR.get(id).sha)");
          return !!linked&&!!standalone&&heads[0]!==heads[1]&&
            linked.includes(heads[1])&&!linked.includes(heads[0])&&linked.includes('web/ui/ItemList.tsx')&&!linked.includes('src/logic/item.service.ts')&&
            standalone.includes(heads[0])&&!standalone.includes(heads[1])&&standalone.includes('src/logic/item.service.ts')&&!standalone.includes('web/ui/ItemList.tsx')&&
            linked.includes('The saved boundary remains visible.')&&standalone.includes('Keyboard focus stays visible.')&&
            !linked.includes('Keyboard focus stays visible.')&&!standalone.includes('The saved boundary remains visible.');
        })()`));
      }
      await go('reader/review/0');
      t.check(page + ' restores private note locally', await value('#reader-private-note')==='Private reviewer note');
      for(const legacy of ['review','findings','checks']) t.check(page + ' keeps '+legacy+' available', await go(legacy));
    }
    await openPage(t.url(t.fixtures, 'guided', 'legacy-reader.html'));
    await ev(`$F.location.hash='#reader/review/0'`);
    t.check('legacy reader supports findings without authored guides', await hashIs('#reader/review/0') && await ev(`!!$F.querySelector('.reader-work')&&$F.querySelector('.reader-evidence').textContent.includes('Confirm the expected client response.')`));
    await ev(`$F.location.hash='#checks'`);
    await hashIs('#checks');
    t.check('legacy pending checks retain a verification prompt', await ev(`[...$F.querySelectorAll('.verification-evidence')].some(c=>c.textContent.includes('Boundary remains visible')&&!!c.querySelector('[data-verification-copy]'))`));
    await openPage(t.url(t.fixtures, 'guided', 'peer-v2-reader.html'));
    await ev(`$F.location.hash='#reader/review/0'`);
    await hashIs('#reader/review/0');
    await ev(`$F.querySelector('[data-reader-decision="question"]').click()`);
    await ev(`(() => {const n=$F.querySelector('#reader-comment');n.value='Peer-only isolation marker';n.dispatchEvent(new ($F.defaultView.Event)('input',{bubbles:true}));return true})()`);
    await openPage(t.url(t.fixtures, 'guided', 'single-v2-reader.html'));
    t.check('self and peer reviews keep separate local drafts', await ev(`!$F.defaultView.eval('readerMarkdown()').includes('Peer-only isolation marker')`));
    // Transfer only this isolated test report's local state between two files
    // with the same report key and different authored guidance.
    const setInput = async (selector, value) => ev(`(() => {
      const n=$F.querySelector(${JSON.stringify(selector)});n.value=${JSON.stringify(value)};
      n.dispatchEvent(new ($F.defaultView.Event)('input',{bubbles:true}));return true
    })()`);
    const route = async hash => { await ev(`$F.location.hash=${JSON.stringify(hash)}`); return hashIs(hash); };
    const chooseGuide = async mode => { await ev(`$F.querySelector('[data-reader-decision="${mode}"]').click()`); await new Promise(r=>setTimeout(r,150)); };
    await route('#reader/review/0');
    await chooseGuide('question');await setInput('#reader-comment','Old question variant');
    await chooseGuide('fix');await setInput('#reader-comment','Old fix variant');
    await setInput('#reader-private-note','Private guide note');
    const savedGuideState = await ev(`$F.defaultView.eval('storedRead(key)')`);
    await openPage(t.url(t.fixtures, 'guided', 'revised-guide.html'));
    await ev(`$F.defaultView.eval(${JSON.stringify('storedWrite(key,'+JSON.stringify(savedGuideState)+')')})`);
    await openPage(t.url(t.fixtures, 'guided', 'revised-guide.html'));
    await route('#reader/decision');
    t.check('changed guide clears included comments until reviewed again', await ev(`$F.defaultView.eval('readerMarkdown()')===''&&$F.querySelector('[data-reader-copy]').disabled`));
    const archive = await ev(`$F.querySelector('.reader-stale-text')?.value`);
    t.check('changed guide preserves old variants and notes privately', !!archive&&['Old question variant','Old fix variant','Private guide note'].every(s=>archive.includes(s)), archive);
    await route('#reader/review/0');await chooseGuide('question');
    t.check('changed guide presents the new suggestion', await ev(`$F.querySelector('#reader-comment').value==='Can the new boundary be checked?'`));
    const revisedMarkdown = await ev(`$F.defaultView.eval('readerMarkdown()')`);
    t.check('new selection excludes archived text from export', revisedMarkdown.includes('Can the new boundary be checked?')&&!['Old question variant','Old fix variant','Private guide note'].some(s=>revisedMarkdown.includes(s)), revisedMarkdown);
    await B.open(t.url(t.fixtures, 'guided', 'single-v2-reader.html') + '#read/0');
    let outerReader = false;
    for (let i=0;i<60;i++) {
      try {
        outerReader = await B.ev("!!document.querySelector('#scenario-host:not([hidden])') && document.querySelector('#classic-report').hidden && !!document.querySelector('#journey-frame')?.contentDocument?.querySelector('.rm-reader .context-home')");
      } catch (_) { /* iframe is still loading */ }
      if (outerReader) break;
      await new Promise(r=>setTimeout(r,50));
    }
    t.check('outer #read/0 opens guided Overview instead of classic report', outerReader);
    t.noErrors('guided and peer review have no uncaught browser errors');
  },
};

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
      throw new Error('guided review iframe did not render');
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
      await navigate('understand');
      t.check(page + ' shows the correct diagram', await ev(`!!$F.querySelector('${count === 1 ? '.flow .box' : '.seq .shaft'}')`));
      await ev(`(() => {const s=$F.querySelector('[data-v2-select="case"]');s.value='1';s.dispatchEvent(new $F.defaultView.Event('change',{bubbles:true}))})()`);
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
      await ev(`(() => {const n=$F.querySelector('[data-manual]');n.value='Check retry safety';n.dispatchEvent(new $F.defaultView.Event('input',{bubbles:true}))})()`);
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

    t.noErrors('guided and peer review have no uncaught browser errors');
  },
};

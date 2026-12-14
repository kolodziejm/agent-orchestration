'use strict';
// REQUIREMENT: scenario-first pages open on Understand, link flow steps to exact diff lines,
// preserve decisions and notes, produce an editable agent prompt, and keep the original
// full report available in the same page. Authored content is text.
module.exports = {
  name: 'scenarios',
  weight: 5,
  needs: ['chrome'],
  async run(t) {
    const B = t.B;
    const PAGE = t.url(t.fixtures, 'scenarios', 'review.html');
    const R = "document.querySelector('#scenario-host').shadowRoot";
    const ev = (expression) => B.ev(expression.replaceAll('$R', R));
    const clickByText = (selector, label) => ev(`(function(){var r=$R,e=[].find.call(r.querySelectorAll(${JSON.stringify(selector)}),function(x){return x.textContent.trim()===${JSON.stringify(label)}});if(!e)throw new Error('missing '+${JSON.stringify(label)});e.click();return true;})()`);
    const hashIs = async (value) => {
      for (let i = 0; i < 30; i++) {
        if (await B.ev(`location.hash===${JSON.stringify(value)}`)) return true;
        await new Promise((resolve) => setTimeout(resolve, 50));
      }
      return false;
    };
    await t.fresh(PAGE, { steps: false });
    t.check('scenario page opens with the English Understand view', await ev(`!!$R&&$R.querySelector('h1')?.textContent==='Batch upload'&&$R.textContent.includes('Before and after')`));
    await ev(`$R.querySelector('a.project').click()`);
    t.check('project overview explains the change and offers a starting point', await hashIs('#overview/0/0') && await ev(`$R.querySelector('h1')?.textContent==='Batch uploads'&&$R.textContent.includes('Uploads now accept batches of files')`));
    await ev(`$R.querySelector('#side a[href^="#understand/"]').click()`);
    t.check('story overview and causal flow render as text', await hashIs('#understand/0/0') && await ev(`$R.querySelector('h1')?.textContent==='Batch upload'&&$R.textContent.includes('A user selects more than one file')&&$R.querySelectorAll('.flow a').length===2`));

    await ev(`$R.querySelector('.flow a').click()`);
    t.check('a flow step opens Explore with the linked changed line', await hashIs('#explore/0/0') && await ev(`!!$R.querySelector('.current')&&$R.textContent.includes('Step 1 of 2')`));
    await clickByText('.row.actions a', 'Next');
    t.check('next walkthrough step changes the highlighted diff', await hashIs('#explore/0/1') && await ev(`!!$R.querySelector('.current')&&$R.textContent.includes('Step 2 of 2')`));

    await clickByText('header a', 'Review');
    t.check('Review presents a recommendation and its alternative', await hashIs('#review/0/1') && await ev(`!!$R.querySelector('#issue-0')&&$R.querySelector('#issue-0').textContent.includes('AI recommendation')&&$R.querySelector('#issue-0').textContent.includes('Add a maximum batch size')`));
    await ev(`$R.querySelector('#issue-0 [data-choice="accept"]').click()`);
    t.check('accepted recommendation updates the review summary', await ev(`$R.querySelector('#issue-0').textContent.includes('Recommendation accepted')&&$R.textContent.includes('Recommendations accepted')`));
    const key = await B.ev("JSON.parse(document.getElementById('scenario-data').textContent).storageKey");
    const stored = await B.ev(`localStorage.getItem('review-scenarios:'+${JSON.stringify(key)})`);
    t.check('choice persists under the scenario storage key', !!stored && stored.includes('risk-upload-size'), stored);

    await ev(`$R.querySelector('#issue-0 [data-note]').value='Keep the request limit';$R.querySelector('#issue-0 [data-note]').dispatchEvent(new Event('input',{bubbles:true}))`);
    await B.ev('location.reload()');
    await new Promise((resolve) => setTimeout(resolve, 500));
    t.check('choice and note survive a reload', await ev(`$R.querySelector('#issue-0').textContent.includes('Recommendation accepted')&&$R.querySelector('[data-note]').value==='Keep the request limit'`));

    await ev(`$R.querySelector('#copy').click()`);
    t.check('agent copy opens an editable prompt preview', await ev(`!!$R.querySelector('#draft')&&$R.querySelector('#draft').value.includes('Batch upload')`));
    await ev(`$R.querySelector('#draft').value='# Edited instructions';$R.querySelector('#draft').dispatchEvent(new Event('input',{bubbles:true}))`);
    t.check('prompt preview accepts edits', await ev(`$R.querySelector('#draft').value==='# Edited instructions'`));
    await ev(`$R.querySelector('#close').click()`);
    await ev(`$R.querySelector('#side a[href="#classic"]').click()`);
    t.check('Full report opens the original graph in the same page', await hashIs('#classic') && await B.ev("document.getElementById('classic-report').getBoundingClientRect().height>0&&document.getElementById('scenario-host').getBoundingClientRect().height===0"));
    const back = JSON.stringify("#classic-report > a[href^='#review/']");
    t.check('full report exposes a way back to the scenario review', await B.ev('!!document.querySelector(' + back + ')'));
    await B.ev('document.querySelector(' + back + ').click()');
    t.check('return link restores the scenario view', await B.ev("document.getElementById('scenario-host').getBoundingClientRect().height>0"));
    await B.viewport(1440, 900);
    await B.ev("location.hash='#classic'");
    await hashIs('#classic');
    await B.ev("location.hash='#ws'");
    let workspace = false;
    for (let i = 0; i < 30; i++) {
      if (await B.ev("document.documentElement.classList.contains('g-wsroot')")) { workspace = true; break; }
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    t.check('classic report opens its graph workspace at desktop width', workspace);
    await B.ev("location.hash='#understand/0/0'");
    let scenarioActive = false;
    for (let i = 0; i < 30; i++) {
      if (await B.ev("!document.documentElement.classList.contains('g-wsroot')&&document.querySelector('#scenario-host').getBoundingClientRect().height>0&&!document.querySelector('#scenario-host').inert")) { scenarioActive = true; break; }
      await new Promise((resolve) => setTimeout(resolve, 50));
    }
    t.check('switching from graph workspace restores an active scenario view', scenarioActive);
    t.noErrors('scenario workspace has no uncaught browser errors');
  },
};

(() => {
  const block = id => document.getElementById(id).textContent;
  const host = document.getElementById('scenario-host');
  const frame = document.getElementById('journey-frame');
  const classic = document.getElementById('classic-report');
  const back = document.createElement('a');
  back.href = '#guided';
  back.textContent = 'Return to guided review';
  back.style.cssText = 'display:block;padding:16px;text-align:center;font-weight:600';
  classic.prepend(back);
  const padding = document.body.style.padding;
  window.openFullReport = () => { location.hash = 'classic'; };
  // Accept both a graph key and an unambiguous PR number from a shared link.
  function linkedPR() {
    const match = /^#pr\/([^/]+)$/.exec(location.hash);
    if (!match) return;
    const id = match[1];
    const exact = data.prs.find(p => p.id === id);
    if (exact) return exact;
    const matches = data.prs.filter(p => p.name.match(/#(\d+)\b/)?.[1] === id);
    if (matches.length === 1) return matches[0];
  }
  function switchReport() {
    const pr = linkedPR();
    // Earlier standalone readers used the outer hash. Story positions can
    // change on regeneration, so resume at the overview for these bookmarks.
    const oldReader = data.v2?.reader && /^#(?:read\/\d+|overview|decision|review(?:\/\d+)?)$/.test(location.hash);
    const guided = !location.hash || location.hash === '#guided' || !!pr || !!oldReader;
    if (guided && !classic.hidden) window.dispatchEvent(new Event('review-map:scenarios'));
    document.body.style.padding = guided ? '0' : padding;
    host.hidden = !guided;
    classic.hidden = guided;
    if (guided) {
      if (pr && frame.contentDocument?.getElementById('content')) {
        frame.contentWindow.location.hash = 'pr/' + pr.id;
      }
      frame.focus();
    }
    else requestAnimationFrame(() => {
      window.dispatchEvent(new Event('resize'));
      if (location.hash === '#classic') {
        window.scrollTo(0, 0);
        back.focus();
      } else document.getElementById(location.hash.slice(1))?.scrollIntoView();
    });
  }
  const {title, overview, storageKey, journey} = JSON.parse(block('scenario-data'));
  const data = {title, overview, storageKey, ...journey};
  const diffs = JSON.parse(block('diff-data'));
  for (const file of data.files) file.diff = diffs[file.node][file.index].diff || '';
  // Insert each placeholder once. A diff may itself contain placeholders or HTML.
  const source = block('journey-source');
  const value = JSON.stringify(data).replace(/</g, '\\u003c');
  frame.addEventListener('load', switchReport, {once:true});
  frame.srcdoc = JSON.parse(block('journey-template')).replace(
    /<\x21--DATA-->|\/\*SCRIPT\*\//g, token => token[0] === '<' ? value : source);
  addEventListener('hashchange', switchReport);
  switchReport();
})();

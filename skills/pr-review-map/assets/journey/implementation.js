function implementation(p) {
  const plan = p.intent || p;
  const allFiles = prFiles(p.id);
  const testIds = [...new Set((plan.tests || stories.flatMap((story) => story.tests || [])).filter((id) => fileMap.get(id)?.pr === p.id))];

  const affected = stories.map((story, index) => ({ story, index, ids: scope(index, p.id) })).filter((item) => item.ids.length);
  const scenarioHtml = affected.map(({ story, index }) => {
    const steps=(story.steps||[]).filter(step=>prOf(step)===p.id)
    const role=steps.length?steps.map(x=>x.label).join(' → '):'Related tests or review findings'
    return link('story/'+index+'/'+p.id,'<span class="stretch"><strong>'+e(story.short||story.title)+'</strong><small>'+rich(story.summary)+'</small><small class="purple">'+e(prLabel(p))+' · '+e(role)+'</small></span>'+icon('right'),'line impl-scenario')
  }).join("");

  const stepByFile = new Map();
  stories.forEach((story) => (story.steps || []).forEach((step) => {
    if (prOf(step) !== p.id || !fileMap.has(step.file) || stepByFile.has(step.file)) return;
    stepByFile.set(step.file, { step, story });
  }));
  const ordered = [];
  const used = new Set();
  (plan.layers || []).forEach((layer) => {
    const item = stepByFile.get(layer.file);
    if (item && !used.has(layer.file)) {
      used.add(layer.file);
      ordered.push({ ...item, layer });
    }
  });
  stepByFile.forEach((item, id) => {
    if (!used.has(id)) {
      used.add(id);
      ordered.push({ ...item, layer: null });
    }
  });

  const renderStep = ({ step, story, layer }, index) => {
    const file = fileMap.get(step.file);
    return '<section class="step impl-step" id="implementation-step-' + index + '">' +
      '<span class="num">' + (index + 1) + '</span>' +
      '<div class="between"><div><div class="flex">' +
      (layer?.label ? '<span class="pill purple">' + e(layer.label) + '</span>' : '') +
      '</div>' +
      '<h3>' + e(step.title || step.label || file?.path || 'Code change') + '</h3></div>' +
      link('story/' + stories.indexOf(story)+'/'+p.id, 'Scenario context', 'link') + '</div>' +
      (layer?.detail ? '<p>' + rich(layer.detail) + '</p>' : step.body ? '<p>' + rich(step.body) + '</p>' : '') +
      snippet(step) +
      '</section>';
  };
  const core = ordered.slice(0, 3).map(renderStep).join("");
  const extraSteps = ordered.slice(3);
  const walkthrough = ordered.length
    ? core + (extraSteps.length
      ? '<details class="fold impl-more"><summary>More code in this walkthrough · ' + extraSteps.length + ' ' + (extraSteps.length === 1 ? 'file' : 'files') + '</summary>' + extraSteps.map((item, index) => renderStep(item, index + 3)).join("") + '</details>'
      : '')
    : '<div class="panel"><p>No code walkthrough steps are linked to this pull request yet.</p></div>';

  const tests = testIds.map((id) => fileMap.get(id)).filter(Boolean);
  const covered = new Set([...ordered.map((item) => item.step.file), ...testIds]);
  const otherCount = allFiles.filter((file) => !covered.has(file.id)).length;
  const findingsForPr = findings.filter((finding) => prOf(finding) === p.id);
  const reviewTitle = peer ? 'Suggested comments' : 'Review decisions';
  const reviewContent = findingsForPr.length
    ? findingsForPr.map((finding) => issue(finding)).join("")
    : '<div class="panel"><p>No review findings are recorded for this pull request.</p></div>';
  const discussionLink = peer && peer.discussion?.length
    ? '<div class="actions">' + link('discussion', 'PR discussion ' + icon('arrow'), 'link') + '</div>'
    : '';

  return section('Scenarios') +
    (scenarioHtml ? '<div class="box">'+scenarioHtml+'</div>' : '<div class="panel"><p>No scenarios are linked to this pull request.</p></div>') +
    section('Code walkthrough', ordered.length ? badge(num(ordered.length,'file')) : '') +
    '<div class="impl-walkthrough">' + walkthrough + '</div>' +
    section('Tests', tests.length ? badge(num(tests.length,'file')) : '') +
    (tests.length ? fileRows(tests) : '<div class="panel"><p>No changed test files are linked to this pull request.</p></div>') +
    section('Verification') +
    '<div class="panel"><p>' + (p.verification ? rich(checkText(p)) : 'No verification details are recorded for this pull request.') + '</p></div>' +
    section(reviewTitle, discussionLink) + reviewContent +
    section('Other changed files', link('files/' + p.id, 'Open all ' + allFiles.length + ' changed files ' + icon('arrow'), 'btn')) +
    '<p class="small">' + (otherCount
      ? otherCount + ' ' + (otherCount === 1 ? 'file is' : 'files are') + ' outside the walkthrough and listed tests.'
      : 'All ' + allFiles.length + ' changed files appear in a walkthrough or the test list.') + '</p>';
}

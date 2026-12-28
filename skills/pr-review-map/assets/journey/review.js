function issue(f) {
  const peerReview = Boolean(peer);
  const file = fileMap.get(f.file);
  const prId = (f.file || "").split(":")[0];
  const storyLinks = (f.stories || []).map((index) => {
    const story = stories[index];
    return story ? '<a class="pill purple" href="#story/' + index + '">' + e(story.short || story.title) + '</a>' : "";
  }).join("");
  const severity = String(f.level || "Review").toLowerCase();
  const decision = peerReview ? "" : state.decisions[f.id] || "";
  const comment = state.edits[f.id] !== undefined ? state.edits[f.id] : (f.comment || "");
  const included = state.included[f.id] !== undefined ? state.included[f.id] : false;
  const decisionNote = state.notes[f.id] || "";
  const actions = [
    ...(f.recommendation ? [["accept", "Accept recommendation"]] : []),
    ...(f.alternatives?.length ? [["alternative", "Use alternative"]] : []),
    ["defer", "Defer"], ["dismiss", "Dismiss"],
    ...(f.kind === "Risk" ? [["risk", "Accept risk"]] : []),
    ["question", "Ask a question"]
  ];
  const decisionButtons = peerReview ? "" : '<div class="flex decision-set" role="group" aria-label="Review decision">' +
    actions.map(([value, label]) => '<button class="btn ' + (decision === value ? 'on' : '') +
      '" aria-pressed="' + (decision === value) + '" data-decision="' + value + '" data-id="' + e(f.id) + '">' +
      (value === "accept" ? icon("check") + ' ' : '') + label + '</button>').join("") + '</div>';
  const peerComment = peerReview ? [
    '<div class="peer-comment">',
      '<div class="between"><strong>Suggested GitHub comment</strong><label class="include-toggle"><input type="checkbox" data-include="' + e(f.id) + '"' + (included ? " checked" : "") + '> Include in draft</label></div>',
      '<textarea data-edit="' + e(f.id) + '" aria-label="Edit suggested GitHub comment" placeholder="Write an inline review comment…">' + e(comment) + '</textarea>',
      '<div class="flex"><button class="btn square" data-dismiss="' + e(f.id) + '">' + icon("x") + ' Dismiss comment</button></div>',
    '</div>'
  ].join("") : [
    '<label class="note-label" for="decision-' + e(f.id) + '">Decision note</label>',
    '<textarea class="note" id="decision-' + e(f.id) + '" data-note="' + e(f.id) + '" placeholder="Why did you choose this decision?">' + e(decisionNote) + '</textarea>'
  ].join("");

  return [
    '<section class="issue review-issue" id="issue-' + e(f.id) + '" data-issue="' + e(f.id) + '">',
      '<div class="between issue-top">',
        '<div class="flex issue-meta">',
          '<span class="pill ' + (severity.includes("high") || severity.includes("blocking") ? "red" : severity.includes("medium") || severity.includes("moderate") ? "amber" : "purple") + '">' + e(f.kind || "Finding") + '</span>',
          '<span class="dim">' + e(f.level || f.when || "") + '</span>',
          prId ? tag(prId) : "",
          data.v2?.assessment?.independent.findingIds.includes(f.id)
            ? '<span class="pill purple">Independent review' + (data.outdated.length ? ' · outdated' : '') + '</span>' : "",
          decision ? '<span class="pill green">' + e(decision.replace("-", " ")) + '</span>' : "",
        '</div>',
        file ? ref(f) : "",
      '</div>',
      '<h3>' + rich(f.title || "Review finding") + '</h3>',
      '<p>' + rich(f.body || "") + '</p>',
      storyLinks ? '<div class="flex story-links">' + storyLinks + '</div>' : "",
      exampleSet('finding', f.examples, f.kind),
      data.v2 ? v2View.findingEvidence(f) : '',
      f.recommendation ? '<div class="advice"><strong>Recommendation</strong><p>' + rich(f.recommendation) + '</p>' + (f.why ? '<p>' + rich(f.why) + '</p>' : "") + '</div>' :
        '<div class="advice"><strong>Insufficient evidence</strong><p>' + rich(f.why) + '</p></div>',
      '<p class="dim">' + [f.type, f.when, f.effort, f.codeChange].filter(Boolean).map(rich).join(" · ") + '</p>',
      f.alternatives && f.alternatives.length ? '<details class="info"><summary>Other options and tradeoffs</summary><ul>' + f.alternatives.map((a) => '<li>' + rich(a.action) + (a.tradeoff ? ' <span class="dim">— ' + rich(a.tradeoff) + '</span>' : "") + '</li>').join("") + '</ul></details>' : "",
      f.verify ? '<details class="info"><summary>How to verify</summary><p>' + rich(f.verify) + '</p></details>' : "",
      decisionButtons,
      decision==="alternative" && f.alternatives?.length ? '<label class="own-verdict">Chosen alternative<select style="max-width:100%" data-alt="'+e(f.id)+'">'+f.alternatives.map((a,i)=>'<option value="'+i+'" '+(i===(state.alt?.[f.id]||0)?'selected':'')+'>'+e(a.action)+'</option>').join('')+'</select></label>' : '',
      peerComment,
    '</section>'
  ].join("");
}

function findingsPage() {
  const title = peer && prs.length === 1 ? "Review this pull request" : "Review findings";
  const description = peer
    ? "Assess the change, edit the suggested inline comments, and assemble a local review draft."
    : "Work through each finding, record your decision, and add line notes for the final review.";
  const metadata = peer && prs.length === 1
    ? '<span>' + icon("code") + e(peer.repo || "") + '</span><span>' + icon("branch") + 'PR ' + e(prs[0]?.name || prs[0]?.id) + ' · ' + e(peer.status || "Status unknown") + '</span><span>By ' + e(peer.author || "Unknown author") + '</span>'
    : '<span>' + icon("chat") + findings.length + ' findings</span><span>' + icon("file") + files.length + ' changed files</span>';
  const introHtml = intro(title, description, metadata, '<button class="btn primary" id="preview">' + icon("file") + ' Review draft</button>');
  const ownVerdict = state.verdict || "Comment";
  const verdictControl = '<label class="own-verdict"><span>Your review verdict</span><select data-verdict aria-label="Your review verdict">' + ["Approve", "Comment", "Request changes"].map((item) => '<option' + (item === ownVerdict ? " selected" : "") + '>' + item + '</option>').join("") + '</select></label>';
  const verdict = peer ? [
    '<section class="peer-verdict panel">',
      '<div class="between"><div><span class="eyebrow">' + icon("check") + ' Suggested verdict</span><h2>' + e(peer.recommendation || "No suggestion") + '</h2></div>',
      external(peer.url, "Open pull request"),
      '</div>',
      '<p>' + rich(peer.reason || peer.description || "") + '</p>',
      verdictControl,
    '</section>'
  ].join("") : "";
  const groups = [];
  const seen = new Set();
  findings.forEach((f) => {
    const key = f.stories && f.stories.length ? String(f.stories[0]) : "other";
    if (!seen.has(key)) {
      seen.add(key);
      groups.push({ key, story: key === "other" ? null : stories[Number(key)], items: [] });
    }
    groups.find((group) => group.key === key).items.push(f);
  });
  const body = groups.map((group) => {
    const heading = group.story ? group.story.title : "Review notes";
    return '<section class="finding-group"><div class="sectionhead between"><h2>' + rich(heading) + '</h2><span class="pill">' + group.items.length + (group.items.length === 1 ? ' finding' : ' findings') + '</span></div>' + group.items.map(issue).join("") + '</section>';
  }).join("");
  const empty = findings.length ? "" : '<div class="panel"><h3>No findings recorded</h3><p>This pull request has no saved findings yet.</p></div>';
  return introHtml + verdict + '<div class="finding-list">' + body + empty + '</div><div class="actions">' + go('summary', peer ? 'Prepare your review' : 'Decision report') + '</div>';
}

function outdatedNotes() {
  const items = state.staleNotes.filter(item => item.text || item.edit || item.note || item.decision || item.included);
  if (!items.length) return "";
  const entries = items.map(item => {
    const label = item.kind === "line" ? item.key.slice(5) : item.title || item.findingId;
    const content = [item.decision, item.text, item.note, item.edit].filter(Boolean);
    return '<div class="issue"><strong>' + e(label) + '</strong> · ' + e(item.reason) +
      content.map(text => '<p>' + e(text) + '</p>').join("") + '</div>';
  });
  return '<details class="fold"><summary>Notes from earlier revisions (' + items.length + ')</summary>' +
    '<p>The file or finding changed. These notes stay here for reference and are excluded from exports.</p>' +
    entries.join("") + '</details>';
}

function summaryPage() {
  const title=peer?'Your review':'Review summary'
  const included=findings.filter(f=>state.included[f.id] && (state.edits[f.id]??f.comment??'').trim())
  const choices=findings.filter(f=>state.decisions[f.id]||state.notes[f.id]?.trim())
  const notes=Object.entries(state.manual).filter(([,text])=>text.trim())
  const desc=peer?'Only selected comments and your line notes go into the draft. Nothing is posted to GitHub.':'Your decisions and line notes across the pull requests. All changes stay in this browser.'
  const selected=peer?included:choices
  const head=intro(title,desc,meta('chat',num(selected.length,peer?'comment':'decision'))+meta('code',num(notes.length,'line note')),'<button class="btn primary" id="preview">'+icon('file')+' Preview &amp; export</button>')
  const verdict=peer?'<div class="panel between"><label class="own-verdict">Your verdict<select data-verdict>'+['Comment','Approve','Request changes'].map(v=>'<option '+((state.verdict||'Comment')===v?'selected':'')+'>'+v+'</option>').join('')+'</select></label><span>Suggested verdict '+badge(peer.recommendation || 'No suggestion','purple')+'</span></div>':''
  const picked=section(peer?'Included comments':'Recorded decisions',link('findings',peer?'Choose comments':'Review findings'))+(selected.length?'<div class="box">'+selected.map(f=>link('findings/'+findings.indexOf(f),badge(byPR.get(prOf(f))?.name || prOf(f))+'<span class="stretch"><b>'+e(f.title)+'</b><small>'+e(peer?state.edits[f.id]??f.comment:state.decisions[f.id]||'Note')+'</small></span>Edit '+icon('right'),'line')).join('')+'</div>':'<p class="dim">No items selected yet.</p>')
  const manual=notes.length?section('Line notes')+'<div class="box">'+notes.map(([key,text])=>{
    const [fileId,side,line]=splitNote(key)
    return fileButton(fileId,'<div class="stretch"><b>'+e(fileId)+':'+e(line)+'</b><small>'+e(text)+'</small></div>'+icon('right'),line,side,'line')
  }).join('')+'</div>':''
  const instructions = !peer && findings.some(chosenAction) ? '<button class="btn" data-agent-preview>Copy agent instructions</button>' : ''
  return head+journeySummary()+verdict+picked+manual+outdatedNotes()+section('Markdown',instructions)+'<div class="box"><pre class="draft-rendered">'+e(buildDraftMarkdown())+'</pre></div>'
}
function splitNote(key){const parts=key.split('@'),line=parts.pop(),side=parts.pop();return [parts.join('@'),side,line]}

function chosenAction(f) {
  const value = state.decisions[f.id];
  if (value === "accept" && f.recommendation) return {action:f.recommendation, verify:f.verify};
  if (value === "alternative") return f.alternatives?.[state.alt?.[f.id] || 0];
}

function agentInstructions() {
  if (peer) return "";
  const tasks = [];
  for (const f of findings) {
    const chosen = chosenAction(f);
    if (!chosen) continue;
    tasks.push("## " + f.title, "", f.file + ":" + f.line + " (" + (f.side || "new") + ")",
      chosen.action, "Verify: " + (chosen.verify || f.verify), "");
  }
  return tasks.length ? ["# Selected review tasks", "",
    "Only work on the selected actions. Prepare external changes for review. Do not deploy or change production settings.", "", ...tasks].join("\n") : "";
}

function openPreview(agent = false) {
  const text = agent ? agentInstructions() : buildDraftMarkdown();
  if (!text) return;
  const html = [
    '<div class="dialogBody">',
      '<p class="dim">Edits in this preview apply to this export only. Copy or download before closing.</p>',
      '<textarea id="draft" data-kind="' + (agent ? 'agent' : 'review') + '" aria-label="Review draft">' + e(text) + '</textarea>',
      '<div class="actions">',
        '<button class="btn primary" data-copy-draft>' + icon("file") + (agent ? ' Copy agent instructions' : ' Copy draft') + '</button>',
        '<button class="btn" data-download-draft>' + icon("arrow") + ' Download Markdown</button>',
      '</div>',
    '</div>'
  ].join("");
  show(agent ? "Agent instructions" : "Review draft", html, true);
}

function buildDraftMarkdown() {
  const lines = [peer ? "# Pull request review" : "# "+data.title+" — decisions"];
  const pr = prs[0] || {};
  const tick = String.fromCharCode(96);
  const verdict = state.verdict || "Comment";
  if(peer) lines.push("", "**Verdict: " + verdict + "**");
  if (peer && prs.length > 1) lines.push("", data.title, "", ...prs.map(p => "- " + prLabel(p) + " · " + p.title));
  else if (peer) lines.push("", (peer.repo || "") + " " + (pr.name || pr.id || "") + (peer.url ? " — " + peer.url : ""));

  const comments = !peer ? [] : findings.filter((f) => {
    const included = state.included[f.id] !== undefined ? state.included[f.id] : false;
    const text = state.edits[f.id] !== undefined ? state.edits[f.id] : (f.comment || "");
    return included && text.trim();
  });
  if (comments.length) {
    lines.push("", "## Inline comments");
    comments.forEach((f) => {
      const path = prs.length > 1 ? f.file : fileMap.get(f.file)?.path || f.file;
      const text = state.edits[f.id] !== undefined ? state.edits[f.id].trim() : f.comment.trim();
      lines.push("", "### " + (f.title || "Review comment"), "", tick + path + ":" + f.line + tick + " (" + (f.side || "new") + ")", "", text);
    });
  }
  const decisions = peer ? [] : findings;
  if (decisions.length) {
    const labels = {accept:"Accept recommendation", alternative:"Use alternative", risk:"Accept risk",
      defer:"Defer", dismiss:"Dismiss", question:"Ask a question"};
    lines.push("", "## Finding decisions");
    for (const f of decisions) {
      const chosen = chosenAction(f);
      const note = state.notes[f.id]?.trim();
      lines.push("", "### " + f.title, "", tick + f.file + ":" + f.line + tick + " (" + (f.side || "new") + ")",
        "**Decision: " + (labels[state.decisions[f.id]] || "Pending") + "**",
        [f.kind, f.level, f.type, f.when].filter(Boolean).join(" · "), "", f.body);
      if (f.recommendation) lines.push("Recommendation: " + f.recommendation);
      if (f.why) lines.push("Rationale: " + f.why);
      for (const option of f.alternatives || []) {
        lines.push("- Alternative: " + option.action + " — " + option.tradeoff + " Verify: " + option.verify);
      }
      if (chosen) lines.push("Selected action: " + chosen.action);
      lines.push("Verify: " + (chosen?.verify || f.verify));
      if (note) lines.push("Reviewer note: " + note);
    }
  }
  if(data.v2 && !peer) lines.push(...v2View.exportLines());
  const manualNotes = Object.entries(state.manual || {}).filter(([, value]) => String(value || "").trim());
  if (manualNotes.length) {
    lines.push("", "## Line notes");
    manualNotes.forEach(([key, value]) => {
      const [fileId, side, line] = splitNote(key);
      const path = (fileMap.get(fileId) || {}).path || (fileId || "").split(":").slice(1).join(":");
      lines.push("", "- " + tick + (peer && prs.length === 1 ? path : fileId) + ":" + line + tick + " (" + side + "): " + String(value).trim().replace(/\n/g, "\n  "));
    });
  }
  if (!comments.length && !decisions.length && !manualNotes.length) lines.push("", "_No comments or decisions have been added yet._");
  return lines.join("\n");
}

document.addEventListener("click", (event) => {
  const target = event.target.closest("button, a");
  if (!target) return;
  if (target.hasAttribute("data-agent-preview")) {
    openPreview(true);
    return;
  }
  if (target.id === "preview" || target.hasAttribute("data-open-preview")) {
    event.preventDefault();
    openPreview();
    return;
  }
  if (target.dataset.decision) {
    const id = target.dataset.id;
    state.decisions[id] = state.decisions[id] === target.dataset.decision ? "" : target.dataset.decision;
    save();
    render(true);
    return;
  }
  if (target.dataset.dismiss) {
    state.included[target.dataset.dismiss] = false;
    save();
    render(true);
    return;
  }
  if (target.hasAttribute("data-copy-draft")) {
    const draft = document.querySelector("#draft");
    if (!draft) return;
    Promise.resolve().then(()=>navigator.clipboard.writeText(draft.value)).then(() => toast(draft.dataset.kind === "agent" ? "Agent instructions copied" : "Review draft copied")).catch(() => {
      draft.focus();
      draft.select();
      toast("Select and copy the draft");
    });
    return;
  }
  if (target.hasAttribute("data-download-draft")) {
    const draft = document.querySelector("#draft");
    if (!draft) return;
    const blob = new Blob([draft.value], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = draft.dataset.kind === "agent" ? "agent-instructions.md" : peer ? "pull-request-review.md" : "decision-report.md";
    link.click();
    URL.revokeObjectURL(url);
    toast("Markdown downloaded");
  }
});

document.addEventListener("change", (event) => {
  const target = event.target;
  if(target.matches("[data-alt]")){state.alt??={};state.alt[target.dataset.alt]=Number(target.value);save();return}
  if (target.matches("[data-verdict]")) {
    state.verdict = target.value;
    save();
    render(true);
    return;
  }
  if (target.matches("[data-include]")) {
    state.included[target.dataset.include] = target.checked;
    save();
    render(true);
  }
});

document.addEventListener("input", (event) => {
  const target = event.target;
  if (target.matches("[data-edit]")) {
    state.edits[target.dataset.edit] = target.value;
    save();
  } else if (target.matches("[data-manual]")) {
    state.manual[target.dataset.manual] = target.value;
    save();
  } else if (target.matches("[data-note]")) {
    state.notes[target.dataset.note] = target.value;
    save();
  }
});

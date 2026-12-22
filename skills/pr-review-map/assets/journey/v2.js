/* Data-only walkthroughs. The classic viewer remains the source of diffs. */
const v2View = (() => {
  const {checks, cases, release} = data.v2
  const stale = data.outdated.length > 0
  const routes = ['glance', 'understand', 'review', 'release']
  const title = route => route[0].toUpperCase() + route.slice(1)
  const button = (action, text, cls = 'btn', pressed) =>
    `<button type="button" class="${cls}" data-v2="${e(action)}"${pressed === undefined ? '' : ' aria-pressed="' + pressed + '"'}>${text}</button>`
  const choose = (action, label, active) => button(action, e(label), 'btn' + (active ? ' on' : ''), active)
  const options = (action, label, list, selected) =>
    `<label class="v2-select">${e(label)} <select data-v2-select="${action}">${list.map((v,i) =>
      `<option value="${i}"${i === selected ? ' selected' : ''}>${e(v)}</option>`).join('')}</select></label>`
  const prName = id => prLabel(byPR.get(id))
  const tabs = route => `<nav class="v2-tabs" aria-label="Review map">
    ${routes.map((r,i) => link(r, icon(['layers','book','code','flag'][i]) + title(r), r === route ? 'selected' : 'v2-tab')).join('')}
    ${link('summary',icon('note')+'Export','link')}</nav>` +
    (stale ? `<p class="v2-alert">Revisions changed for ${data.outdated.map(id=>e(prName(id))).join(', ')}.
    Recheck the scenarios, evidence and release assumptions before relying on them.</p>` : '')

  // Each hunk has one identity, even when two stories land on different lines in it.
  const chunks = [], byLine = new Map(), byFile = new Map(), byKey = new Map()
  const lookup = step => byLine.get(lineNoteKey(step.file, step.side, step.line))
  const fileRisk = new Map(files.map(f => [f.id, f.critical ? 0 : 2]))
  for (const f of findings) {
    if (f.kind === 'Risk') fileRisk.set(f.file, Math.min(fileRisk.get(f.file), f.level === 'High' ? 0 : 1))
  }
  for (const file of files) {
    const list = []
    byFile.set(file.id, list)
    let part
    for (const row of parseInlineDiff(file.diff)) {
      if (row.kind === 'hunk') {
        if (row.raw.startsWith('@@ ')) part = null
        continue
      }
      if (!['add','del'].includes(row.kind)) continue
      const side = row.kind === 'add' ? 'new' : 'old'
      const line = row[side+'No']
      const anchor = lineNoteKey(file.id, side, line)
      if (!part) {
        part = {file:file.id, side, line, index:chunks.length, key:anchor, risk:fileRisk.get(file.id)}
        list.push(part)
        chunks.push(part)
        byKey.set(anchor, part)
      }
      byLine.set(anchor, part)
    }
  }
  for (const key of Object.keys(state.fragments)) {
    const part = byKey.get(key)
    if (!part || state.fragments[key] !== currentFiles[part.file]) delete state.fragments[key]
  }
  const read = part => !!state.read[part.file] || state.fragments[part.key] === currentFiles[part.file]
  const progress = list => list.filter(read).length + ' / ' + list.length
  function markFile(id) {
    for (const part of byFile.get(id) || []) delete state.fragments[part.key]
  }
  function toggle(part) {
    const wasRead = read(part)
    if (state.read[part.file]) {
      for (const other of byFile.get(part.file)) state.fragments[other.key] = currentFiles[part.file]
      delete state.read[part.file]
    }
    if (wasRead) delete state.fragments[part.key]
    else state.fragments[part.key] = currentFiles[part.file]
    save()
  }
  const riskLabel = ['High risk','Review risk','Standard']
  const riskBadge = n => badge(riskLabel[n], ['red','amber',''][n])
  let selectedPR = 0, story = 0, variant = -1, stepIndex = 0, mode = 1, selected = -1
  const focused = new Map()
  const examples = () => cases.filter(x => x.story === story)
  const sequence = () => examples()[variant]?.steps.map(i => stories[story].steps[i]) || stories[story].steps
  const groups = prs.map(p => chunks.filter(c => prOf(c) === p.id))
  const level = i => groups[i].reduce((r,c) => Math.min(r,c.risk), 2)
  const beforeAfter = (a,b) => `<div class="v2-pair"><div><small>Before</small>${rich(a)}</div>
    <div><small>After</small>${rich(b)}</div></div>`
  const evidence = row => stories[row.story].steps[row.step]
  function checkRows(list) {
    return list.map(row => {
      const status = stale ? 'outdated' : row.status
      const observed = row.status !== 'unverified'
      return `<details class="v2-check"><summary>${badge(status, status === 'passed' ? 'green' : status === 'failed' ? 'red' : 'amber')}
        ${e(row.rule)}</summary><p>${rich(row.evidence)}</p>
        ${observed ? '<pre>'+e(row.command)+'</pre>'+beforeAfter(row.before,row.after) : ''}
        <div class="flex">${ref(evidence(row))}${button('trace:'+row.story+':'+row.step,'Trace evidence '+icon('arrow'),'link')}</div>
        </details>`
    }).join('')
  }

  // Topological columns depend on graph edges, never on the narrative order.
  function layers() {
    const pending = new Set(prs.map(p => p.id)), result = []
    while (pending.size) {
      const next = prs.filter(p => pending.has(p.id) && p.depends.every(id => !pending.has(id)))
      if (!next.length) return null
      result.push(next)
      next.forEach(p => pending.delete(p.id))
    }
    return result
  }
  function graph() {
    const columns = layers()
    if (!columns) return '<p class="v2-alert">Cyclic dependencies. Inspect the graph before ordering these changes.</p>'+link('architecture','Show dependencies')
    return `<div class="v2-scroll"><div class="v2-graph"><svg aria-hidden="true"></svg>${columns.map(col =>
      '<div>'+col.map(p => {
        const i = prs.indexOf(p)
        return button('node:'+i, `<span class="between"><b>${e(prLabel(p))}</b><small>${progress(groups[i])}</small></span>
          <strong>${e(p.short)}</strong>${riskBadge(level(i))}`, 'v2-node', i===selectedPR)
      }).join('')+'</div>').join('')}</div></div>`
  }
  function draw() {
    const board = $('.v2-graph')
    if (!board) return
    const svg = board.querySelector('svg')
    const bounds = board.getBoundingClientRect()
    const boxes = new Map(prs.map((p,i) => [p.id, board.querySelector('[data-v2="node:'+i+'"]').getBoundingClientRect()]))
    const paths = []
    for (const p of prs) for (const dep of p.depends) {
      const a = boxes.get(dep), b = boxes.get(p.id)
      const x = a.right-bounds.left, y = a.top-bounds.top+a.height/2
      const u = b.left-bounds.left, v = b.top-bounds.top+b.height/2
      const hot = [p.id,dep].includes(prs[selectedPR].id)
      paths.push(`<path class="${hot?'hot':''}" d="M${x} ${y} C${x+22} ${y} ${u-22} ${v} ${u} ${v} m-6 -4 6 4 -6 4"/>`)
    }
    svg.innerHTML = paths.join('')
  }
  const observer = typeof ResizeObserver === 'function' && new ResizeObserver(draw)
  function mounted() {
    if (observer) observer.disconnect()
    const board = $('.v2-graph')
    if (board) {
      if (observer) observer.observe(board)
      draw()
      const current = board.querySelector('[aria-pressed=true]')
      const scroller = board.parentElement
      scroller.scrollLeft = current.offsetLeft - (scroller.clientWidth-current.offsetWidth)/2
    }
    const diff = $('.v2-detail .diff')
    const target = diff?.querySelector('[data-focus-line]')
    if (target) diff.scrollTop = target.getBoundingClientRect().top - diff.getBoundingClientRect().top - diff.clientHeight/2
    const queue = $('.v2-queue'), item = queue?.querySelector('[aria-pressed=true]')
    if (item) queue.scrollTop = item.offsetTop - queue.clientHeight/2
  }
  function glance() {
    const p = prs[selectedPR], d = p.intent
    const sample = stories[0].rows[0]
    return intro(data.title,data.overview,meta('branch',num(prs.length,'PR'))+meta('file',num(files.length,'file'))+meta('check',progress(chunks)+' hunks reviewed')) +
      beforeAfter(sample[1],sample[2]) +
      (prs.length>1 ? section('Dependencies',link('architecture','All connections'))+graph() : '') +
      `<section class="panel"><div class="between"><h3>${tag(p.id)} ${e(p.short)}</h3>${riskBadge(level(selectedPR))}</div>
        <p>${rich(d.goal)}</p><p>${rich(prs.length>1 ? d.fit : d.evidence)}</p>
        ${p.depends.length?'<div class="flex">Uses '+p.depends.map(tag).join('')+'</div>':''}
        <div class="actions">${button('review-pr:'+selectedPR,'Review '+e(prLabel(p))+icon('arrow'),'btn primary')}
        ${link(singlePeer?'overview':'pr/'+p.id,'Intent & examples')}${link('files/'+p.id,'All files')}</div></section>`+
      `<div class="v2-columns"><section>${section('Scenarios')}
        <div class="box">${stories.map((s,i)=>button('scenario:'+i,'<span class="stretch">'+e(s.short)+'</span>'+icon('right'),'line')).join('')}</div></section>
        <section>${section('What needs attention',link('findings',num(findings.length,'finding')))}
        ${findings.slice().sort((a,b)=>fileRisk.get(a.file)-fileRisk.get(b.file)).slice(0,3).map(f=>
          link('findings/'+findings.indexOf(f),badge(f.level||f.kind)+' '+e(f.title),'line')).join('')}
        ${checkRows(checks.filter(c=>stale||c.status!=='passed').slice(0,3))}
        ${link('understand','All '+checks.length+' checks '+icon('arrow'))}</section></div>`
  }


  function detail(anchor) {
    const part = lookup(anchor)
    if (!part) return '<p>Anchor unavailable. Rebuild the map.</p>'
    const file = fileMap.get(part.file), rows = parseInlineDiff(file.diff)
    const target = diffTarget(rows,anchor.line,anchor.side)
    let start=target, end=target+1
    while(start>0 && !rows[start-1].raw.startsWith('@@ ')) start--
    while(end<rows.length && !rows[end].raw.startsWith('@@ ')) end++
    const body = renderDiffRows(file.id,rows.slice(start,end),{
      targetIndex:target-start, targetLine:anchor.line, side:anchor.side,
      inline:true, offset:start, highlights:highlightedDiffRows(file,rows)
    })
    const note = lineNoteKey(file.id,anchor.side,anchor.line)
    const related = findings.filter(f=>lookup(f)===part)
    return `<section class="v2-detail" id="v2-detail">
      <div class="between"><div class="flex">${tag(file.pr)}${riskBadge(part.risk)}</div>
      ${fileButton(part.file,'Full diff',anchor.line,anchor.side)}</div>
      <h3>${rich(anchor.title||file.role)}</h3>${anchor.body?'<p>'+rich(anchor.body)+'</p>':''}
      <div class="box snip"><div class="bar"><span class="mono">${e(file.path)} · ${e(anchor.side)} ${anchor.line}</span></div>
      <div class="diff"><pre>${body}</pre></div></div>
      <div class="actions">${button('mark:'+part.index,icon(read(part)?'check':'empty')+(read(part)?'Hunk reviewed':'Mark hunk reviewed'),'btn',read(part))}
      ${place()[0]==='understand'?button('open:'+part.index,'Review in context '+icon('arrow'),'link'):button('next','Next unread '+icon('arrow'),'link')}</div>
      <label class="v2-note">Line note · ${anchor.line}<textarea data-manual="${e(note)}" rows="2">${e(state.manual[note]||'')}</textarea></label>
      ${related.map(f=>link('findings/'+findings.indexOf(f),icon('flag')+e(f.title),'line')).join('')}</section>`
  }
  function understand() {
    const s = stories[story], steps = sequence(), sample = examples()[variant]
    const row = s.rows[0]
    const controls = options('story','Scenario',stories.map(s=>s.short),story) +
      (examples().length ? options('case','Input',['Default',...examples().map(c=>c.input)],variant+1):'')
    return `<div class="flex">${controls}${link('story/'+story,'Detailed walkthrough')}</div>`+
      section(s.title)+`<p>${rich(s.summary)}</p>${badge('Illustrative path · no project code runs')}
      ${beforeAfter(sample?.before||row[1],sample?.after||row[2])}
      <div class="v2-layout"><div class="box v2-queue">${steps.map((step,i)=>{
        const id=prOf(step), previous=i?prOf(steps[i-1]):null
        const lane=previous&&previous!==id?e(prName(previous))+' → ':''
        return button('step:'+i,`${icon(read(lookup(step))?'check':'right')}<span class="stretch"><small>${i+1} · ${lane}${e(prName(id))}</small>${e(step.label)}</span>`,'line',i===stepIndex)
      }).join('')}</div>${detail(steps[stepIndex])}</div>
      ${section('Invariants & evidence',link('checks','Verification by PR'))}
      ${checkRows(checks)}`
  }

  const queues = () => {
    if(mode===0) return [...new Set(sequence().map(lookup))]
    if(mode===1) return chunks.slice().sort((a,b)=>a.risk-b.risk)
    return groups.flat()
  }
  function review() {
    const list = queues()
    if (!list.includes(chunks[selected])) selected = list[0].index
    const here = chunks[selected]
    const label = c => mode===0 ? stories[story].short : mode===1 ? riskLabel[c.risk] : prName(prOf(c))
    return intro('Review changes','Mark complete hunks across all views. File review is separate. Files without textual changes remain in Changed files.')+
      `<div class="flex v2-modes">${['By behavior','By risk','By PR'].map((m,i)=>choose('mode:'+i,m,mode===i)).join('')}
      ${mode===0?options('story','Scenario',stories.map(x=>x.short),story):''}
      ${badge(progress(list)+' hunks')}${link('files','All files')}${link('findings','Findings')}</div>
      <div class="v2-layout"><div class="box v2-queue">${list.map((c,i)=>{
        const file=fileMap.get(c.file)
        const head = !i||label(c)!==label(list[i-1])?'<b class="v2-heading">'+e(label(c))+'</b>':''
        return head+button('pick:'+c.index,icon(read(c)?'check':'empty')+
          `<span class="stretch">${e(file.path.split('/').pop())}<small>${e(prName(file.pr))} · ${c.side} ${c.line}</small></span>`,'line',c===here)
      }).join('')}</div>${detail(mode===0?sequence().find(step=>lookup(step)===here):(focused.get(selected)||here))}</div>`
  }

  // This is a local what-if selection. An import alone never establishes a deployment constraint.
  let deployed = new Set(prs.map(p=>p.id)), enabled=false
  const applies = rule => rule.present.every(k=>deployed.has(k)) &&
    rule.absent.every(k=>!deployed.has(k)) && (rule.enabled===undefined||rule.enabled===enabled)
  function rollout() {
    const affected = prs.filter(p=>deployed.has(p.id)).flatMap(p=>p.depends.filter(dep=>!deployed.has(dep)).map(dep=>[p,dep]))
    const matches = stale?[]:(release?.rules||[]).filter(applies)
    const blockers = matches.filter(r=>r.level==='block')
    const status = stale?'Outdated model':!release?'Compatibility unknown':blockers.length?'Blocked by model':
      matches.length||affected.length?'Check compatibility':'No matching blocker'
    const flag = release?.flag
    return intro('Release simulation','Local selection only. Code dependencies prompt a review. Only explicit rules can block a combination. No deployment is performed.'+(data.parts.length?' Parts of a single PR toggle together.':''))+
      `<div class="actions">${button('none','Base only')}${button('all','All changes')}
        ${flag?choose('flag',flag+(enabled?' · ON':' · OFF'),enabled):''}</div>
      <div class="v2-layout"><div class="box">${prs.map((p,i)=>button('deploy:'+i,
        icon(deployed.has(p.id)?'check':'empty')+'<span class="stretch">'+e(prLabel(p))+' · '+e(p.short)+'</span>','line',deployed.has(p.id))).join('')}</div>
        <section class="v2-detail" aria-live="polite"><h3>${status}</h3>
        <p>${deployed.size} of ${prs.length} selected. ${release&&!stale?'Rules triggered: '+matches.length+' of '+release.rules.length+'. Unmodeled cases remain unknown.':'No current release rules. Confirm deployment requirements manually.'}</p>
        ${matches.map(r=>`<div class="v2-rule">${badge(r.level,r.level==='block'?'red':'amber')}
          ${rich(r.reason)}<div class="flex">${ref(evidence(r))}${button('trace:'+r.story+':'+r.step,'Trace scenario','link')}</div></div>`).join('')}
        ${affected.map(([p,id])=>`<p>${tag(p.id)} uses ${tag(id)}. Check the previous contract.</p>`).join('')}
        ${link('checks','Review recorded checks '+icon('arrow'))}</section></div>`+
      (prs.length>1?section('Dependency order')+(layers()?.map(col=>'<div class="flex v2-rule">'+col.map(p=>tag(p.id)).join('')+'</div>').join('')||'Cyclic graph. Inspect manually.'):'')
  }
  function setStory(i) {
    story=i
    variant=-1
    stepIndex=0
  }
  document.addEventListener('change',ev=>{
    const action=ev.target.dataset.v2Select
    if(!action) return
    if(action==='story') setStory(Number(ev.target.value))
    if(action==='case'){variant=Number(ev.target.value)-1;stepIndex=0}
    selected=lookup(sequence()[0]).index
    render(true)
    $('[data-v2-select="'+action+'"]')?.focus({preventScroll:true})
  })
  document.addEventListener('click',ev=>{
    const el=ev.target.closest('[data-v2]')
    if(!el)return
    const [action,value,offset]=el.dataset.v2.split(':')
    const i=Number(value)
    let route=place()[0]
    switch(action){
      case 'node':selectedPR=i;break
      case 'review-pr':
        if(!groups[i].length){location.hash='files/'+prs[i].id;return}
        selected=groups[i][0].index;mode=2;route='review';break
      case 'open':selected=i;focused.set(i,sequence()[stepIndex]);mode=2;route='review';break
      case 'scenario':case 'trace':setStory(i);stepIndex=Number(offset||0);route='understand';break
      case 'step':stepIndex=i;break
      case 'pick':selected=i;break
      case 'mode':mode=i;break
      case 'mark':toggle(chunks[i]);break
      case 'next':{
        const list=queues(), n=list.indexOf(chunks[selected])
        const next=list.slice(n+1).concat(list.slice(0,n+1)).find(c=>!read(c))
        if(!next){toast('No unread hunks in this queue.');return}
        selected=next.index;break
      }
      case 'all':deployed=new Set(prs.map(p=>p.id));break
      case 'none':deployed.clear();enabled=false;break
      case 'flag':enabled=!enabled;break
      case 'deploy':{
        const id=prs[i].id
        const unit = data.parts.find(ids=>ids.includes(id)) || [id]
        const remove = deployed.has(id)
        for(const key of unit) {
          if(remove) deployed.delete(key)
          else deployed.add(key)
        }
        break
      }
      default:return
    }
    if(route!==place()[0]){location.hash=route;return}
    render(true)
    document.querySelector('[data-v2="'+el.dataset.v2+'"]')?.focus({preventScroll:true})
    if(['step','pick','next','trace'].includes(action))$('#v2-detail')?.scrollIntoView({block:'nearest'})
  })
  const views = {glance, understand, review, release:rollout}
  return {routes,title,tabs,mounted,markFile,page:r=>views[r]()}
})()

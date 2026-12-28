/* Data-only walkthroughs. The classic viewer remains the source of diffs. */
const v2View = (() => {
  const {checks, cases, release} = data.v2
  const stale = data.outdated.length > 0
  const routes = ['glance', 'understand', 'review', 'release']
  const title = route => route[0].toUpperCase() + route.slice(1)
  const button = (action, text, cls = 'btn', pressed) =>
    `<button type="button" class="${cls}" data-v2="${e(action)}"${pressed === undefined ? '' : ' aria-pressed="' + pressed + '"'}>${text}</button>`
  const choose = (action, label, active) => button(action, e(label), 'choice' + (active ? ' active' : ''), active)
  const options = (action, label, list, selected) =>
    `<label class="compact">${e(label)} <select data-v2-select="${action}">${list.map((v,i) =>
      `<option value="${i}"${i === selected ? ' selected' : ''}>${e(v)}</option>`).join('')}</select></label>`
  const prName = id => prLabel(byPR.get(id))
  // Each hunk has one identity, even when two stories land on different lines in it.
  const chunks = [], byLine = new Map(), byFile = new Map(), byKey = new Map()
  const lookup = step => byLine.get(lineNoteKey(step.file, step.side, step.line))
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
        part = {file:file.id, side, line, index:chunks.length, key:anchor, risk:3}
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

  // Critical files affect reading priority only. A risk belongs to its anchored hunk.
  const levels = ['High','Medium','Low','Unrated']
  const severity = f => f.kind === 'Risk' && levels.includes(f.level) ? levels.indexOf(f.level) : 3
  for (const f of findings) {
    const part = lookup(f)
    if (part) part.risk = Math.min(part.risk, severity(f))
  }
  const ranked = findings.slice().sort((a,b)=>severity(a)-severity(b))
  const single = prs.length === 1
  const ratings = ['In progress','Approve','Question','Request changes']
  let selectedPR = 0, story = 0, variant = -1, stepIndex = 0, mode = 1, selected = -1
  const focused = new Map()
  const examples = () => cases.filter(x => x.story === story)
  const sequence = () => examples()[variant]?.steps.map(i => stories[story].steps[i]) || stories[story].steps
  const groups = prs.map(p => chunks.filter(c => prOf(c) === p.id))
  const prRisks = prs.map(p => ranked.filter(f=>prOf(f)===p.id).reduce((n,f)=>Math.min(n,severity(f)),3))
  const level = i => prRisks[i]
  const shapes={logo:'M1 8 12 2l11 6-11 6zM5 11l-4 3 11 6 11-6-4-3',branch:'M6 3a2 2 0 1 0 .1 0M6 7v10m0 0a2 2 0 1 0 .1 0M18 3a2 2 0 1 0 .1 0M18 7c0 8-12 1-12 10',copy:'M9 8h11v13H9zM15 5V3H4v13h2',download:'M12 3v12m-5-5 5 5 5-5M4 16v4h16v-4',eye:'M1 12Q12 -3 23 12 12 27 1 12ZM9 12a3 3 0 1 0 6 0 3 3 0 1 0-6 0',book:'M12 6Q7 2 2 5v15q5-3 10 0 5-3 10 0V5q-5-3-10 1v14',code:'M7 6l-6 6 6 6m10-12 6 6-6 6M14 3l-4 18',info:'M12 2a10 10 0 1 0 .01 0M12 11v5m0-9v.4',arrow:'M3 12h17m-6-6 6 6-6 6',next:'M8 5l7 7-7 7',wave:'M1 17C5 4 8 4 12 12s7 8 11-5',star:'M12 1Q14 10 23 12 14 14 12 23 10 14 1 12 10 10 12 1Z',user:'M8 7a4 4 0 1 0 8 0 4 4 0 1 0-8 0M3 21v-2q0-5 9-5t9 5v2',alert:'M10 4Q12 1 14 4l9 15q1 2-2 2H3q-3 0-2-2ZM12 9v5m0 3v.2',check:'M4 12l5 5L20 6',file:'M5 2h9l5 5v15H5zM14 2v6h5M9 12h6m-6 4h6',json:'M9 3Q6 3 6 6v3q0 3-3 3 3 0 3 3v3q0 3 3 3M15 3q3 0 3 3v3q0 3 3 3-3 0-3 3v3q0 3-3 3',test:'M8 2h8m-6 0v7L3 20q0 2 2 2h14q2 0 2-2L14 9V2M7 15h10',x:'M5 5l14 14M5 19 19 5',clock:'M12 2a10 10 0 1 0 .01 0M12 6v6l4 2'}
const ic=(k,c='')=>'<svg class="'+c+'" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round"><path d="'+shapes[k]+'"/></svg>'
shapes.launch='M14 4q3-2 7-1 1 4-1 7l-7 7-6-6zM9 9l-5 1-2 4 5-1m8 2-1 5-4 2 1-5M6 17l-3 4 4-2M16 7a1 1 0 1 0 .1 0'
shapes.map='M3 4h6v5H3zM15 4h6v5h-6zM9 16h6v5H9zM6 9v3h12V9M12 12v4'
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

  const arrow=ic('arrow'), check=ic('check','green')
  const dot=n=>`<i class="dot tone${n}" aria-hidden="true"></i>`
  const heading=(name,summary)=>`<div class="intro"><h1>${e(name)}</h1><p>${rich(summary)}</p></div>`
  const go=(route,label,cls='link')=>button('go:'+route,label,cls)
  const riskName=n=>n===3?'Unrated':levels[n]+' risk'
  const shortName=p=>e(prLabel(p))
  const idLabel=id=>shortName(byPR.get(id))
  const statusOf=row=>stale?'outdated':row.status
  const badgeFor=s=>`<span class="badge ${s==='passed'?'':s==='failed'?'bad':'warn'}">${s==='passed'?check:ic('alert')}${e(s)}</span>`
  const evidence=row=>stories[row.story].steps[row.step]
  let after=true
  const sample=()=>examples()[variant]||{before:stories[story].rows[0][1],after:stories[story].rows[0][2]}
  const inputControl=()=>examples().length?options('case','Input',['Default',...examples().map(c=>c.input)],variant+1):''
  const storyControl=()=>options('story','Scenario',stories.map(s=>s.short),story)
  const tabNames=single?routes.slice(0,3):routes
  const rating=p=>state.ratings[p.id]?.revision===p.head ? state.ratings[p.id].value : 0
  const reviewControl=p=>peer?`<label class="compact">Verdict<select data-verdict>${['Comment','Approve','Request changes'].map(v=>`<option ${state.verdict===v?'selected':''}>${v}</option>`).join('')}</select></label>`:options('rating','Rating '+prLabel(p),ratings,rating(p))
  function exportLines(){
    return ['','## Review Map',progress(chunks)+' hunks reviewed',
      ...prs.map((p,i)=>`- ${prLabel(p)} · ${p.short} · ${ratings[rating(p)]} · ${progress(groups[i])}`),
      ...chunks.filter(read).map(c=>`- [x] ${c.file} · ${c.side} ${c.line}`),
      '', '## Scenario',stories[story].title,examples()[variant]?.input||'Default','**Before** · '+sample().before,'','**After** · '+sample().after,
      ...checks.map(c=>`- ${statusOf(c)} · ${c.rule}`),
      ...(audit&&!peer&&!stale?['','## Engineering review',audit.scope,
        ...audit.complexity.map(x=>`- ${x.action} · ${x.title} · ${x.ref}:${x.line} · ${x.alternative} (${x.tradeoff})`),
        'Independent review · '+audit.independent.status+' · '+audit.independent.coverage,
        ...findings.filter(independent).map(f=>'- '+f.title)]:[]),
      '', '## Local release selection', [...deployed].map(prName).join(', ')||'Base only',
      ...(release?.flag?[release.flag+(enabled?' ON':' OFF')]:[]),
      ...(stale?['Outdated model']:(release?.rules||[]).filter(applies).map(r=>r.level+' · '+r.reason))]
  }
  function frame(route,body){
    const sha=data.v2.revisions[prs[0].id].split('..')
    const brand=peer?.repo||data.repository||data.title.split(' · ')[0]
    const meta=single?button('copy',ic('branch')+`<code>${e(sha[1])}</code>`+ic('copy'),'commit')+'<span class="border"></span>':
      `<span class="muted">${ic('branch')}${prs.length} PRs · ${files.length} files</span>`
    const tally=`<div class="tally"><div class="meter"><div style="width:${100*chunks.filter(read).length/Math.max(1,chunks.length)}%"></div></div>${progress(chunks)} hunks</div>`
    const tabs=tabNames.map((r,i)=>`<a href="#${r}" ${route===r?'aria-current="page"':''}>${ic(['eye','book','code','launch'][i])}${title(r)}${i===2?`<span class="count">${single?files.length:prs.length}</span>`:''}</a>`).join('')
    return `<header><div class="wrap top"><div class="brand">${ic('logo')}<b>Review Map</b><span>/ &nbsp;${e(brand)}</span></div>
      <div class="row">${meta}<button class="outline" type="button" aria-label="Export Markdown" data-open-preview>${ic('download')}<span class="hide-sm">Export</span></button></div></div></header>
      <nav class="wrap nav v2-tabs" aria-label="Review map">${tabs}${single?'':tally}</nav>
      <div class="wrap canvas">${stale?`<p class="v2-alert">Revisions changed for ${data.outdated.map(idLabel).join(', ')}. Recheck the scenarios, evidence and release assumptions.</p>`:''}${body}</div>
      <footer class="wrap between"><span>Review Map v2 · ${single?`<code>${e(sha.join(' → '))}</code>`:progress(chunks)+' reviewed'}</span>
      <div class="row">${single?link('release','Release'):''}${link('overview','Walkthrough')}${link('findings',num(findings.length,'finding'))}${link('checks','Verification')}${link('summary','Summary')}${button('full','Full report','link')}</div></footer>`
  }

  // Keep the five-column prototype geometry. Independent PRs use a flat grid.
  function network(){
    const cols=layers()
    const flat=!cols||cols.length===1
    const width=Math.max(1000,(cols?.length||0)*210-50)
    const height=flat?0:124*Math.max(2,...cols.map(c=>c.length))
    const coords=new Map()
    if(!flat)cols.forEach((col,i)=>col.forEach((p,j)=>coords.set(p.id,[i*(width-160)/(cols.length-1),height/2+(j-(col.length-1)/2)*124])))
    let wires=''
    const tiles=prs.map((p,i)=>{
      const [x,y]=coords.get(p.id)||[0,0]
      if(!flat) for(const dep of p.depends){
        const [u,v]=coords.get(dep)
        const hot=i===selectedPR||prs[selectedPR].id===dep
        // Route edges that skip a column around the intermediate cards.
        const track = v < height/2 ? 8 : height-8
        const path = x-u>260
          ? `M${u+160} ${v} H${u+183} V${track} H${x-23} V${y} H${x-2}`
          : `M${u+160} ${v} C${u+187} ${v} ${x-27} ${y} ${x-2} ${y}`
        wires+=`<path class="wire ${hot?'hot':''}" d="${path}" marker-end="url(#${hot?'hot':'normal'})"/>`
      }
      const n=level(i)
      const desc=p.depends.length?'After '+p.depends.map(idLabel).join(', '):'Base branch'
      return `<button type="button" data-v2="node:${i}" class="tile v2-node ${i===selectedPR?'active':''}" style="--x:${x/width*100}%;--y:${y}px" aria-pressed="${i===selectedPR}" data-risk="${levels[n]}" title="${e(p.short)} · ${riskName(n)}">
        <span class="between"><span class="row">${dot(n)}<code>${shortName(p)}</code><span class="visually-hidden">${riskName(n)}</span></span><span>${groups[i].length&&groups[i].every(read)?check:progress(groups[i])}</span></span><b>${e(p.short)}</b><small>${desc}</small></button>`
    }).join('')
    const svg=`<svg aria-hidden="true" class="wires" viewBox="0 0 ${width} ${height}" preserveAspectRatio="none"><defs>${['normal','hot'].map((id,i)=>`<marker id="${id}" markerWidth="7" markerHeight="7" refX="6" refY="3" orient="auto" markerUnits="userSpaceOnUse"><path d="M0 0 L6 3 L0 6Z" fill="${i?'#693ce1':'#9297af'}"/></marker>`).join('')}</defs>${wires}</svg>`
    return `${cols?'':'<p class="v2-alert">Cyclic dependencies. Inspect the graph before ordering changes.</p>'}
      <div class="board"><div class="network v2-graph ${flat?'flat':''}" style="--height:${height}px;--width:${width>1000?Math.round(width*.78)+'px':'0px'};--tile:${160/width*100}%">${flat?'':svg}${tiles}</div></div>`
  }
  function attention(){
    const f=ranked[0], failed=checks.find(c=>statusOf(c)==='failed')
    const danger=failed||severity(f||{})===0
    const heading=failed?'Failed check':f?(f.kind==='Risk'?riskName(severity(f)):f.kind)+' · '+prName(prOf(f)):'What to check'
    const text=failed?.rule||f?.title||prs[selectedPR].intent.focus[0]||checks[0].rule
    const action=failed?button(`trace:${failed.story}:${failed.step}`,'Trace failure '+arrow,'solid'):f?go('findings/'+findings.indexOf(f),'Inspect finding '+arrow,'solid'):go('understand','See evidence '+arrow,'soft')
    return `<section class="panel pad spread ${danger?'warnpanel':''}"><h2 class="row">${ic('alert',danger?'tone0':'orange')}${e(heading)}</h2>
      <p>${rich(text)}</p><div class="actions">${action}${single?go('checks','Tests','link'):go('release','Check rollout','link')}</div></section>`
  }
  function glance(){
    const p=prs[selectedPR]
    const head=heading(data.title,data.overview)
    if(single){
      const rows=stories.flatMap((s,i)=>s.rows.map(row=>({row,i})))
      return head+flow(false)+`<div class="cols"><section class="panel table"><h2>Behavior changes</h2>
        <div class="tr first"><span>Scenario</span><span>Before</span><span>After</span></div>
        ${rows.slice(0,4).map(({row,i})=>button('scenario:'+i,`<span>${ic('file','purple')}${rich(row[0])}</span><span>${rich(row[1])}</span><span>${ic('arrow','green')}${rich(row[2])}</span>`,'tr')).join('')}
        ${rows.length>4?go('understand','All scenarios '+arrow):''}</section>${attention()}</div>`
    }
    const row=stories[0].rows[0]
    const labels=levels.filter((_,i)=>i<3||groups.some((g,j)=>level(j)===3))
    return head+`<div class="compare"><span class="before"><b>Before</b>${rich(row[1])}</span>${ic('arrow','purple')}<span class="after"><b>After</b>${rich(row[2])}</span>${button('scenario:0','Compare changes '+ic('code'),'link')}</div>
      <section class="panel"><div class="between bar"><h2 class="row">${ic('map','purple')}PR dependencies</h2>
        <div class="legend">Risk ${labels.map((l,i)=>`<span>${dot(i)}${l.toLowerCase()}</span>`).join('')}</div></div>${network()}
        <div class="nodeinfo between" aria-live="polite"><div><h3><span class="purple">${shortName(p)}</span> · ${e(p.title===prLabel(p)?p.short:p.title)}</h3><p>${rich(p.intent.goal)}</p>
          <div class="deps">${p.depends.length?'Requires '+p.depends.map(id=>button('node:'+prs.indexOf(byPR.get(id)),idLabel(id),'link')).join(' '):'No dependencies in this set'} · ${link('pr/'+p.id,'Intent & examples')} · ${link('architecture','All connections')}</div></div>
          ${button('review-pr:'+selectedPR,'Review '+shortName(p)+' '+arrow,'soft')}</div></section>
      <div class="split"><section class="panel"><div class="between bar"><h2>Scenarios to review</h2>${go('understand','All ('+stories.length+') '+arrow)}</div>
        <div class="stackList">${stories.slice(0,3).map((s,i)=>button('scenario:'+i,ic('branch','purple')+e(s.short)+`<span class="muted">${num(s.steps.length,'step')}</span>`+ic('next'),'item')).join('')}</div></section>${attention()}</div>`
  }


  function flow(expanded){
    const steps=sequence(), sampleRow=sample()
    const result=after?sampleRow.after:sampleRow.before
    const input=examples()[variant]?.input||stories[story].rows[0][0]
    const boxes=[['logo','orange','Input',input]]
    if(after){
      const picks=steps.length<3?steps.map((_,i)=>i):[0,steps.length-1]
      for(const i of picks)boxes.push(['code','purple',steps[i].label,fileMap.get(steps[i].file).layer,i])
    }
    boxes.push(['arrow','blue',after?'After':'Before',result])
    return `<section class="panel graph"><div class="between head"><h2>${e(stories[story].short)}</h2>
      <div class="segment" role="group" aria-label="Version">${['Before','After'].map((l,i)=>button('version:'+i,l,'',Boolean(i)===after)).join('')}</div></div>
      <div aria-live="polite"><div class="flow">${boxes.map(([glyph,color,name,desc,i])=>{
        const text=ic(glyph,color)+`<div><b>${e(name)}</b><small>${rich(desc)}</small></div>`
        return i==null?`<div class="box">${text}</div>`:button('inspect:'+i,text,'box')
      }).join('<div class="linker"></div>')}</div>
      ${expanded?`<p class="reason">${rich(stories[story].why)}</p>`:''}</div>
      <div class="between foot"><span class="row">${ic('info')}Illustrative path · ${num(steps.length,'step')} in the change</span>
      ${expanded?go('story/'+story,'Detailed walkthrough '+arrow):go('understand','Change scenario '+arrow)}</div></section>`
  }
  const audit = data.v2.assessment
  const independent = f => !stale && audit?.independent.findingIds.includes(f.id)
  function observations(c){
    if(!c.command&&!c.capture&&!c.before&&!c.after)return ''
    const record = c.capture
    const pair = ['Before','After'].map((label,i)=>{
      const sha = record && (i?record.tip:record.base)
      const status = record && (i?record.current:record.prior)
      const image = record?.images?.[i]
      return `<div><dt>${label}${sha?' · '+e(sha.slice(0,8))+' · '+e(status):''}</dt>
        <dd><pre>${e(i?c.after:c.before)}</pre>${image?`<img loading="lazy" alt="${label} screenshot" src="data:image/png;base64,${e(image)}">`:''}</dd></div>`
    }).join('')
    return `<details class="observations"><summary>${stale?'Historical results':record?e(record.kind)+' · Before and after':'Before and after'}</summary>
      ${c.command?`<pre>${e(c.command)}</pre>`:''}<dl class="observed">${pair}</dl></details>`
  }
  function assessmentPanel(){
    if(!audit)return ''
    const {scope, complexity, independent:review} = audit
    if(stale)return `<section class="section panel pad"><h2>Outdated assessment</h2><p>Repeat the audit, captures and independent review for the current revisions.</p></section>`
    const count = status => checks.filter(c=>c.status===status).length
    const summary = (label,value)=>`<summary>${label} <span class="muted">${e(value)}</span></summary>`
    const decisions = complexity.map(x=>`<article><h3><span class="purple">${e(x.action)}</span> · ${e(x.title)}</h3>
      <p><b>Requirement</b> ${e(x.requirement)}</p><p><b>Cost</b> ${e(x.cost)}</p>
      <p><b>Simpler option</b> ${e(x.alternative)}</p><p><b>Trade-off</b> ${e(x.tradeoff)}</p>
      ${fileButton(x.ref,idLabel(x.ref.split(':')[0])+' · View code '+arrow,x.line,x.side)}</article>`).join('')
    const issues = findings.filter(independent).map(f=>`<article>${link('findings/'+findings.indexOf(f),idLabel(prOf(f))+' · '+e(f.title))}<p>${e(f.body)}</p></article>`).join('')
    return `<section class="section panel audit"><h2>Engineering review</h2>
      <details>${summary('Complexity audit',num(complexity.length,'decision'))}<p>${e(scope)}</p>${decisions}</details>
      <details>${summary('Evidence',`${count('failed')} failed · ${count('passed')} passed · ${count('unverified')} unverified`)}${link('checks','Verification by PR '+arrow)} · ${link('findings','Failed cases '+arrow)}</details>
      <details>${summary('Independent review',review.status+(review.status==='unavailable'?'':' · '+num(review.findingIds.length,'finding')))}
        <p>${review.reviewer?`<b>${e(review.reviewer)}</b> · `:''}${e(review.coverage)}</p>${issues}</details></section>`
  }
  const findingFor = c => findings.find(f=>f.id===c.findingId)
  const checkPR = c => prOf(evidence(c))
  const checkMethod = c => c.method || 'Method unknown'
  function expectedFor(anchor, storyIndex=story){
    const related=checks.filter(c=>c.story===storyIndex && evidence(c)===anchor)
    if(!related.length)return ''
    return `<section class="expected-behaviors"><h4>Expected behavior</h4>
      <ul>${related.map(c=>`<li>${rich(c.expected||c.rule)}</li>`).join('')}</ul></section>`
  }
  const sameText=(a,b)=>String(a||'').trim().toLowerCase().replace(/\s+/g,' ')===String(b||'').trim().toLowerCase().replace(/\s+/g,' ')
  function checkCard(c, options={}){
    const anchor=evidence(c), f=findingFor(c), failed=c.status==='failed'
    const method=c.method||f?.evidenceMethod
    return `<article class="verification-evidence panel test">
      <div class="between check-heading"><h3>${failed?'Expected · '+rich(c.expected||c.rule):rich(c.rule)}</h3>${badgeFor(statusOf(c))}</div>
      ${!options.compact?`<p class="muted"><b>Method</b> · ${e(method||'Method unknown')}</p>`:''}
      <p><b>Scope</b> · ${link('story/'+c.story,e(stories[c.story].short||stories[c.story].title))} · ${e(anchor.label)}</p>
      ${c.evidence?`<p>${rich(c.evidence)}</p>`:''}
      ${options.compact&&c.method&&!sameText(c.method,options.method)
        ?`<p><b>Check method</b> · ${e(c.method)}</p>`:''}
      ${c.next?`<p><b>Next check</b> · ${rich(c.next)}</p>`:c.status==='unverified'?`<p><b>Next check</b> · Verify ${rich(c.expected||c.rule)}.</p>`:''}
      ${observations(c)}
      ${statusOf(c)==='unverified'?verificationControl(c.findingId,c):''}
      <div class="actions">${button('trace:'+c.story+':'+c.step,'Trace evidence '+arrow,'link')}
      ${fileButton(anchor.file,'View code '+arrow,anchor.line,anchor.side)}
      ${f&&!options.noFinding?link('findings/'+findings.indexOf(f),'Related finding '+arrow):''}</div></article>`
  }
  function verification(){
    return intro('Verification by PR','Recorded evidence and remaining checks, scoped to the pull request containing the traced step.')+
      prs.map(p=>{
        const list=checks.filter(c=>checkPR(c)===p.id)
        const failed=list.filter(c=>c.status==='failed')
        const count=status=>list.filter(c=>statusOf(c)===status).length
        const failureLinks=failed.map(c=>{
          const f=findingFor(c)
          return `<li>${link(f?'findings/'+findings.indexOf(f):'findings',e(c.expected||c.rule)+' '+arrow)} ${f?'':'<span class="muted">· No linked finding</span>'}</li>`
        }).join('')
        const tests=p.intent?.tests||[]
        return `<section class="section verification-pr"><h2>${link('pr/'+p.id,shortName(p))} · ${e(p.short)}</h2>
          ${list.length? `<p class="muted">${stale?count('outdated')+' outdated':count('passed')+' passed · '+count('unverified')+' unverified · '+count('failed')+' failed'}</p>
          ${failed.length?`<div class="failed-cases"><h3>Failed checks</h3><ul>${failureLinks}</ul></div>`:''}
          <div class="stack">${list.filter(c=>c.status!=='failed').map(c=>checkCard(c)).join('')}</div>`:'<p>No scoped checks recorded for this pull request.</p>'}
          <details class="recorded-verification"><summary>Recorded verification and tests</summary>
            <p>${rich(checkText(p))}</p>
            ${tests.length?`<ul>${tests.map(id=>`<li>${fileButton(id,e(fileMap.get(id)?.path||id))}</li>`).join('')}</ul>`:''}
          </details>
        </section>`
      }).join('')
  }
  function findingEvidence(f){
    const related=checks.filter(c=>c.findingId===f.id && c.status==='failed')
    if(f.kind!=='Risk'&&!f.evidenceMethod&&!f.evidenceDetail&&!related.length)return ''
    const distinctDetail=f.evidenceDetail&&!related.some(c=>sameText(c.evidence,f.evidenceDetail))
    const method=f.evidenceMethod||related.find(c=>c.method)?.method||'Unknown'
    return `<div class="evidence-methods"><b>Evidence method</b> · ${e(method)}
      ${distinctDetail?(related.length?`<details><summary>Additional evidence context</summary><p>${rich(f.evidenceDetail)}</p></details>`:`<p>${rich(f.evidenceDetail)}</p>`):''}</div>`+
      (related.length?`<section class="failed-cases"><h4>Failed cases</h4>${related.map(c=>checkCard(c,{noFinding:true,compact:true,method})).join('')}</section>`:'')
  }
  function unlinkedFailures(){
    const list=checks.filter(c=>c.status==='failed'&&!findingFor(c))
    return list.length?`<section class="section failed-cases"><h2>Other failed checks</h2>
      <p>These failures have no linked finding.</p><div class="stack">${list.map(c=>checkCard(c,{noFinding:true})).join('')}</div></section>`:''
  }
  function swimlane(steps){
    // Lanes describe the order of the traced changes, not inferred runtime calls.
    const lane=step=>fileMap.get(step.file).layer||prName(prOf(step))
    const names=[...new Set(steps.map(lane))]
    return `<div class="seq" style="--lanes:${names.length}"><div class="swim">${names.map(l=>`<span>${e(l)}</span>`).join('')}</div>`+
      steps.map((step,i)=>{
        const from=names.indexOf(lane(steps[Math.max(0,i-1)])), to=names.indexOf(lane(step))
        const x=(Math.min(from,to)+.5)*100/names.length, len=Math.abs(from-to)*100/names.length
        const mid=Math.max(18,Math.min(82,x+len/2))
        return `<button type="button" class="step ${to===from?'loop':to<from?'back':''} ${stepIndex===i?'active':''}" data-v2="step:${i}" style="--a:${x}%;--len:${len}%;--mid:${mid}%" aria-pressed="${stepIndex===i}" title="${e(step.title)}" aria-label="${i+1}. ${e(names[from])} → ${e(names[to])} · ${e(step.label)}">
          <span class="shaft"></span><span class="steptext">${read(lookup(step))?check:''}${e(step.label)}</span>
          <span class="mobile">${e(names[from])}${from===to?'':arrow+e(names[to])}</span></button>`
      }).join('')+'</div>'
  }
  function understand(){
    const s=stories[story], steps=sequence(), curr=steps[stepIndex]
    if(single)return heading(s.title,s.summary)+`<div class="controls">${storyControl()}${inputControl()}${options('step','Step',steps.map(x=>x.label),stepIndex)}</div>`+
      flow(true)+`<div class="summary">${steps.map((st,i)=>button('step:'+i,e(st.label),'choice'+(i===stepIndex?' active':''),i===stepIndex)).join('')}</div>`+detail(curr)
    const flags=stories.map((s,i)=>{
      const list=checks.filter(c=>c.story===i).map(statusOf)
      const ok=list.length&&list.every(v=>v==='passed')
      return button('scenario:'+i,(ok?check:list.includes('failed')?ic('alert','tone0'):ic('info','purple'))+e(s.short),'choice'+(story===i?' active':''),story===i)
    }).join('')
    const result=sample()
    return heading('Trace the change','Select an input and follow the steps by layer. Each arrow opens the corresponding diff.')+
      `<div class="summary">${flags}</div><div class="balanced"><section class="panel"><div class="scenario">
        <div class="between"><h2>${e(s.title)}</h2>${inputControl()}</div><p>${rich(s.summary)}</p>
        <dl class="scenario-comparison" aria-label="Behavior change">
          <div><dt>Before</dt><dd>${rich(result.before)}</dd></div>
          <div><dt>After</dt><dd>${rich(result.after)}</dd></div>
        </dl>
        <div class="between">${link('story/'+story,'Detailed walkthrough')}<small class="muted">Illustrative path</small></div></div>
        ${swimlane(steps)}<div class="between foot">${button('prevstep','← Back','link')}<span>${stepIndex+1} / ${steps.length}</span>${button('nextstep','Next '+arrow,'link')}</div>
        </section>${detail(curr)}</div>`
  }

  function detail(anchor){
    const part=lookup(anchor)
    if(!part)return '<p>Anchor unavailable. Rebuild the map.</p>'
    const file=fileMap.get(part.file), p=byPR.get(file.pr), rows=parseInlineDiff(file.diff)
    const target=diffTarget(rows,anchor.line,anchor.side)
    let start=target, end=target+1
    while(start>0&&!rows[start-1].raw.startsWith('@@ '))start--
    while(end<rows.length&&!rows[end].raw.startsWith('@@ '))end++
    const syntax=highlightedDiffRows(file,rows)
    const body=rows.slice(start,end).map((row,i)=>`<div class="line ${row.kind} ${i+start===target?'target':''}" ${i+start===target?'data-focus-line="true"':''}><i>${row.oldNo??''}</i><i>${row.newNo??''}</i><span>${syntax[i+start]}</span></div>`).join('')
    const note=lineNoteKey(file.id,anchor.side,anchor.line)
    const related=ranked.filter(f=>lookup(f)===part)
    const trace=place()[0]==='understand'
    const marked=read(part)
    return `<article class="panel sticky v2-detail" id="v2-detail">
      ${trace?`<div class="hint"><b>Step ${stepIndex+1}</b> · ${rich(anchor.body)}</div>`:''}
      ${trace?expectedFor(anchor):''}
      <div class="filehead"><div class="between"><code>${shortName(p)} · ${e(file.path)}</code><span class="mark muted">${dot(part.risk)}${riskName(part.risk)}</span></div>
        <h3>${rich(anchor.title||related[0]?.title||file.role||file.path.split('/').pop())}</h3>
        <div class="between">${fileButton(file.id,'Full diff '+arrow,anchor.line,anchor.side)}
        ${single&&!trace?button('file-read:'+part.index,state.read[file.id]?check+'File reviewed':'Mark file reviewed','outline',!!state.read[file.id]):''}</div>
        ${related.map(f=>link('findings/'+findings.indexOf(f),ic('alert','orange')+(independent(f)?'Independent review · ':'')+(f===anchor?'Inspect finding':e(f.title)))).join('')}</div>
      <div class="diff">${body}</div>
      <div class="note"><div class="between">${button('mark:'+part.index,marked?ic('check')+'Hunk reviewed':'Mark hunk reviewed','solid',marked)}
        ${trace?button('open:'+part.index,'In Review '+arrow,'link'):button('next','Next '+arrow,'link')}</div>
        <label>Line note · ${e(anchor.side)} ${anchor.line}<textarea data-manual="${e(note)}" rows="2" placeholder="Add a question or suggestion…">${e(state.manual[note]||'')}</textarea></label>
        <div class="between"><span class="muted">Private review</span>${single&&!trace?'':reviewControl(p)}</div></div></article>`
  }
  function queues(){
    if(mode===0)return [...new Set(sequence().map(lookup))]
    if(mode===1)return chunks.slice().sort((a,b)=>a.risk-b.risk||Number(fileMap.get(b.file).critical)-Number(fileMap.get(a.file).critical))
    return groups.flat()
  }
  function reviewAnchor(c){
    if(mode===0)return sequence().find(step=>lookup(step)===c)
    const finding=ranked.find(f=>lookup(f)===c)
    if(mode===1&&finding)return finding
    return focused.get(c.index)||finding||c
  }
  function review(){
    const list=queues()
    if(!list.includes(chunks[selected]))selected=list[0].index
    const here=chunks[selected]
    const label=c=>mode===0?'Execution order':mode===1?riskName(c.risk):prName(prOf(c))
    const listHtml=list.map((c,i)=>{
      const file=fileMap.get(c.file), name=file.path.split('/').pop()
      const head=!i||label(c)!==label(list[i-1])?`<h3>${e(label(c))}</h3>`:''
      const current=c===here, anchor=reviewAnchor(c)
      return head+button('pick:'+c.index,(read(c)?check:dot(c.risk))+`<span title="${e(file.path)}">${e(name)}</span><small>${single?'':e(prName(file.pr))+' · '}${anchor.side==='old'?'−':'+'}${anchor.line}</small>`,current?'active':'',current)
    }).join('')
    const control=`<div class="summary">${['By behavior','By risk','By PR'].map((l,i)=>choose('mode:'+i,l,i===mode)).join('')}${mode===0?storyControl()+inputControl():''}<span class="muted">${progress(list)} hunks</span>${button('unread','Next unread '+arrow,'link')}${link('files','All files')}${link('findings','Findings')}</div>`
    const panel=`<div class="panel ${single?'files':'queue'} v2-queue">${listHtml}</div>`
    const sidebar=single?`<aside>${panel}<div class="panel pad section stack">${reviewControl(prs[0])}<button class="soft wide" data-open-preview>${ic('download')}Export .md</button><p class="muted">Your notes and rating stay local.</p></div></aside>`:panel
    return heading('Code review','Progress and notes follow each hunk across views. File review is tracked separately.')+control+
      `<div class="${single?'workspace':'reviewgrid'}">${sidebar}${detail(reviewAnchor(here))}</div>`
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

    const sorted=layers()
    const presets=[choose('none','Base only',!deployed.size&&!enabled)]
    for(const [i,p] of prs.slice(0,3).entries()){
      if(single||unit(p.id).length===prs.length)break
      const rest=prs.filter(q=>!unit(p.id).includes(q.id))
      presets.push(choose('rollback:'+i,'Without '+prLabel(p),deployed.size===rest.length&&rest.every(q=>deployed.has(q.id))))
    }
    presets.push(choose('all',flag?'All changes · OFF':'All changes',deployed.size===prs.length&&!enabled))
    if(flag)presets.push(choose('on','All changes · ON',deployed.size===prs.length&&enabled))
    const switcher=flag?`<span class="row"><code>${e(flag)} ${enabled?'ON':'OFF'}</code><button class="switch ${enabled?'on':''}" data-v2="flag" role="switch" aria-label="${e(flag)}" aria-checked="${enabled}"><span></span></button></span>`:''
    return heading('Release simulation','Select deployed changes and check the recorded rules. This preview never deploys code.'+(data.parts.length?' Parts of a PR toggle together.':''))+
      `<div class="summary">${presets.join('')}</div>
      <div class="balanced"><section class="panel"><div class="between bar"><h2>Deployed · ${deployed.size}/${prs.length}</h2>${switcher}</div>
      <div class="deploy">${prs.map((p,i)=>`<label><input type="checkbox" data-v2-select="deploy" value="${i}" ${deployed.has(p.id)?'checked':''}><code>${shortName(p)}</code>${e(p.short)}
        <small>${p.depends.length?'Uses '+p.depends.map(id=>`<span class="${deployed.has(p.id)&&!deployed.has(id)?'tone0':''}">${idLabel(id)}</span>`).join(', '):'Independent'}</small></label>`).join('')}</div></section>
      <div class="stack"><section class="v2-detail panel pad spread ${blockers.length?'warnpanel':status==='No matching blocker'?'pass':''}" aria-live="polite">
        <h2 class="row">${blockers.length?ic('alert','tone0'):ic('info','purple')}${status}</h2>
        <p>${release&&!stale?`${matches.length} of ${release.rules.length} rules apply. Unmodeled cases remain unknown.`:'No current release rules. Confirm deployment requirements manually.'}</p>
        ${[...blockers,...matches.filter(r=>r.level!=='block')].map(r=>`<div class="issue">${r.level==='block'?ic('x','tone0'):ic('info','orange')}<span><b>${e(r.level)}</b> · ${rich(r.reason)}</span>${button('trace:'+r.story+':'+r.step,'Trace','link')}</div>`).join('')}
        ${affected.map(([p,id])=>`<div class="issue">${ic('info','orange')}${shortName(p)} uses ${idLabel(id)}. Check the previous contract.</div>`).join('')}
        <div class="actions">${affected.length?button('complete','Include dependencies','soft'):''}${enabled?button('flag','Disable flag','outline'):''}${link('checks','Verification')}</div></section>
        <section class="panel pad stack"><h3>Dependency order</h3><div class="level">${sorted?sorted.map(col=>'<span>'+col.map(shortName).join(' + ')+'</span>').join(arrow):'Cyclic graph. Inspect manually.'}</div>
        <p class="muted">Code references alone do not establish deployment constraints.</p></section></div></div>`

  }

  const unit=id=>data.parts.find(ids=>ids.includes(id))||[id]
  function setStory(i){story=i;variant=-1;stepIndex=0;after=true}
  function mounted(){
    const board=$('.board'), tile=$('.tile.active')
    if(board&&tile&&board.scrollWidth>board.clientWidth)board.scrollLeft=tile.offsetLeft-(board.clientWidth-tile.clientWidth)/2
    const diff=$('#v2-detail .diff'), target=diff?.querySelector('[data-focus-line]')
    if(target)diff.scrollTop=target.offsetTop-diff.clientHeight/2
    const queue=$('.v2-queue'), item=queue?.querySelector('[aria-pressed=true]')
    if(item)queue.scrollTop=item.offsetTop-queue.clientHeight/2
  }
  document.addEventListener('change',ev=>{
    const action=ev.target.dataset.v2Select
    if(!action)return
    const i=Number(ev.target.value)
    if(action==='rating'){
      const id=place()[0]==='understand'?prOf(sequence()[stepIndex]):prOf(chunks[selected])
      state.ratings[id]={revision:byPR.get(id).head,value:i}
      save()
      return
    }
    if(action==='deploy'){
      for(const id of unit(prs[i].id)){
        if(ev.target.checked)deployed.add(id)
        else deployed.delete(id)
      }
    }
    if(action==='story')setStory(i)
    if(action==='case'){variant=i-1;stepIndex=0}
    if(action==='step')stepIndex=i
    if(action==='story'||action==='case')selected=lookup(sequence()[0]).index
    render(true)
    $(`[data-v2-select="${action}"]${action==='deploy'?`[value="${i}"]`:''}`)?.focus({preventScroll:true})
  })

  document.addEventListener('click',ev=>{
    const el=ev.target.closest('[data-v2]')
    if(!el)return
    const [action,value,offset]=el.dataset.v2.split(':')
    const i=Number(value)
    let route=place()[0]
    switch(action){
      case 'go':route=value;break
      case 'full':window.parent.openFullReport();return
      case 'copy':{
        const sha=data.v2.revisions[prs[0].id].split('..')[1]
        Promise.resolve().then(()=>navigator.clipboard.writeText(sha)).then(()=>toast('Revision copied')).catch(()=>toast(sha))
        return
      }
      case 'version':after=!!i;break
      case 'inspect':stepIndex=i;route='understand';break
      case 'nextstep':case 'prevstep':stepIndex=(stepIndex+sequence().length+(action==='nextstep'?1:-1))%sequence().length;break
      case 'file-read':{
        const id=chunks[i].file
        state.read[id]=!state.read[id];markFile(id);save();break
      }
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
      case 'next':case 'unread':{
        const list=queues(), n=list.indexOf(chunks[selected])
        const next=list.slice(n+1).concat(list.slice(0,n+1)).find(c=>action==='next'||!read(c))
        if(!next){toast('No unread hunks in this queue.');return}
        selected=next.index;break
      }
      case 'all':case 'on':case 'rollback':
        deployed=new Set(prs.map(p=>p.id))
        if(action==='rollback')unit(prs[i].id).forEach(id=>deployed.delete(id))
        else enabled=action==='on'
        break
      case 'none':deployed.clear();enabled=false;break
      case 'flag':enabled=!enabled;break
      case 'complete':
        for(const id of deployed)for(const dep of byPR.get(id).depends)unit(dep).forEach(k=>deployed.add(k))
        break
      default:return
    }
    if(route!==place()[0]){location.hash=route;return}
    render(true)
    document.querySelector('[data-v2="'+el.dataset.v2+'"]')?.focus({preventScroll:true})
    if(['step','pick','next','trace','inspect','nextstep','prevstep','unread'].includes(action))$('#v2-detail')?.scrollIntoView({block:'nearest'})
  })
  const views = {glance, understand, review, release:rollout}
  return {routes,title,frame,mounted,markFile,exportLines,verification,findingEvidence,unlinkedFailures,expectedFor,page:r=>views[r]()+(r==='glance'?assessmentPanel():'')}
})()

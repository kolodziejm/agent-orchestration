/* The author supplies the reading order. Shared topics alone never create edges. */
function readerPRName(id){
  const pr=byPR.get(id)
  return prLabel(pr)||pr.name||id
}
function readerRelations(){
  const {relations}=data.v2.reader
  if(prs.length<2)return ''
  if(!relations.length)return '<p class="rm-independent">No cross-PR dependencies were identified. You can review these changes separately.</p>'
  const labels={dependency:'Review order',feature:'Shared behavior',conflict:'Potential conflict'}
  const prLink=id=>{
    const chapter=data.v2.reader.chapters.find(c=>c.pr===id)
    const name=readerPRName(id)
    return chapter?readerLink('read/'+chapter.story,name,'plain'):readerOpen('pr/'+id,name)
  }
  return `<section class="rm-relations"><h2>How these changes connect</h2>${relations.map(r=>
    `<div class="rm-relation"><div><b>${labels[r.kind]}</b> ${prLink(r.from)}
    ${r.kind==='dependency'?readerIcon('go'):' &amp; '}${prLink(r.to)}</div><p>${rich(r.reason)}</p></div>`
  ).join('')}</section>`
}
function readerOverview(){
  const {chapters,relations}=data.v2.reader
  const read=readerState.readerChapters||{}
  const started=chapters.some(c=>read[c.story])
  const next=chapters.find(c=>!read[c.story])
  const count=prs.length===1?'Single pull request':prs.length+(relations.length?' pull requests':' independent pull requests')
  const rows=readerGroups.map((g,index)=>{
    const main=stories[g.stories[0]],pr=byPR.get(g.id)
    const suggested=next?.pr===g.id
    const target=suggested?next.story:g.stories[0]
    const action=suggested?(started?'Continue reading':'Start here'):(g.stories.every(i=>read[i])?'Revisit':'Read')
    const title=pr.intent?.goal||main.summary
    return `<a class="route${suggested?' suggested':''}" href="#reader/story/${target}">
      <span class="rm-tile" aria-hidden="true">${String(index+1).padStart(2,'0')}</span>
      <div class="route-copy"><div class="track-title">${e(g.name)} <span>${e(readerPRName(g.id))}</span></div>
        <h2>${e(main.title)}</h2>${title&&title!==main.title?`<p>${rich(title)}</p>`:''}</div>
      <span class="${suggested?'primary':'route-read'}">${action} ${readerIcon('go')}</span></a>`
  }).join('')
  return `<div class="context-home">
    <div class="eyebrow">${readerIcon('pr')}${count}</div>
    <h1>${e(data.title)}</h1><p class="lead">${rich(data.overview)}</p>
    ${readerRelations()}
    <div class="routes">${rows}</div>
    ${!next?readerLink('review','Review findings'):''}
    <footer>${readerIcon('file')}${num(data.files.length,'changed file')} · ${num(findings.length,'finding')}
      ${readerOpen('checks','Verification')}${readerOpen('review','All changes')}</footer>
  </div>`
}
function readerStoryRail(i){
  const groups=readerGroups.map(g=>{
    const rows=g.stories.map(n=>{
      const selected=i===n?' aria-current="page"':''
      const mark=readerState.readerChapters?.[n]?readerIcon('check'):'<i></i>'
      return `<a href="#reader/story/${n}"${selected}>${mark}${e(stories[n].short||stories[n].title)}</a>`
    }).join('')
    return `<div class="rail-group"><h4>${e(readerPRName(g.id))} &nbsp; ${e(g.name)}</h4>${rows}</div>`
  }).join('')
  return `<aside class="rm-rail"><details class="contents"${matchMedia('(min-width:851px)').matches?' open':''}>
    <summary>Reading order ${readerIcon('down')}</summary>${groups}</details></aside>`
}
function readerComparison(t,story){
  // The timeline is only meaningful with a common end date.
  if(t.timeline?.length===2&&t.timeline[0].end===t.timeline[1].end){
    const maxSpan=Math.max(...t.timeline.map(row=>row.span))
    const lines=t.timeline.map(row=>`<div class="cal-line">
      <div class="cal-label">${e(row.label)}</div>
      <div class="cal-bar"><div style="width:${100*row.span/maxSpan}%">
      <b>${e(row.start)}</b><span>${num(row.span,'day')}</span></div></div>
      <b class="terminus">${e(row.end)}</b></div>`).join('')
    return `<figure class="reminders">${lines}<figcaption><span><i></i>First appears</span>
      <span>${readerIcon('flag',14)} Due date</span></figcaption></figure>`
  }
  const headers=t.headers||['Detail','Before','After']
  const rows=story.rows.map(row=>`<tr><th scope="row">${rich(row[0])}</th><td>${rich(row[1])}</td><td>${rich(row[2])}</td></tr>`).join('')
  return `<table><thead><tr>${headers.map(h=>`<th scope="col">${e(h)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table>`
}
function readerRisk(t){
  if(!t.findingId)return ''
  const index=findings.findIndex(f=>f.id===t.findingId)
  const f=findings[index]
  if(!f)return ''
  const risk=f.kind==='Risk'
  const comparison=t.findingComparison
  const intro=[f.context,comparison?'':f.examples?.[0]?.input].filter(Boolean)
  const label=risk?`${e(f.level)} risk`:e(f.kind)
  return `<section class="story-risk">
    <div class="severity ${e(f.level)}">${readerIcon('flag')}${label}</div><h3>${e(f.title)}</h3>
    ${[...new Set(intro)].map(p=>`<p>${rich(p)}</p>`).join('')}
    ${comparison?`<dl class="rm-comparison">${comparison.map(row=>
      `<div><dt>${rich(row.label)}</dt><dd>${rich(row.detail)}</dd></div>`).join('')}</dl>`:''}
    ${f.body&&!intro.includes(f.body)?`<p>${rich(f.body)}</p>`:''}
    <small><strong>${e(f.evidenceMethod||'Method not recorded')}</strong>${f.evidenceDetail?' · '+rich(f.evidenceDetail):''}</small>
    ${readerLink('review/'+index,risk?'Review this risk':'Review this decision','plain')}
  </section>`
}
function readerStory(i){
  const {chapters}=data.v2.reader
  const pos=chapters.findIndex(c=>c.story===i)
  const t=chapters[pos],story=stories[i],pr=byPR.get(t.pr)
  const cases=data.v2.cases.filter(c=>c.story===i)
  const other=cases.filter((_,k)=>k!==t.primary)
  const owners=[...new Set(t.steps.map(idx=>fileMap.get(story.steps[idx].file).pr))]
  const scope=owners.length>1?owners.map(readerPRName).join(' + '):readerPRName(t.pr)+' / '+pr.short
  const heading=`${e(scope)}${chapters.length>1?' &nbsp; · &nbsp; '+(pos+1)+' of '+chapters.length:''}`
  const steps=t.steps.map((index,k)=>{
    const a=story.steps[index]
    const label=owners.length>1?`<small>${e(readerPRName(fileMap.get(a.file).pr))}</small>`:''
    return `<div class="rm-step"><div class="rm-num">${k+1}</div><div>${label}
      <h3>${e(a.title)}</h3><p>${rich(a.body)}</p>${readerDiff(a)}</div></div>`
  }).join('')
  const examples=other.map(c=>`<div><h3>${rich(c.input)}</h3>
    <p><b>Starting point</b> &nbsp;${rich(c.before)}</p>
    <p><b>With this change</b> &nbsp;${rich(c.after)}</p></div>`).join('')
  const back=pos?'read/'+chapters[pos-1].story:'overview'
  const next=chapters[pos+1]
  const nextLabel=next?'Next · '+(stories[next.story].short||stories[next.story].title):findings.length?'Review findings':'Review changes'
  const nextRoute=next?readerRoute('read/'+next.story):findings.length?readerRoute('review'):'review'
  return `<div class="rm-reading chapters${chapters.length===1?' rm-single':''}">
    ${chapters.length>1?readerStoryRail(i):''}
    <article class="story rm-article">
      <div class="eyebrow">${heading}</div><h1>${e(story.title)}</h1>
      <div class="context"><p class="lead">${rich(t.context)}</p></div>
      <section class="problem intro-block"><h2>${e(t.problemTitle||'The problem')}</h2><p>${rich(t.problem)}</p></section>
      <section class="change intro-block"><h2>${e(t.changeTitle||'What changes')}</h2><p>${rich(t.change)}</p></section>
      <section class="sample"><div class="eyebrow">Example</div><h2>${e(t.exampleTitle)}</h2>
        ${t.exampleIntro?`<p>${rich(t.exampleIntro)}</p>`:''}${readerComparison(t,story)}
        <div class="takeaway">${readerIcon('go')}<span>${rich(t.takeaway)}</span></div></section>
      <section class="logic"><h2>How it works in the code</h2>
        ${t.diagram?`<div class="flowline">${t.diagram.map(x=>`<div>${e(x)}</div>`).join(readerIcon('go'))}</div>`:''}
        ${steps}</section>
      ${readerRisk(t)}
      ${examples?`<details class="examples"><summary>${readerIcon('down')} ${num(other.length,'more example')}</summary>${examples}</details>`:''}
      <div class="end">${readerLink(back,'Back','plain')}
        <a class="primary" data-reader-read="${i}" href="#${nextRoute}">${e(nextLabel)} ${readerIcon('go')}</a></div>
    </article>
  </div>`
}

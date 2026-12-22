
/* Guided review. A completed walkthrough and a fully read diff are distinct. */
const prStoryIndexes=new Map(prs.map(p=>[p.id,stories.map((s,i)=>scope(i,p.id).length?i:-1).filter(i=>i>=0)]))
const prGroup=p=>p.group||stories[prStoryIndexes.get(p.id)?.[0]]?.group||'Pull requests'
const tracks=Object.entries(group(prs,prGroup)).map(([name,items])=>({name,ids:items.map(p=>p.id),description:items.find(p=>p.groupDescription)?.groupDescription||''}))
const order=prs
state.walked??={}
const finished=()=>order.filter(p=>state.walked[p.id]).length
const remaining=()=>order.filter(p=>!state.walked[p.id]).sort((a,b)=>Number(b.id===state.resume)-Number(a.id===state.resume))
const mark=id=>icon(state.walked[id]?'check':remaining()[0]?.id===id?'focus':'empty')
const journeyLink=(id,cls='j-tag')=>link('pr/'+id,e(prLabel(byPR.get(id)||{id}))+' · '+e(prTitle(byPR.get(id))),cls,byPR.get(id)?.title||prTitle(byPR.get(id)))
const narrowDeps=p=>(p.depends||[]).filter(id=>!(p.depends||[]).some(other=>byPR.get(other)?.depends?.includes(id)))
const nextUsers=p=>prs.filter(q=>narrowDeps(q).includes(p.id)).map(q=>q.id)
Object.assign(paths,{
 focus:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 laptop:'M3 17h18V4H3v13ZM1 20h22M8 20h8',
 list:'M9 5h12M9 12h12M9 19h12M2 5l1 1 2-2M2 12l1 1 2-2M2 19l1 1 2-2',
 compass:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M16 8l-3 5-5 3 3-5 5-3',
 shield:'M12 2l8 3v6c0 5-4 9-8 11-4-2-8-6-8-11V5zM8 12l3 3 5-6',
 layers2:'M12 3 2 8l10 5 10-5-10-5ZM2 12l10 5 10-5M2 16l10 5 10-5'
})
function journeySide(route,name){
 const old=$('#side nav'),scroll=old?.scrollTop||0
 const prev=new Map([...document.querySelectorAll('#side details')].map(d=>[d.dataset.name,d.open]))
 const nav=(r,k,t,n='')=>link(r,(k?icon(k):'')+e(t)+(n!==''?' <span class="count">'+n+'</span>':''),'navlink'+(route===r?' active':''))
 const caption=t=>'<div class="caption">'+t+'</div>'
 const entries=singlePeer?'':`<div class="j-progress"><div class="between"><b>Review journey</b><span>${finished()} of ${order.length}</span></div><div class="meter"><i style="width:${order.length?100*finished()/order.length:0}%"></i></div></div>`+
 tracks.map(t=>{
   const active=t.ids.some(id=>route==='pr/'+id)
   const expanded=active||(prev.get(t.name)??(t.ids.includes(remaining()[0]?.id)))
 return `<details data-name="${e(t.name)}" ${expanded?'open':''}><summary>${icon('right')}${e(t.name)}<span class="count">${t.ids.filter(id=>state.walked[id]).length}/${t.ids.length}</span></summary>${t.ids.map(id=>link('pr/'+id,mark(id)+'<span class="navpr">'+e(prLabel(byPR.get(id)||{id}))+'</span><span>'+e(prTitle(byPR.get(id)))+'</span>','navlink j-nav'+(route==='pr/'+id?' active':'')+(state.walked[id]?' is-done':''),byPR.get(id)?.title)).join('')}</details>`
 }).join('')
 $('#side').innerHTML=link(data.v2?'glance':'overview',icon('logo')+'Review map','brand')+'<nav>'+
 nav('overview','home',singlePeer?'PR overview':'Overview')+entries+
 caption('Explore')+(singlePeer?nav('discussion','chat','PR discussion',peer.discussion?.length||0):nav('architecture','layers','Architecture'))+nav('files','file','Changed files')+nav('checks','check','Verification')+
 caption('Review')+nav('findings','flag',peer?'Suggested comments':'Findings',findings.length)+
 '<button class="navlink j-full" type="button" data-full-report>'+icon('file')+'Full report</button></nav>'+
 `<footer>${link('summary',icon('note')+(peer?'Your review':'Review summary')+icon('right'),'btn j-resume'+(route==='summary'?' on':''))}</footer>`
 $('#side nav').scrollTop=scroll
 $('#side .active')?.setAttribute('aria-current','page')
 $('#top').innerHTML=`<div class="crumb"><button class="square" id="menu" aria-label="Open navigation" aria-controls="side" aria-expanded="false">${icon('menu')}</button>${link('overview',singlePeer?e(peer.repo||'Pull request')+' · '+e(prLabel(prs[0])):e(data.repository||data.title||'Pull request review'),'')}${icon('right')}<b>${e(name)}</b></div><div class="flex"><button id="search" aria-label="Search"><span>${icon('search')}</span>Search <kbd>⌘ K</kbd></button><button class="square" id="theme" aria-label="Toggle dark mode">${icon(state.dark?'sun':'moon')}</button></div>`
}
function journeyCTA(cls='btn primary'){
 const p=remaining()[0]
 return `<a class="${cls}" data-continue href="${p?'#pr/'+encodeURIComponent(p.id):'#summary'}">${p?(finished()||state.resume)?'Continue review':'Start review':'Review summary'} ${icon('arrow')}</a>`
}
function overviewFlow(){
 if(!tracks.length)return '<div class="panel"><p>No pull requests are included in this report.</p></div>'
 return `<div class="j-groups">${tracks.map(t=>`<section class="j-group"><div class="j-glyph">${icon('layers2')}</div><div><h3>${e(t.name)}</h3>${t.description?'<p>'+rich(t.description)+'</p>':''}<div class="flex">${t.ids.map(id=>journeyLink(id,'j-tag')).join('')}</div></div></section>`).join('')}</div>`
}
function journeyHome(){
 if(singlePeer)return intentPage(prs[0])
 const p=remaining()[0]
 const title=data.title||'Understand this pull request stack',summary=data.overview||data.description||'Follow the scenarios affected by these pull requests, then inspect each change in context.'
 return `<div class="j-kicker">${icon('branch')} ${e(data.repository||'Pull request review')} <span>·</span> ${order.length} pull request${order.length===1?'':'s'}</div>
 <h1>${e(title)}</h1>
 <p class="lead">${rich(summary)}</p>
 <div class="j-start">${journeyCTA()}${p?'<span class="small">'+(finished()||state.resume?'Next':'Start with')+' '+journeyLink(p.id,'link')+'</span>':'<b class="green">All walkthroughs complete</b>'}</div>`+
 section('How the changes fit together',link('architecture','See dependencies '+icon('arrow')))+overviewFlow()+
 section('Suggested review order',`<span class="small">${finished()} of ${order.length} walkthroughs complete</span>`)+
 `<div class="box j-stages">${tracks.map((t,i)=>`<div class="j-stage"><span class="j-index">${String(i+1).padStart(2,'0')}</span><div><h3>${e(t.name)}</h3>${t.description?'<p>'+rich(t.description)+'</p>':''}<div class="flex">${t.ids.map(id=>journeyLink(id,'j-tag'+(state.walked[id]?' is-done':''))).join('')}</div></div></div>`).join('')}</div>`
}


function connections(p){
 const before=narrowDeps(p),after=nextUsers(p)
 const side=(label,ids,empty)=>`<div><div class="j-caption">${label}</div><div class="flex">${ids.map(id=>journeyLink(id)).join('')||'<span class="small">'+empty+'</span>'}</div></div>`
 if(!before.length&&!after.length)return ''
 return `<div class="j-relations">${side('Builds on',before,'Starts independently')}${icon('arrow')}<div class="j-current">${e(prLabel(p))} · ${e(prTitle(p))}</div>${icon('arrow')}${side('Used by',after,'Last step in this stack')}</div>`
}
function evidenceTable(){
 return peer.claims?.length?`<details class="fold j-claims"><summary>Check the author’s claims against the patch</summary><div class="box">${peer.claims.map(x=>`<div class="claim"><b>${rich(x.claim)}</b>${badge(x.status,x.status==='Verified'?'green':'amber')}<span>${rich(x.evidence)}${x.status!=='Unverified'?ref(x):''}</span></div>`).join('')}</div></details>`:''
}
function layerCards(d){
 const layers=Array.isArray(d.layers)?d.layers:[]
 if(!layers.length)return ''
 return `<div class="j-layers" data-layer-count="${layers.length}">${layers.map(x=>{const file=fileMap.get(x.file);return file?fileButton(x.file,`<span class="j-layer-title">${e(x.label||file.role||file.path)}</span>${x.detail?'<span class="j-detail">'+rich(x.detail)+'</span>':''}<span class="j-file">${icon('code')}<span title="${e(file.path)}">${e(file.path.split('/').pop())}</span></span>`,'','new','j-layer'):'<div class="j-layer"><span class="j-layer-title">'+e(x.label||'Code area')+'</span>'+(x.detail?'<span class="j-detail">'+rich(x.detail)+'</span>':'')+'</div>'}).join('')}</div>`
}
function intentPage(p){
 const i=order.indexOf(p),d=p.intent||p,track=tracks.find(t=>t.ids.includes(p.id)),fs=prFiles(p.id)
 const title=singlePeer?p.title:prTitle(p)
 const sourceLink=singlePeer&&external(peer.url,'PR description')
 const metadata=singlePeer?(peer.status?badge(peer.status,'purple'):'')+meta('branch',prLabel(p)+(peer.author?' by @'+peer.author:''))+external(peer.url,'Original PR'):
  `<span>${icon('branch')}${e(prLabel(p))} · ${e(track?.name||'Pull requests')}</span><span>${state.walked[p.id]?badge('Walkthrough complete','green'):'PR '+(i+1)+' of '+order.length}</span>`
 return `<div class="meta j-premeta">${metadata}${link(singlePeer?'files':'files/'+p.id,num(fs.length,'changed file'),'link')}</div>
 <h1>${e(title)}</h1>
 <p class="lead">${rich(d.goal||d.description||p.description||p.summary||p.title||'Follow this pull request through its changed code and related scenarios.')}</p>
 ${sourceLink||d.source?'<div class="j-source">'+(sourceLink?'Intent from the '+sourceLink:rich(d.source))+'</div>':''}
 ${exampleSet('intent',p.examples)}
 ${d.evidence?'<div class="j-evidence"><b>What the patch shows</b><p>'+rich(d.evidence)+'</p></div>':''}
 ${singlePeer?evidenceTable():''}
 ${d.fit||d.layers?.length?section('How it fits',singlePeer?'':link('architecture','Architecture '+icon('arrow'))):''}
 ${d.fit?'<p>'+rich(d.fit)+'</p>':''}
 ${singlePeer?'':connections(p)}
 ${layerCards(d)}
 ${d.focus?.length?'<div class="j-focus"><h3>'+icon('compass')+' What to look for</h3><ul>'+d.focus.map(q=>'<li>'+rich(q)+'</li>').join('')+'</ul></div>':''}
 <div class="j-start"><button class="btn primary" data-implement>Review implementation ${icon('arrow')}</button></div>
 <section id="implementation" tabindex="-1">${implementation(p)}</section>${journeyFooter(p)}`
}
function followingPR(id){
 const index=order.findIndex(p=>p.id===id)
 return [...order.slice(index+1),...order.slice(0,index)].find(p=>!state.walked[p.id])
}
function journeyFooter(p){
 const next=followingPR(p.id)
 const read=prFiles(p.id).filter(f=>state.read[f.id]).length
 const destination=next?'Next · '+prLabel(next)+' '+prTitle(next):peer?'Your review':'Review summary'
 return `<div class="j-end">
 <div class="between"><h3>${state.walked[p.id]?'Walkthrough complete':'End of '+e(prLabel(p))}</h3>${link('files/'+p.id,read+' of '+prFiles(p.id).length+' files reviewed '+icon('right'))}</div>
 <p class="small">Completing this walkthrough leaves file review status and open questions unchanged.</p>
 <div class="actions">${state.walked[p.id]?`<button data-undo="${e(p.id)}" class="btn">Reopen walkthrough</button>${go(next?'pr/'+next.id:'summary',destination)}`:`<button class="btn primary" data-complete="${e(p.id)}">Complete walkthrough ${icon('arrow')}</button><span class="small">${e(destination)}</span>`}</div>
 </div>`
}
function architecturePage(){
 return intro('Architecture','Follow each pull request back to its prerequisites. Expand a row to see the full dependency list.')+
 section('Pull request dependencies')+`<div class="box j-graph">${order.map(p=>`<details><summary><span class="j-graph-row"><span class="j-pid">${e(prLabel(p))} · ${e(prTitle(p))}</span><span class="j-from">${narrowDeps(p).length?'Builds on '+narrowDeps(p).map(id=>e(prLabel(byPR.get(id)||{id}))).join(', '):'Independent'}</span>${icon('right')}</span></summary>
 <div class="j-inside">${p.fit||p.intent?.fit?'<p>'+rich(p.fit||p.intent.fit)+'</p>':''}${connections(p)}
 ${(p.depends||[]).length?'<div class="flex info"><span class="small">All prerequisites</span>'+p.depends.map(tag).join('')+'</div>':''}
 <div class="actions">${link('pr/'+p.id,'Open '+e(prLabel(p))+icon('arrow'))}</div></div></details>`).join('')}</div>`+matrix()
}
function journeySummary(){
 const left=remaining(),unread=files.filter(f=>!state.read[f.id]),outside=unread.filter(f=>!allRefs.has(f.id))
 const unresolved=findings.filter(f=>!state.decisions[f.id]||state.decisions[f.id]==='defer')
 return `<div class="j-summary"><div class="between"><b>${finished()} of ${order.length} ${order.length===1?'walkthrough':'walkthroughs'} complete</b>${left.length?link(singlePeer?'overview':'pr/'+left[0].id,'Resume '+e(prLabel(left[0]))+icon('arrow')):badge('Complete','green')}</div>
 <div class="flex">${link('files',num(unread.length,'unreviewed file'))}${outside.length?'<span class="small">including '+outside.length+' outside the scenarios</span>':''}${peer?'':link('findings',num(unresolved.length,'open or deferred finding'))}</div></div>`
}
 document.addEventListener('click',ev=>{
 const el=ev.target.closest('button')
 if(!el)return
 if(el.hasAttribute('data-full-report')){ev.preventDefault();if(window.parent!==window&&typeof window.parent.openFullReport==='function')window.parent.openFullReport();return}
 if(el.hasAttribute('data-implement')){
   const node=$('#implementation')
   node.focus({preventScroll:true});node.scrollIntoView({block:'start'})
 }
 if(el.dataset.complete){
   state.walked[el.dataset.complete]=true;save()
   const next=followingPR(el.dataset.complete)
   location.hash=next?'pr/'+next.id:'summary'
 }
 if(el.dataset.undo){delete state.walked[el.dataset.undo];save();render(true)}
})

const paths={
 logo:'M2 7 12 2l10 5-10 5z M2 12l10 5 10-5 M2 17l10 5 10-5',
 branch:'M6 3v12m0 0c0-6 12 0 12-9 M9 18a3 3 0 1 1-6 0 3 3 0 1 1 6 0M21 5a3 3 0 1 1-6 0 3 3 0 1 1 6 0',
 book:'M12 5Q7 2 2 4v15q5-2 10 1 5-3 10-1V4q-5-2-10 1v15',
 code:'m8 5-7 7 7 7m8-14 7 7-7 7',
 chat:'M21 11a9 8 0 0 1-9 8q-2 0-4-.7L3 20l1.5-4A9 8 0 1 1 21 11z',
 moon:'M21 14A9 9 0 0 1 10 3a9 9 0 1 0 11 11z',
 sun:'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4',
 menu:'M3 5h18M3 12h18M3 19h18',
 file:'M5 2h9l5 5v15H5zM14 2v6h5',
 chart:'M4 21V10m7 11V3m7 18V7',
 arrow:'M3 12h18m-7-7 7 7-7 7',
 back:'M21 12H3m7-7-7 7 7 7',
 clock:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M12 6v6l5 3',
 lock:'M5 10h14q2 0 2 2v8q0 2-2 2H5q-2 0-2-2v-8q0-2 2-2zM7 10V7a5 5 0 0 1 10 0v3',
 check:'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M7 12l3 3 7-7',
 phone:'M7 2h10q2 0 2 2v16q0 2-2 2H7q-2 0-2-2V4q0-2 2-2zM11 18h2',
 card:'M2 5h20v14H2zM2 9h20M6 15h4',
 bell:'M3 17h18l-2-4V9a7 7 0 0 0-14 0v4zM10 21h4',
 x:'M5 5l14 14M5 19 19 5'
};
const icon=k=>'<svg aria-hidden="true" viewBox="0 0 24 24" fill="'+(k==='logo'?'currentColor':'none')+'" stroke="currentColor" stroke-width="'+(k==='logo'?2.4:1.75)+'" stroke-linecap="round" stroke-linejoin="round"><path d="'+paths[k]+'"/></svg>';

Object.assign(paths,{home:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',right:'m9 6 6 6-6 6',search:'M18 10a8 8 0 1 1-16 0 8 8 0 1 1 16 0m-2 6 6 6',empty:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0',flag:'M5 22V4q4-3 8 0t8 0v11q-4 3-8 0t-8 0',note:'M5 2h14v14l-6 6H5zM13 21v-6h6M9 7h6M9 11h4',external:'M13 3h8v8M21 3 10 14m-1-9H4v15h15v-5',layers:'m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5'})
const $=s=>document.querySelector(s),data=JSON.parse($('#data').textContent),{prs=[],files=[],stories=[],findings=[]}=data
const peer=data.mode==='review'?(data.peer||{}):(data.peer||null),singlePeer=Boolean(peer&&prs.length===1),fileMap=new Map(files.map(f=>[f.id,f])),e=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c])),rich=v=>e(v).replace(/\x60([^\x60]+)\x60/g,'<code>$1</code>')
const key='review-map:journey:'+(data.mode||'self')+':'+(data.storageKey||prs.map(p=>p.sha||p.head||p.id).join('-'))
const mapFields=['ratings','fragments','read','decisions','notes','included','edits','manual','alt','walked','fileFingerprints','findingFingerprints','findingMeta','readerVerdicts','readerChapters','readerReviewed','readerHeads','readerCursor','readerItems','readerGuideFingerprints']
const state={ratings:Object.create(null),fragments:Object.create(null),read:Object.create(null),decisions:Object.create(null),notes:Object.create(null),included:Object.create(null),edits:Object.create(null),manual:Object.create(null),alt:Object.create(null),walked:Object.create(null),fileFingerprints:Object.create(null),findingFingerprints:Object.create(null),findingMeta:Object.create(null),readerVerdicts:Object.create(null),readerChapters:Object.create(null),readerReviewed:Object.create(null),readerHeads:Object.create(null),readerCursor:Object.create(null),readerItems:Object.create(null),readerGuideFingerprints:Object.create(null),staleNotes:[]}
let stateChanged=false
function storedRead(k){try{return window.localStorage.getItem(k)}catch{}try{return window.parent!==window?window.parent.localStorage.getItem(k):null}catch{return null}}
function storedWrite(k,v){try{window.localStorage.setItem(k,v);return true}catch{}try{if(window.parent!==window){window.parent.localStorage.setItem(k,v);return true}}catch{}return false}
try{
 const saved=JSON.parse(storedRead(key)||'null')||{}
 for(const field of mapFields)if(saved[field]&&typeof saved[field]==='object'&&!Array.isArray(saved[field]))for(const [k,v] of Object.entries(saved[field]))state[field][k]=v
 for(const field of ['resume','verdict','dark'])if(['string','boolean'].includes(typeof saved[field]))state[field]=saved[field]
 if(Array.isArray(saved.staleNotes))state.staleNotes=saved.staleNotes.filter(x=>x&&typeof x==='object')
}catch{}
if(typeof state.dark!=='boolean')state.dark=window.matchMedia?.('(prefers-color-scheme: dark)')?.matches||document.documentElement.dataset.theme==='dark'
const fingerprint=value=>{let a=2166136261,b=0x9e3779b9;const s=JSON.stringify(value);for(let i=0;i<s.length;i++){const c=s.charCodeAt(i);a=Math.imul(a^c,16777619);b=Math.imul(b^c,2246822519)}return (a>>>0).toString(36)+'-'+(b>>>0).toString(36)}
const rememberStale=entry=>{if(!state.staleNotes.some(x=>x.key===entry.key&&x.reason===entry.reason))state.staleNotes.push(entry);stateChanged=true}
function archiveReaderDraft(id,item,reason,meta={}){
 if(!item||!(item.added?.body||item.note||Object.values(item.text||{}).some(Boolean)||Object.values(item.recovered||{}).some(Boolean)))return
 const draft=JSON.parse(JSON.stringify(item))
 rememberStale({key:'reader:'+id+':'+fingerprint(draft),kind:'finding',findingId:id,...meta,
   edit:item.added?.body,note:item.note,readerDraft:draft,reason})
}
const currentFiles=Object.create(null),changedPRs=new Set(),fileById=new Map(files.map(f=>[f.id,f]))
files.forEach(f=>currentFiles[f.id]=fingerprint(f.diff||''))
const oldFiles=state.fileFingerprints||Object.create(null)
if(Object.keys(oldFiles).length){
 for(const [id,old] of Object.entries(oldFiles))if(!currentFiles[id]){
  if(state.read[id])delete state.read[id]
  for(const [k,text] of Object.entries(state.manual))if(k.startsWith(id+'@')){rememberStale({key:'file:'+k,kind:'line',file:id,text,reason:'file removed'});delete state.manual[k]}
  stateChanged=true
 }
 for(const f of files)if(oldFiles[f.id]&&oldFiles[f.id]!==currentFiles[f.id]){
  delete state.read[f.id];changedPRs.add(f.pr)
  for(const [k,text] of Object.entries(state.manual))if(k.startsWith(f.id+'@')){rememberStale({key:'file:'+k,kind:'line',file:f.id,path:f.path,text,reason:'file changed'});delete state.manual[k]}
  stateChanged=true
 }
}
state.fileFingerprints=currentFiles
const currentFindings=Object.create(null),currentFindingMeta=Object.create(null)
findings.forEach(f=>{currentFindings[f.id]=fingerprint([f.title,f.body,f.file,f.line,f.side,f.comment,f.recommendation,f.alternatives]);currentFindingMeta[f.id]={title:f.title||'',file:f.file||''}})
for(const id of Object.keys(state.findingFingerprints||{}))if(!currentFindings[id]||state.findingFingerprints[id]!==currentFindings[id]){
 const reader=state.readerItems[id]
 if(reader){
  archiveReaderDraft(id,reader,currentFindings[id]?'finding changed':'finding removed',state.findingMeta[id]||{})
  state.readerItems[id]={status:'open',text:{},added:null,note:''}
 }
 const note=state.notes[id],edit=state.edits[id],decision=state.decisions[id],comment=state.included[id]
 if(note||edit||decision||comment)rememberStale({key:'finding:'+id,kind:'finding',findingId:id,...(state.findingMeta[id]||{}),note,edit,decision,included:comment,reason:currentFindings[id]?'finding changed':'finding removed'})
 delete state.notes[id];delete state.edits[id];delete state.decisions[id];delete state.included[id];delete state.alt[id];stateChanged=true
}
state.findingFingerprints=currentFindings;state.findingMeta=currentFindingMeta
// Keep the legacy fingerprint unchanged. Guided copy and evidence have their
// own fingerprint so revised suggestions cannot silently retain an old choice.
const guideFingerprints=Object.create(null)
for(const f of findings){
 const current=fingerprint([f.context,f.reviewGuide,f.verificationPlan,f.evidenceMethod,f.evidenceDetail,
   f.verify,f.why,f.type,f.kind,f.level,f.when])
 guideFingerprints[f.id]=current
 if(!state.readerGuideFingerprints[f.id]&&state.readerItems[f.id])stateChanged=true
 if(state.readerGuideFingerprints[f.id]&&state.readerGuideFingerprints[f.id]!==current){
  archiveReaderDraft(f.id,state.readerItems[f.id],'finding guide changed',currentFindingMeta[f.id])
  if(state.readerItems[f.id])state.readerItems[f.id]={status:'open',text:{},added:null,note:''}
  stateChanged=true
 }
}
state.readerGuideFingerprints=guideFingerprints
if(data.v2?.reader){
 for(const p of prs){
  const head=String(p.head||p.sha||'')
  if(state.readerHeads[p.id]&&state.readerHeads[p.id]!==head)changedPRs.add(p.id)
  state.readerHeads[p.id]=head
 }
 for(const id of changedPRs){
  delete state.readerVerdicts[id]
  for(const c of data.v2.reader.chapters||[])if(c.pr===id)delete state.readerChapters[c.story]
  for(const f of findings)if(fileById.get(f.file)?.pr===id){
   delete state.readerReviewed[f.id]
   const item=state.readerItems[f.id]
   archiveReaderDraft(f.id,item,'revision changed',{title:f.title,file:f.file})
   if(item)state.readerItems[f.id]={status:'open',text:{},added:null,note:''}
  }
 }
}
changedPRs.forEach(id=>{delete state.walked[id]})
if(changedPRs.size)stateChanged=true
let timer
function toast(m){if($('#modal').open){let out=$('#modal output');if(!out){out=document.createElement('output');$('.dialogBody').append(out)}out.textContent=m;return}$('#toast').textContent=m;clearTimeout(timer);timer=setTimeout(()=>$('#toast').textContent='',2400)}
function save(){if(!storedWrite(key,JSON.stringify(state)))toast('Storage unavailable. Changes last only until reload.')}
if(stateChanged)save()
const labels=Object.fromEntries(prs.map(p=>[p.id,p.short||p.name||p.title||String(p.id)]))
const prLabel=p=>p?.name||('#'+String(p?.id||''))
const link=(route,text,cls='link',tip='')=>`<a class="${cls}" href="#${e(route)}" ${tip?'title="'+e(tip)+'"':''}>${text}</a>`
const tag=id=>{const p=prs.find(x=>x.id===id);return link(singlePeer?'overview':'pr/'+id,e(prLabel(p||{id})),'tag',p?.title||p?.name||String(id))}
const group=(list,fn)=>list.reduce((map,v)=>{const k=fn(v)||'Other';(map[k]??=[]).push(v);return map},Object.create(null))
const byPR=new Map(prs.map(p=>[p.id,p])),byGroup=group(stories,s=>s.group),prOf=x=>fileMap.get(typeof x==='string'?x:x?.file)?.pr,refs=stories.map((s,i)=>[...new Set([...(s.steps||[]).map(x=>x.file),...(s.tests||[]),...findings.filter(f=>(f.stories||[]).includes(i)).map(f=>f.file)].filter(Boolean))])
const scope=(i,p)=>refs[i].filter(id=>!p||prOf(id)===p),done=ids=>ids.length>0&&ids.every(id=>state.read[id]),checked=ids=>ids.filter(id=>state.read[id]).length
const badge=(s,c='')=>`<span class="pill ${c}">${e(s)}</span>`
const intro=(title,desc,meta='',cta='')=>`<div class="intro"><div><h1>${e(title)}</h1>${meta?' <div class="meta">'+meta+'</div>':''}</div>${cta}</div>${desc?'<p class="lead">'+rich(desc)+'</p>':''}`
const external=(url,label)=>/^https:\/\/github\.com\//.test(url)?`<a class="link" href="${e(url)}" target="_blank" rel="noopener noreferrer">${e(label)} ${icon('external')}</a>`:''
const num=(n,s)=>n+' '+s+(n===1?'':'s'),meta=(i,t)=>`<span>${icon(i)}${e(t)}</span>`
const fileButton=(id,txt,line='',side='new',cls='link')=>`<button class="${cls}" data-file="${e(id)}" data-line="${e(line)}" data-side="${e(side)}">${txt}</button>`
const ref=x=>fileButton(x.file,icon('code')+e(fileMap.get(x.file)?.path.split('/').pop())+':'+x.line,x.line,x.side)
const go=(route,label)=>link(route,e(label)+icon('arrow'),'btn primary')
const place=()=>location.hash.slice(1).split('/')
const section=(title,extra='')=>`<div class="between sectionhead"><h2>${e(title)}</h2>${extra}</div>`
const prFiles=id=>files.filter(f=>!id||f.pr===id)
const groupsIcons={}
function matrix(){
 let desktop='',mobile=''
 for(const [g,list] of Object.entries(byGroup)){
 desktop+=`<tr class="group"><td colspan="${prs.length+1}"><span>${icon(groupsIcons[g]||'layers')}${e(g)}</span></td></tr>`
 mobile+=`<div class="groupbar">${e(g)}</div>`
 for(const s of list){
 const i=stories.indexOf(s),read=done(refs[i]),title=link('story/'+i,icon(read?'check':'empty')+e(s.short),'storyname'+(read?' done':''),s.title)
 let row='',chips=''
 for(const p of prs){
 const ids=scope(i,p.id),route='intersection/'+i+'/'+p.id
 if(!ids.length){row+='<td></td>';continue}
 const anchor=s.steps.some(x=>prOf(x)===p.id)
 const tip=s.short+' · '+prLabel(p)+' '+labels[p.id]+' · '+num(ids.length,'file')+(anchor?'':' · Related tests or findings')
 row+='<td>'+link(route,done(ids)?icon('check'):'<i></i>','cell'+(anchor?'':' test'),tip)+'</td>'
 chips+=link(route,prLabel(p)+(anchor?'':' · Related'),'tag',tip)
 }
 desktop+=`<tr><td>${title}</td>${row}</tr>`
 mobile+=`<div class="line">${title}<div class="flex">${chips}</div></div>`
 }}
 return section('Scenarios by pull request',`<div class="legend"><span><i class="dot"></i>Walkthrough</span><span><i class="dot test"></i>Tests or findings only</span><span class="done">${icon('check')}Reviewed</span></div>`)+
 `<div class="box"><table class="matrix" aria-label="Scenarios by pull request"><thead><tr><th>Scenario</th>${prs.map(p=>'<th>'+link('pr/'+p.id,e(prLabel(p)),'',p.title||p.name)+'</th>').join('')}</tr></thead><tbody>${desktop}</tbody></table><div class="matrixCompact">${mobile}</div></div>
 <p class="small hint">Open a scenario for the full flow, a column heading for the pull request, or a dot for their shared changes.</p>`
}
const checkText=p=>String(p.verification||'No verification details are recorded.').replace(/ +([.,])/g,'$1')
const prTitle=p=>p.short||p.name||p.title||String(p.id)
function discussion(){
 const threads=Array.isArray(peer.discussion)?peer.discussion:[]
 return intro('PR discussion','Summaries of the original GitHub threads. Your own draft comments stay separate.',external(peer.url,'Open '+prLabel(prs[0])))+
 section('From GitHub',link('findings','Suggested comments '+icon('arrow')))+(threads.length?threads.map(x=>`<div class="issue"><b>@${e(x.author||'Unknown author')}</b><p>${e(x.body||'')}</p>${external(x.url,'Read original thread')}</div>`).join(''):'<div class="panel"><p>No discussion notes are recorded for this pull request.</p></div>')
}


const allRefs=new Set(refs.flat())
function fileRows(fs){
 return '<div class="box">'+fs.map(f=>{
 if(!f.counts){const lines=f.diff.split('\n');f.counts=['+','-'].map(c=>lines.filter(l=>l.startsWith(c)&&!l.startsWith(c.repeat(3)+' ')).length)}
 const display=prLabel(prs.find(p=>p.id===f.pr)||{id:f.pr})
 return fileButton(f.id,`<span class="${state.read[f.id]?'green':''}">${icon(state.read[f.id]?'check':'file')}</span>${singlePeer?'':badge(e(display))}<div class="stretch"><b class="mono">${e(f.path)}</b>${f.role&&f.role!==f.path?'<small>'+e(f.role)+'</small>':''}</div><span class="counts"><b class="green">+${f.counts[0]}</b><b class="red">−${f.counts[1]}</b></span>`,'','new','line')
 }).join('')+'</div>'
}
function fileGroups(fs){
 if(fs.length<=8)return fileRows(fs)
 return Object.entries(group(fs,f=>f.layer||'Other')).map(([layer,list])=>`<details class="fold"><summary>${e(layer.charAt(0).toUpperCase()+layer.slice(1))} · ${num(list.length,'file')} · ${list.filter(f=>state.read[f.id]).length} reviewed</summary>${fileRows(list)}</details>`).join('')
}
function filesPage(p){
 const fs=prFiles(p)
 const label=p?prLabel(prs.find(x=>x.id===p)||{id:p}):''
 return intro('Changed files'+(p?' in '+label:''),'Open a file to read its diff, add a line comment, or mark the file as reviewed.',meta('file',num(fs.length,'file change'))+meta('check',fs.filter(f=>state.read[f.id]).length+' reviewed'),p?link('pr/'+p,'Back to '+e(label),'btn'):'')+
 `<div class="actions"><input id="filter" type="search" aria-label="Filter files" placeholder="Filter by path or PR number…"><select aria-label="File status" id="status"><option value="">All files</option><option value="unread">Unreviewed</option><option value="read">Reviewed</option><option value="outside">Outside scenarios</option></select></div><div id="fileList">${fileResults(fs)}</div>`
}
function fileResults(fs,q='',status=''){
 const match=fs.filter(f=>(prLabel(prs.find(p=>p.id===f.pr)||{id:f.pr})+' '+f.path).toLowerCase().includes(q.toLowerCase())&&(!status||(status==='outside'?!allRefs.has(f.id):!!state.read[f.id]===(status==='read'))))
 return `<p class="small">${num(match.length,'result')}</p>`+fileRows(match)
}
function storyView(i,p){
 if(singlePeer)p=undefined
 const s=stories[i],steps=(s.steps||[]).filter(x=>!p||prOf(x)===p),tests=(s.tests||[]).filter(id=>!p||prOf(id)===p),ids=scope(i,p)
 const mine=findings.filter(f=>(f.stories||[]).includes(i)&&(!p||prOf(f)===p)),related=prs.filter(q=>scope(i,q.id).length)
 const next=stories[i+1]
 const pObj=prs.find(x=>x.id===p),pName=prLabel(pObj||{id:p})
 let html=intro(p?pName+' · '+s.short:s.title,p?'Changes in '+labels[p]+' that affect this scenario.':s.summary,meta('book',s.group)+meta('file',num(ids.length,'file'))+meta('check',checked(ids)+' reviewed'),p?link('story/'+i,'Full scenario '+icon('arrow'),'btn'):'')
 if(!singlePeer)html+=`<div class="notice"><b>${p?'Pull request':'Contributing PRs'}</b>${p?link('pr/'+p,e(pName)+' · '+e(labels[p])+icon('arrow')):related.map(q=>link('intersection/'+i+'/'+q.id,e(prLabel(q))+' · '+e(labels[q.id]),'tag')).join('')}</div>`
 if(!p)html+=section('Before and after')+`<div class="box compare"><b>Area</b><span>Before</span><span>After</span>${s.rows.map(([a,b,c])=>`<b>${e(a)}</b><span data-col="Before">${rich(b)}</span><span data-col="After">${rich(c)}</span>`).join('')}</div><p>${rich(s.why)}</p>`
 const selected=(s.examples||[]).filter(([id])=>!p||id===p).map(([id,index])=>byPR.get(id)?.examples?.[index]).filter(Boolean)
 if(selected.length)html+=exampleSet('story',selected)
 if(steps.length){
 if(steps.length>1)html+=section('How it works',badge(num(steps.length,'step')))+`<div class="flow">${steps.map((x,j)=>`<a href="#step-${j}" data-jump="step-${j}"><div class="between">${icon(/phone/i.test(x.label)?'phone':/test/i.test(x.file)?'check':'code')}<span>${e(prLabel(byPR.get(prOf(x))||{id:prOf(x)}))}</span></div><b>${e(x.label)}</b><small>${e(x.title)}</small></a>`).join(icon('arrow'))}</div>`
 html+=section('Code walkthrough')+'<div>'+steps.map((x,j)=>`<section class="step" id="step-${j}"><span class="num">${j+1}</span><div class="between"><h3>${e(x.title)}</h3>${singlePeer?'':tag(prOf(x))}</div><p>${rich(x.body)}</p>${data.v2?v2View.expectedFor(x,i):''}${snippet(x)}</section>`).join('')+'</div>'
 }
 if(tests.length)html+=section('Related tests')+fileRows(tests.map(id=>fileMap.get(id)))
 if(mine.length)html+=section(peer?'Suggested comments':'Findings',badge(mine.length))+mine.map(f=>issue(f)).join('')
 return html+`<hr><div class="between">${link(p?'pr/'+p:'overview',icon('back')+(p?'All of '+e(pName):'Overview'),'btn')}${p?go('story/'+i,'Full scenario'):next?go('story/'+(i+1),next.short||next.title):go('findings',peer?'Review comments':'Review findings')}</div>`
}


function show(title,html,narrow=false){
 const el=$('#modal')
 el.className=narrow?'narrow':''
 el.innerHTML=`<div class="dhead"><h3 id="modalName">${e(title)}</h3><button class="square" id="close" aria-label="Close dialog">${icon('x')}</button></div><div class="dialogBody">${html}</div>`
 if(!el.open)el.showModal()
 el.scrollTop=0
}
function setMenu(open){
 document.body.classList.toggle('menuOpen',open)
 $('#menu')?.setAttribute('aria-expanded',String(open))
 if(open)$('#side .active')?.focus()
}
function searchResults(q){
 const contains=s=>s.toLowerCase().includes(q.trim().toLowerCase())
 $('#results').innerHTML=stories.map((s,i)=>contains(s.title+' '+s.short)?link('story/'+i,icon('book')+e(s.title),'line'):'').join('')+
 prs.filter(p=>contains(prLabel(p)+' '+p.title+' '+prTitle(p))).map(p=>link('pr/'+p.id,icon('branch')+e(prLabel(p))+' '+e(prTitle(p)),'line')).join('')+
 findings.map((f,i)=>contains(f.title)?link('findings/'+i,icon('flag')+e(f.title),'line'):'').join('')+
 files.filter(f=>contains(prLabel(prs.find(p=>p.id===f.pr)||{id:f.pr})+' '+f.path)).slice(0,40).map(f=>fileButton(f.id,icon('file')+e(prLabel(prs.find(p=>p.id===f.pr)||{id:f.pr}))+' '+e(f.path),'','new','line')).join('')||'<p>No results</p>'
}
function searchDialog(){
 show('Search review map','<input type="search" aria-label="Search review map" id="query" placeholder="Find scenarios, pull requests, findings or files…"><div id="results"></div>',true)
 searchResults('');$('#query').focus()
}
function render(keep=false){
 if(data.v2?.reader&&place()[0]==='reader'){
   const page=readerPage(location.hash.slice(1)),content=$('#content')
   $('#side').hidden=$('#top').hidden=true
   content.className='reader-host'
   content.innerHTML=page.html
   document.title=page.name+' · '+(data.title||'Pull request review')+' · Review map'
   document.documentElement.classList.toggle('dark',!!state.dark)
   if(!keep){setMenu(false);window.scrollTo(0,0);content.focus({preventScroll:true})}
   return
 }
 const [r,a,b]=place()
 const p=prs.find(x=>x.id===a),s=stories[Number(a)]
 let name=singlePeer?'PR overview':'Overview',route='overview',html
 const pos=scrollY,open=[...document.querySelectorAll('main details')].map(d=>d.open),query=$('#filter')?.value,status=$('#status')?.value
 const set=(n,h,rt=r)=>{name=n;html=h;route=rt}
 if(r==='pr'&&p&&!singlePeer&&!state.walked[p.id]&&state.resume!==p.id){state.resume=p.id;save()}
 if(data.v2&&v2View.routes.includes(r))set(v2View.title(r),v2View.page(r))
 else if(r==='story'&&s){
 const from=byPR.get(b)
 const back=from?link(singlePeer?'overview/implementation':'pr/'+from.id+'/implementation',icon('back')+'Back to '+e(prLabel(from))+' walkthrough','link j-back'):''
 set(s.short,back+storyView(+a)+(from?'<div class="actions">'+back+'</div>':''),from?(singlePeer?'overview':'pr/'+from.id):'story/'+a)
 }
 else if(r==='intersection'&&s&&scope(+a,b).length&&prs.some(x=>x.id===b))set(s.short+' · #'+b,storyView(+a,b),'story/'+a)
 else if(r==='pr'&&p)set(prLabel(p)+' · '+prTitle(p),intentPage(p),'pr/'+a)
 else if(r==='files')set('Changed files',filesPage(p?.id))
 else if(r==='architecture'&&!singlePeer)set('Architecture',architecturePage())
 else if(r==='discussion'&&singlePeer)set('PR discussion',discussion())
 else if(r==='findings'&&findings[+a])set('Finding',intro('Review item','',link('findings',icon('back')+'All findings'))+'<br>'+issue(findings[+a]))
 else if(r==='findings')set(peer?'Suggested comments':'Findings',findingsPage()+(data.v2?v2View.unlinkedFailures():''))
 else if(r==='checks'&&data.v2)set('Verification',v2View.verification())
 else if(r==='checks')set('Verification',intro('Verification','Recorded checks and their caveats for each pull request.')+prs.map(x=>`<div class="panel"><div class="flex">${tag(x.id)}<b>${e(prTitle(x))}</b><small class="mono">${e(String(x.sha||x.head||'').slice(0,8))}</small></div><p>${rich(checkText(x))}</p></div>`).join(''))
 else if(r==='summary')set(peer?'Your review':'Review summary',summaryPage())
 else html=journeyHome()
 document.title=name+' · '+(singlePeer?peer.repo:data.repository||data.title||'Pull request review')+' · Review map'
 document.documentElement.classList.toggle('dark',!!state.dark)
 const prototype = !!data.v2 && v2View.routes.includes(route)
 const content = $('#content')
 content.className = prototype ? 'prototype' + (prs.length > 1 || route === 'release' ? ' multi' : '') : ''
 $('#side').hidden = $('#top').hidden = prototype
 if(prototype){
   content.innerHTML = (!!data.v2?.reader?'<div class="reader-return">'+readerLink('overview','Back to reader','plain')+'</div>':'')+v2View.frame(route,html)
   v2View.mounted()
 }else{
   journeySide(route,name)
   content.innerHTML='<article>'+(!!data.v2?.reader?'<div class="reader-return">'+readerLink('overview','Back to reader','plain')+'</div>':'')+(data.v2?link('glance',icon('back')+'Back to Glance'):'')+html+'</article>'
 }
 if(keep){
 document.querySelectorAll('main details').forEach((d,i)=>{if(open[i]!==undefined)d.open=open[i]})
 if($('#filter')&&query!==undefined){$('#filter').value=query;$('#status').value=status;$('#fileList').innerHTML=fileResults(prFiles(p?.id),query,status)}
 window.scrollTo(0,pos)
 }else{
 setMenu(false)
 window.scrollTo(0,0)
 $('#content').focus({preventScroll:true})
 if((r==='pr'&&b==='implementation')||(r==='overview'&&a==='implementation'))$('#implementation')?.scrollIntoView()
 const active=$('#side .active')
 if(!prototype&&active&&!$('#side').contains(document.activeElement))active.scrollIntoView({block:'nearest'})
 }
}
document.addEventListener('keydown',ev=>{
 if((ev.metaKey||ev.ctrlKey)&&ev.key.toLowerCase()==='k'){ev.preventDefault();searchDialog()}
 if(ev.key==='Escape')setMenu(false)
})
document.addEventListener('input',ev=>{
 if(ev.target.id==='query')searchResults(ev.target.value)
 if(['filter','status'].includes(ev.target.id))$('#fileList').innerHTML=fileResults(prFiles(place()[1]||undefined),$('#filter').value,$('#status').value)
})
document.addEventListener('click',ev=>{
 const el=ev.target.closest('a,button,#veil')
 if(!el)return
 if(el.dataset.jump&&el.dataset.jump.startsWith('step-')){ev.preventDefault();document.getElementById(el.dataset.jump)?.scrollIntoView();return}
 if(el.matches('a[href^="#"]')){
 if($('#modal').open)$('#modal').close()
 setMenu(false)
 if(el.classList.contains('skip')){ev.preventDefault();$('#content').focus();return}
 if(el.hash===location.hash){ev.preventDefault();render()}
 }
 if(el.id==='menu'||el.id==='veil')setMenu(!document.body.classList.contains('menuOpen'))
 if(el.id==='close')$('#modal').close()
 if(el.id==='theme'){state.dark=!state.dark;save();try{window.parent.postMessage({type:'review-map:theme',dark:state.dark},'*')}catch{};render(true)}
 if(el.id==='search')searchDialog()
 if(el.dataset.file)openFile(el.dataset.file,Number(el.dataset.line)||undefined,el.dataset.side)
})
function highlight(ev){
 const col=ev.target.closest('.matrix td,.matrix th')
 if(!col)return
 document.querySelectorAll('.matrix .highlight').forEach(x=>x.classList.remove('highlight'))
 if(col.cellIndex&&ev.type!=='mouseout'&&ev.type!=='focusout')document.querySelectorAll('.matrix tr:not(.group) > :nth-child('+(col.cellIndex+1)+')').forEach(x=>x.classList.add('highlight'))
}
for(const type of ['mouseover','mouseout','focusin','focusout'])document.addEventListener(type,highlight)
addEventListener('hashchange',()=>render())
addEventListener('message',ev=>{if(ev.source===window.parent&&ev.data?.type==='review-map:theme'&&typeof ev.data.dark==='boolean'){state.dark=ev.data.dark;save();render(true)}})

if(!location.hash){
 const first=data.v2?.reader?'#reader':data.v2?'#glance':prs.length===1&&data.mode!=='review'?'#pr/'+encodeURIComponent(prs[0].id):'#overview'
 try{history.replaceState(null,'',first)}catch{location.hash=first}
}

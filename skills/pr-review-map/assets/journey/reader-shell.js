/* Guided reader. Legacy routes and their state remain available in the same workspace. */
const readerEnabled=!!data.v2?.reader
const readerState=state
const readerGroups=(()=>{
 const groups=new Map()
 for(const c of data.v2?.reader?.chapters||[]){
   const p=byPR.get(c.pr), id=p?.id||''
   if(!groups.has(id))groups.set(id,{id,name:p?.short||p?.name||'Across pull requests',stories:[]})
   groups.get(id).stories.push(c.story)
 }
 return [...groups.values()]
})()
function readerIcon(name,size=18){
 const aliases={overview:'home',read:'book',review:'code',decision:'check',pr:'branch',full:'file',go:'arrow',back:'back',next:'right',down:'right',file:'file',check:'check',alert:'flag',flag:'flag',copy:'file',download:'arrow'}
 return icon(aliases[name]||'file').replace('<svg ','<svg width="'+size+'" height="'+size+'" ')
}
function readerRoute(route){
 const [kind,id]=String(route).split('/')
 return 'reader'+(kind==='overview'?'':'/'+(kind==='read'?'story':kind)+(id===undefined?'':'/'+encodeURIComponent(id)))
}
function readerLink(route,label,cls='primary'){return link(readerRoute(route),e(label),cls)}
function readerOpen(route,label){return link(route,e(label)+' '+icon('external'),'plain')}
function readerDiff(anchor,label='Show implementation'){
 if(!anchor||!fileMap.has(anchor.file||anchor.ref))return ''
 const step={...anchor,file:anchor.file||anchor.ref}
 return '<details class="reader-implementation"><summary>'+icon('code')+' '+e(label)+'</summary>'+snippet(step)+
   fileButton(step.file,'Open full diff '+icon('arrow'),step.line,step.side)+'</details>'
}
const readerVerdicts=()=>state.readerVerdicts||(state.readerVerdicts=Object.create(null))
const readerFindingPr=f=>fileMap.get(f.file)?.pr
const readerDone=f=>peer?!!(state.readerReviewed[f.id]||state.included[f.id]):!!state.decisions[f.id]
function readerHeader(route){
 const resume=state.readerCursor.story??data.v2.reader.chapters[0]?.story??0
 const nav=[['overview','Overview'],['read','Understand'],['review','Review'],['decision','Decision']]
 return '<header class="rm-bar"><div class="rm-brand">'+icon('logo')+'<b>Review map</b><span>'+e(data.repository||'Pull request review')+'</span></div>'+
 '<nav class="rm-nav" aria-label="Review stages">'+nav.map(([key,label])=>'<a '+(route===key?'aria-current="page"':'')+' href="#'+readerRoute(key==='read'?'read/'+resume:key)+'">'+readerIcon(key)+e(label)+'</a>').join('')+'</nav>'+
 '<button type="button" class="plain" data-full-report>'+icon('file')+' Full report</button></header>'
}
const readerPROrder=()=>[...new Set([...readerGroups.map(g=>g.id),...prs.map(p=>p.id)])].map(id=>byPR.get(id)).filter(Boolean)
function readerChoiceLabel(f,choice){
 return ({accept:f.kind==='Risk'?'Request a fix':'Accept recommendation',alternative:'Use alternative',question:'Ask a question',defer:'Follow up later',dismiss:'Dismiss',risk:'Accept risk'})[choice]||choice||'Note'
}
function readerFindingOrder(){
 const rank=f=>f.kind==='Risk'?({High:0,Medium:1,Low:2}[f.level]??3):4
 return readerPROrder().flatMap(p=>findings.map((item,i)=>({item,i})).filter(({item})=>readerFindingPr(item)===p.id)
   .sort((a,b)=>rank(a.item)-rank(b.item)||a.i-b.i))
}
function readerReview(index){
 const f=findings[index], list=readerFindingOrder(), selected=f?index:(list.find(({item})=>!readerDone(item))?.i??0), item=findings[selected]
 if(!item)return '<div class="rm-page"><h1>Review findings</h1><p>No findings recorded.</p>'+readerLink('decision','Review decisions')+'</div>'
 const p=byPR.get(readerFindingPr(item)), related=checksForFinding(item)
 const groupIds=[...new Set([...readerGroups.map(g=>g.id),...prs.map(p=>p.id)])].filter(Boolean)
 const rail='<aside class="rm-rail"><details class="contents" open><summary>Findings · '+findings.filter(readerDone).length+' of '+findings.length+' reviewed</summary>'+
 groupIds.map(id=>{const pr=byPR.get(id);return '<details class="rail-group" '+(id===p?.id?'open':'')+'><summary>'+e(prLabel(pr))+' · '+e(pr?.short||pr?.title)+'</summary>'+list.filter(({item})=>readerFindingPr(item)===id).map(({item:f,i})=>link('reader/review/'+i,(readerDone(f)?icon('check'):'')+e(f.title),i===selected?'active':'')).join('')+'</details>'}).join('')+'</details></aside>'
 const decisions=peer?'<label><input type="checkbox" data-reader-include="'+selected+'" '+(state.included[item.id]?'checked':'')+'> Include comment in local draft</label><textarea data-reader-edit="'+selected+'" aria-label="Suggested comment">'+e(state.edits[item.id]??item.comment??'')+'</textarea><button type="button" data-reader-reviewed="'+selected+'" aria-pressed="'+!!state.readerReviewed[item.id]+'">Mark reviewed</button>':
 '<div class="rm-choices">'+[['accept',item.kind==='Risk'?'Request a fix':'Accept recommendation'],['question','Ask a question'],['defer','Follow up later'],['dismiss','Dismiss']].filter(([v])=>v!=='accept'||item.recommendation).map(([v,label])=>'<button type="button" data-reader-choice="'+v+'" data-index="'+selected+'" aria-pressed="'+(state.decisions[item.id]===v)+'">'+e(label)+'</button>').join('')+'</div>'+
 (item.alternatives?.length?'<details class="reader-other-options" '+(state.decisions[item.id]==='alternative'?'open':'')+'><summary>Other options</summary><button type="button" data-reader-choice="alternative" data-index="'+selected+'" aria-pressed="'+(state.decisions[item.id]==='alternative')+'">Use alternative</button>'+
 (state.decisions[item.id]==='alternative'?'<label>Alternative <select data-reader-alt="'+selected+'">'+item.alternatives.map((a,i)=>'<option value="'+i+'" '+(i===(state.alt[item.id]||0)?'selected':'')+'>'+e(a.action)+'</option>').join('')+'</select></label>':'')+'</details>':'')+
 '<textarea data-reader-note="'+selected+'" aria-label="Review note" placeholder="Add a local note…">'+e(state.notes[item.id]||'')+'</textarea>'
 const position=list.findIndex(({i})=>i===selected)
 const next=list.slice(position+1).concat(list.slice(0,position)).find(({item:f})=>!readerDone(f))
 return '<div class="rm-reading">'+rail+'<article class="story review rm-article"><div class="eyebrow">'+e(prLabel(p))+' · '+e(item.when||item.kind)+' <span class="severity '+e(item.level||'')+'">'+e(item.level||item.kind)+'</span></div><h1>'+rich(item.title)+'</h1>'+
 (item.context?'<p class="lead">'+rich(item.context)+'</p>':'')+
 (item.examples?.[0]?'<section class="sample"><h2>Example</h2><p>'+rich(item.examples[0].input)+'</p></section>':'')+
 '<section class="logic"><h2>Why it matters</h2><p>'+rich(item.body)+'</p></section>'+
 '<section class="proof"><h2>Evidence and verification</h2><h3>'+e(item.evidenceMethod||'Method unknown')+'</h3>'+
 (item.evidenceDetail?'<p>'+rich(item.evidenceDetail)+'</p>':'')+
 related.map(c=>'<p><b>Expected</b> '+rich(c.expected||c.rule)+'</p><p>'+rich(c.evidence)+'</p>').join('')+
 '<p><b>How to verify</b> '+rich(related.find(c=>c.next)?.next||item.verify)+'</p>'+readerDiff(item,'Inspect code')+'</section>'+
 '<section class="recommend"><h2>Recommendation</h2><p>'+rich(item.recommendation||'Insufficient evidence for a recommendation.')+'</p><p>'+rich(item.why)+'</p></section>'+
 '<section class="action"><h2>Your review</h2><p>Local draft · '+e(prLabel(p))+'</p>'+decisions+'</section>'+
 '<div class="end">'+(item.stories?.length?readerLink('read/'+item.stories[0],'Read the story','plain'):'')+
 (next?readerLink('review/'+next.i,'Next finding'):readerLink('decision','Review decisions'))+'</div>'+
 '<footer>'+readerOpen('findings/'+selected,'Original finding')+readerOpen('review','Hunk review')+readerOpen('findings','All findings')+readerOpen('checks','Verification')+'</footer></article></div>'
}
function checksForFinding(f){return (data.v2?.checks||[]).filter(c=>c.findingId===f.id&&c.status==='failed')}
function readerMarkdown(){
 const lines=['# '+(data.title||'Pull request review')+' — Local review draft']
 for(const p of readerPROrder()){
   lines.push('','## '+prLabel(p)+' · '+(p.short||p.title))
   if(readerVerdicts()[p.id])lines.push('Verdict · '+readerVerdicts()[p.id])
   for(const f of findings.filter(f=>readerFindingPr(f)===p.id)){
     if(peer){
       const text=state.edits[f.id]??f.comment??''
       if(state.included[f.id]&&text.trim())lines.push('','### '+f.title,f.file+':'+f.line+' ('+(f.side||'new')+')','',text)
     }else{
       const choice=state.decisions[f.id],note=state.notes[f.id]
       if(!choice&&!note?.trim())continue
       const chosen=chosenAction(f)
       lines.push('','### '+f.title,f.file+':'+f.line+' ('+(f.side||'new')+')','Decision · '+readerChoiceLabel(f,choice))
       if(f.context)lines.push('Context · '+f.context)
       if(f.body)lines.push('Impact · '+f.body)
       if(chosen)lines.push('Action · '+chosen.action,'Verify · '+(chosen.verify||f.verify))
       if(note?.trim())lines.push('Note · '+note)
     }
   }
   for(const [key,text] of Object.entries(state.manual)){
     const [file,side,line]=splitNote(key)
     if(fileMap.get(file)?.pr===p.id&&text.trim())lines.push('','Line note · '+file+':'+line+' ('+side+')',text)
   }
 }
 return lines.join('\n')
}
function readerDecision(){
 const options=['Approve','Comment','Request changes']
 return '<div class="rm-page rm-decision"><div class="eyebrow">Local draft</div><h1>Review decisions</h1><p>Choose a verdict for each pull request. Nothing is posted to GitHub.</p>'+
 readerPROrder().map(p=>{
   const list=readerFindingOrder().map(({item:f,i})=>({f,i})).filter(({f})=>readerFindingPr(f)===p.id)
   return '<section class="action"><h2>'+e(prLabel(p))+' · '+e(p.short||p.title)+'</h2><p>'+list.filter(({f})=>readerDone(f)).length+' of '+list.length+' findings reviewed</p>'+
   '<div class="rm-choices">'+options.map(v=>'<button type="button" data-reader-verdict="'+v+'" data-pr="'+e(p.id)+'" aria-pressed="'+(readerVerdicts()[p.id]===v)+'">'+v+'</button>').join('')+'</div>'+
   '<details><summary>Findings and notes</summary>'+list.map(({f,i})=>'<p>'+readerLink('review/'+i,f.title,'plain')+' · '+e(state.decisions[f.id]||((peer&&state.included[f.id])?'Included':'Open'))+'</p>').join('')+'</details></section>'
 }).join('')+
 '<section class="proof"><h2>Markdown draft</h2><textarea id="reader-draft" aria-label="Local review draft">'+e(readerMarkdown())+'</textarea><div class="rm-choices"><button type="button" data-reader-copy>Copy draft</button><button type="button" data-reader-download>Download Markdown</button></div></section>'+
 readerOpen('review','Hunk review')+' '+readerOpen('checks','Verification')+'</div>'
}
function readerPage(route){
 const [_,section,arg]=route.split('/'), i=Number(arg)
 const validStory=section==='story'&&stories[i]&&data.v2.reader.chapters.some(c=>c.story===i)
 const validReview=section==='review'&&findings[i]
 const page=validStory?'read':section==='review'?'review':section==='decision'?'decision':'overview'
 if(validStory){state.readerCursor.story=i;save()}
 const body=validStory?readerStory(i):page==='review'?readerReview(validReview?i:undefined):page==='decision'?readerDecision():readerOverview()
 return {name:page==='read'?stories[i].title:page==='review'?'Review findings':page==='decision'?'Review decisions':'Overview',
 html:'<div class="rm-reader">'+readerHeader(page)+'<div class="rm-page">'+body+'</div></div>'}
}
document.addEventListener('click',ev=>{
 const el=ev.target.closest('[data-reader-choice],[data-reader-verdict],[data-reader-copy],[data-reader-download],[data-reader-read],[data-reader-reviewed]')
 if(!el)return
 if(el.hasAttribute('data-reader-read')){
   state.readerChapters[el.dataset.readerRead]=true;save();return
 }else if(el.hasAttribute('data-reader-reviewed')){
   const f=findings[+el.dataset.readerReviewed];state.readerReviewed[f.id]=!state.readerReviewed[f.id];save();render(true)
 }else if(el.hasAttribute('data-reader-choice')){
   const f=findings[Number(el.dataset.index)],v=el.dataset.readerChoice
   if(state.decisions[f.id]===v)delete state.decisions[f.id];else state.decisions[f.id]=v
   save();render(true)
 }else if(el.hasAttribute('data-reader-verdict')){
   const m=readerVerdicts(),id=el.dataset.pr,v=el.dataset.readerVerdict
   if(m[id]===v)delete m[id];else m[id]=v
   save();render(true)
 }else if(el.hasAttribute('data-reader-copy')){
   const text=$('#reader-draft').value
   navigator.clipboard?.writeText(text).then(()=>toast('Draft copied')).catch(()=>{$('#reader-draft').select();toast('Copy the selected draft')})
   if(!navigator.clipboard){$('#reader-draft').select();toast('Copy the selected draft')}
 }else{
   const url=URL.createObjectURL(new Blob([$('#reader-draft').value],{type:'text/markdown'})),a=document.createElement('a')
   a.href=url;a.download='review-draft.md';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)
 }
})
document.addEventListener('input',ev=>{
 const el=ev.target,d=el.dataset
 if(d.readerNote!==undefined)state.notes[findings[+d.readerNote].id]=el.value
 else if(d.readerEdit!==undefined)state.edits[findings[+d.readerEdit].id]=el.value
 else return
 save()
})
document.addEventListener('change',ev=>{
 const el=ev.target,d=el.dataset
 if(d.readerInclude!==undefined)state.included[findings[+d.readerInclude].id]=el.checked
 else if(d.readerAlt!==undefined)state.alt[findings[+d.readerAlt].id]=Number(el.value)
 else return
 save()
})

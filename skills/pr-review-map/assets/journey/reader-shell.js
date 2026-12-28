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
 const aliases={overview:'home',read:'book',review:'code',decision:'check',pr:'branch',full:'file',go:'arrow',back:'back',next:'right',down:'right',file:'file',check:'check',alert:'flag',flag:'flag',copy:'file',download:'arrow',question:'chat',edit:'code',clock:'clock',x:'x'}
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
const readerDone=f=>readerItem(f).status!=='open'
function readerHeader(route){
 const resume=state.readerCursor.story??data.v2.reader.chapters[0]?.story??0
 const nav=[['overview','Overview','overview'],['read','Understand','read/'+resume],
   ['review','Findings',state.readerCursor.finding===undefined?'review':'review/'+state.readerCursor.finding],['decision','My review','decision']]
 const count=readerReviewCount()
 return '<header class="rm-bar"><div class="rm-brand">'+icon('logo')+'<b>Review map</b><span>'+e(data.repository||'Pull request review')+'</span></div>'+
 '<nav class="rm-nav" aria-label="Review stages">'+nav.map(([key,label,target])=>'<a '+(route===key?'aria-current="page"':'')+' href="#'+readerRoute(target)+'" aria-label="'+e(key==='decision'?label+', '+count+' comments added':label)+'">'+readerIcon(key)+e(label)+
 (key==='decision'?'<span class="reader-nav-count" aria-hidden="true">'+count+'</span>':'')+'</a>').join('')+'</nav>'+
 '<button type="button" class="plain" data-full-report>'+icon('file')+' Full report</button></header>'
}
const readerPROrder=()=>[...new Set([...readerGroups.map(g=>g.id),...prs.map(p=>p.id)])].map(id=>byPR.get(id)).filter(Boolean)
function readerPage(route){
 const [_,section,arg]=route.split('/'), i=Number(arg)
 const validStory=section==='story'&&stories[i]&&data.v2.reader.chapters.some(c=>c.story===i)
 const validReview=section==='review'&&findings[i]
 const page=validStory?'read':section==='review'?'review':section==='decision'?'decision':'overview'
 if(validStory){state.readerCursor.story=i;save()}
 if(validReview){state.readerCursor.finding=i;save()}
 const body=validStory?readerStory(i):page==='review'?readerReview(validReview?i:undefined):page==='decision'?readerDecision():readerOverview()
 return {name:page==='read'?stories[i].title:page==='review'?'Review findings':page==='decision'?'Review decisions':'Overview',
 html:'<div class="rm-reader">'+readerHeader(page)+'<div class="rm-page">'+body+'</div></div>'}
}
document.addEventListener('click',ev=>{
 const el=ev.target.closest('[data-reader-read]')
 if(el){state.readerChapters[el.dataset.readerRead]=true;save()}
})

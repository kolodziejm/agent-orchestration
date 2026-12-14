
/* Examples are illustrative reading aids. Keep them out of review state and exports. */
function exampleSet(kind, cases, issueKind){
  if(!cases?.length)return ''
  const change=kind!=='finding'
  function renderCase(item){
    const labels=change?['Before','After']:issueKind==='Risk'?['What could happen','What to check']:['What happens','Why it matters']
    const first=change?item.before:item.result
    const second=change?item.after:item.takeaway
    return `<div class="example-case">
      <div class="example-top">
        <div class="example-heading"><span class="example-label">Example</span><strong>${rich(item.title)}</strong></div>
        <p>${rich(item.input)}</p>
      </div>
      <div class="example-pair">
        <div><div class="example-field">${labels[0]}</div><p>${rich(first)}</p></div>
        <div><div class="example-field">${labels[1]}</div><p>${rich(second)}</p></div>
      </div>
    </div>`
  }
  const extra=cases.slice(1)
  const prompt=extra.length===1?'Another example · '+extra[0].title:'See '+extra.length+' more examples'
  return `<div class="example-set" data-example-kind="${kind}">
    ${renderCase(cases[0])}
    ${extra.length?`<details class="example-more"><summary>${icon('right')}<span>${rich(prompt)}</span></summary>${extra.map(renderCase).join('')}</details>`:''}
  </div>`
}

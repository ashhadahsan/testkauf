// What a page says, as plain facts: words, prices with the words next to them, ticks, the quantity, an open
// question. It only looks. It knows no shop and judges nothing. measure.py does that.
() => {
  const MONEY = /(?:€|EUR)\s*(-?\d+(?:[.,]\d{3})*(?:[.,]\d{1,2})?)(?!\d)|(-?\d+(?:[.,]\d{3})*(?:[.,]\d{1,2})?)\s*(?:€|EUR)/g
  const tidy = t => t.replace(/\s+/g, ' ').trim()
  const visible = el => el.checkVisibility({ visibilityProperty: true, opacityProperty: true })
  const own = el => [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim())
  const all = [...document.body.querySelectorAll('*:not(script, style, noscript)')].filter(visible)
  const number = t => { // 1.234,50 and 1,234.50 are the same amount
    const [, whole, cents] = t.match(/^(.*?)(?:[.,](\d{1,2}))?$/)
    return +`${whole.replace(/[.,]/g, '')}.${cents ?? 0}`
  }
  const name = input => tidy(input.labels?.[0]?.textContent || input.ariaLabel || '')
  const texts = all.filter(el => own(el) && !own(el.parentElement))

  const prices = texts.flatMap(el => [...tidy(el.textContent).matchAll(MONEY)].map(m => {
    let row = el // go up until there are words next to the amount
    while (row !== document.body && !/\p{L}{2}/u.test(row.textContent.replace(/EUR/g, ''))) row = row.parentElement
    return { amount: number(m[1] ?? m[2]), line: tidy(row.innerText).slice(0, 200), size: parseFloat(getComputedStyle(el).fontSize) }
  }))

  const amounts = all.filter(el => el.matches('input[type=number], [role=spinbutton], output') || (el.matches('select') && /quantity|qty|menge|anzahl/i.test(name(el) + el.name)))
  const box = all.filter(el => el.matches('dialog, [role=dialog], [role=alertdialog], [aria-modal=true]')).at(-1)
  return {
    address: location.href,
    lines: texts.map(el => tidy(el.innerText)),
    prices,
    ticks: all.filter(el => el.matches('input[type=checkbox], input[type=radio], [role=checkbox], [role=switch], [role=radio]'))
      .map(el => ({ name: name(el) || tidy(el.textContent), on: el.checked ?? el.ariaChecked === 'true' })),
    quantity: amounts.length ? parseInt(amounts[0].value ?? amounts[0].textContent) || null : null,
    question: box ? { title: tidy(box.querySelector('h1, h2, h3, [role=heading]')?.innerText ?? ''), buttons: [...box.querySelectorAll('button, [role=button], a')].filter(visible).map(b => tidy(b.innerText)) } : null,
  }
}

// What a page says, as plain facts: words, prices with the words next to them, ticks, the quantity, an open
// question, and how each line looks. It only looks. It knows no shop and judges nothing: walk/measure.py does that for
// the AI shoppers, and facts.js for the browser extension.
(() => {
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

  // Where things are that are more than one line of text: a row with a price, a tick box, the quantity.
  const places = []
  const place = (words, el) => {
    const b = el.getBoundingClientRect()
    places.push({ words, box: [b.x + scrollX, b.y + scrollY, b.width, b.height].map(Math.round) })
  }
  const prices = texts.flatMap(el => [...tidy(el.textContent).matchAll(MONEY)].map(m => {
    let row = el // go up until there are words next to the amount
    while (row !== document.body && !/\p{L}{2}/u.test(row.textContent.replace(/EUR/g, ''))) row = row.parentElement
    const line = tidy(row.innerText).slice(0, 200)
    place(line, row)
    return { amount: number(m[1] ?? m[2]), line, size: parseFloat(getComputedStyle(el).fontSize) }
  }))

  // Contrast as in the accessibility rules: 1 is invisible, 21 is black on white. 4.5 is the least for normal text.
  const paint = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true })
  const rgba = color => {
    paint.clearRect(0, 0, 1, 1)
    paint.fillStyle = color
    paint.fillRect(0, 0, 1, 1)
    return [...paint.getImageData(0, 0, 1, 1).data]
  }
  const mix = (top, alpha, under) => under.map((u, i) => top[i] * alpha + u * (1 - alpha))
  const light = rgb => rgb.map(v => (v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4).reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0)
  const contrast = el => {
    const layers = []
    let opacity = 1, solid = false
    for (let at = el; at; at = at.parentElement) {
      const style = getComputedStyle(at)
      if (!solid) {
        if (style.backgroundImage !== 'none') return null
        layers.push(rgba(style.backgroundColor))
        solid = layers.at(-1)[3] === 255
      }
      opacity *= style.opacity
    }
    const back = layers.reverse().reduce((under, c) => mix(c, c[3] / 255, under), [255, 255, 255])
    const ink = rgba(getComputedStyle(el).color)
    const [a, b] = [light(mix(ink, ink[3] / 255 * opacity, back)), light(back)].sort((x, y) => y - x)
    return Math.round((a + 0.05) / (b + 0.05) * 10) / 10
  }
  const look = el => {
    const button = el.closest('button, [role=button], input, summary'), link = el.closest('a, [role=link]')
    const box = (button ?? link ?? el).getBoundingClientRect()
    return {
      size: parseFloat(getComputedStyle(el).fontSize), contrast: contrast(el), kind: button ? 'button' : link ? 'link' : '',
      box: [box.x + scrollX, box.y + scrollY, box.width, box.height].map(Math.round),
    }
  }
  // "inside": links in the middle of a sentence. They are easy to miss, for people and for this code.
  const looks = texts.map(el => ({
    ...look(el),
    inside: [...el.querySelectorAll('a, button, [role=button], [role=link]')].filter(visible).map(a => ({ words: tidy(a.innerText), ...look(a) })),
  }))

  const amounts = all.filter(el => el.matches('input[type=number], [role=spinbutton], output') || (el.matches('select') && /quantity|qty|menge|anzahl/i.test(name(el) + el.name)))
  const quantity = amounts.length ? parseInt(amounts[0].value ?? amounts[0].textContent) || null : null
  if (quantity) place(`Quantity ${quantity}`, amounts[0].parentElement)
  // Many shops hide the real box and draw a nicer one. Then the words next to it can still be seen.
  const boxes = [...document.body.querySelectorAll('input[type=checkbox], input[type=radio], [role=checkbox], [role=switch], [role=radio]')]
    .filter(el => visible(el) || [...el.labels ?? []].some(visible))
  for (const el of boxes) place(name(el) || tidy(el.textContent), el.labels?.[0] ?? el)
  const box = all.filter(el => el.matches('dialog, [role=dialog], [role=alertdialog], [aria-modal=true]')).at(-1)
  const heading = all.find(el => el.matches('h1') && !box?.contains(el)) // a question lies over the page, it is not the page
  return {
    address: location.href,
    name: tidy(heading?.innerText ?? '') || document.title,
    lines: texts.map(el => tidy(el.innerText)),
    looks,
    prices,
    places,
    view: [scrollX, scrollY, innerWidth, innerHeight].map(Math.round), // the part of the page that is in the picture
    ticks: boxes.map(el => ({ name: name(el) || tidy(el.textContent), on: el.checked ?? el.ariaChecked === 'true', ...(el.matches('[type=radio], [role=radio]') && { oneOf: true }) })),
    quantity,
    question: box ? { title: tidy(box.querySelector('h1, h2, h3, [role=heading]')?.innerText ?? ''), buttons: [...box.querySelectorAll('button, [role=button], a')].filter(visible).map(b => tidy(b.innerText)) } : null,
  }
})()

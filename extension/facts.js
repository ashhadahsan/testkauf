// What a customer should know, from the pages they saw. Only numbers that anybody can check again on the page.
// If they do not add up, it says nothing: a wrong warning is worse than a missed trick.
//
// pages: what page.js read, oldest first, each with "step", the number of clicks before it. clicks: the words you clicked.
// Back comes a list of { step, words, says, sure }. words are the shop's own words.
const facts = (pages, clicks) => {
  const MONEY = /(?:€|EUR)\s*-?\d[\d.,]*|-?\d[\d.,]*\s*(?:€|EUR)/gi
  const NO = /\b(no|not|without|don.t|nein|nicht|ohne|kein\w*)\b/i
  const isTotal = line => /total|summe|gesamt|zu zahlen|\bsum\b/i.test(line) && !/sub.?total|zwischen|teil/i.test(line)
  const isPart = line => /sub.?total|summe|warenwert|netto|\bnet\b|mwst|ust\b|steuer|\bvat\b|\btax/i.test(line) // it only says again what is in the total
  const bare = line => line.toLowerCase().replace(MONEY, ' ').replace(/\b\d+\s*[x×]/g, ' ').replace(/[^\p{L}\d]+/gu, ' ').trim()
  const same = (a, b) => a.length > 3 && b.length > 3 && (a.includes(b) || b.includes(a))
  const long = line => bare(line).split(' ').filter(w => w.length > 3)
  const near = (a, b) => Math.abs(a - b) < 0.005
  const sum = list => list.reduce((a, b) => a + b, 0)
  const euro = n => `€${n.toFixed(2)}`
  const total = page => Math.max(...page.prices.filter(p => isTotal(p.line)).map(p => p.amount)) // -Infinity without one

  const found = [], ticked = new Set(), added = new Set()
  pages.forEach((page, i) => {
    const before = pages.slice(0, i), done = clicks.slice(0, page.step), first = i === 0
    const isProduct = line => before.some(p => [p.name, ...p.prices.map(x => x.line)].some(x => same(bare(line), bare(x))))
    const tell = (words, says, sure = true) => found.push({ step: page.step, words, says, sure })

    // 1. Something that costs money is ticked, and you did not do it. One of a group is always on, so that is no extra.
    const extras = page.ticks.filter(t => t.on && !t.oneOf && page.prices.some(p => p.amount > 0 && !isTotal(p.line) && same(bare(p.line), bare(t.name))))
    for (const { name } of extras) {
      if (ticked.has(name) || isProduct(name) || done.some(c => c === name || same(bare(c), bare(name)))) continue
      ticked.add(name)
      first ? tell(name, 'is ticked. Was that you?', false) : tell(name, 'was already ticked.')
    }

    // 2. More than one piece, in the first field for it that you see. In a later one it can be your own number.
    if (page.quantity > 1 && total(page) < 0 && !before.some(p => p.quantity))
      first ? tell(page.name, `The quantity is ${page.quantity}. Was that you?`, false) : tell(page.name, `${page.quantity} pieces were already chosen.`)

    // 3. The bill has a line that you have not seen and not chosen, and without it the total is a number you know.
    const last = before.findLast(p => total(p) > 0), seen = before.flatMap(p => p.prices.map(x => x.amount))
    if (first || total(page) < 0) return
    const chosen = done.filter(c => !NO.test(c)).flatMap(long)
    const rows = page.prices.filter((p, n, all) => p.amount > 0 && !isTotal(p.line) && !isPart(p.line) && all.findIndex(q => q.line === p.line && q.amount === p.amount) === n)
    const pieces = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
    const isKnown = p => seen.some(a => a > 0 && pieces.some(n => near(a * n, p.amount))) || isProduct(p.line) || long(p.line).some(w => chosen.includes(w))
    const fresh = rows.filter(p => !isKnown(p) && bare(p.line)).slice(0, 8) // ponytail: tries all 255 groups, so not more than 8 lines
    const mine = rows.filter(isKnown).map(p => p.amount), parts = page.prices.filter(p => isPart(p.line)).map(p => p.amount)
    const known = [...mine, sum(mine), ...parts, ...(last ? [total(last)] : [])]
    const groups = [...Array(2 ** fresh.length).keys()].slice(1).map(g => fresh.filter((_, n) => g >> n & 1)).sort((a, b) => a.length - b.length)
    const group = groups.find(g => known.some(k => near(total(page) - sum(g.map(p => p.amount)), k))) ?? []
    for (const p of group) {
      const words = p.line.replace(MONEY, '').trim()
      if (added.has(words) || extras.some(t => same(bare(t.name), bare(p.line)))) continue
      added.add(words)
      tell(words, `${euro(p.amount)} was added on this page.`)
    }
  })
  return found
}

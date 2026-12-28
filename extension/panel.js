// The receipt. It lives only in this panel: no storage, no account, no server.
const tab = Number(new URLSearchParams(location.search).get('tab'))
const $ = id => document.getElementById(id)
const el = (tag, name, ...inside) => { const e = document.createElement(tag); e.className = name; e.append(...inside); return e }
const clicks = n => `${n} click${n === 1 ? '' : 's'}`

let words, pages, parts, away, timers = []
const reset = () => { words = []; pages = []; parts = [{ task: 'Buying', from: 0 }]; away = false; document.querySelector('[value=Buying]').checked = true }

// ---------------------------------------------------------------- reading the page

function keep({ address, name, prices, ticks, quantity }) {
  // the page answers in the order in which things happened there, so a click that came after this reading is not counted yet
  const page = { address, name, prices, ticks, quantity, step: words.length }, last = pages.at(-1)
  const again = last && last.step === page.step && last.address === address && last.name === name
  again ? pages.splice(-1, 1, page) : pages.push(page)
}

async function look(final) {
  try {
    const [{ result }] = await chrome.scripting.executeScript({ target: { tabId: tab }, files: ['page.js'] })
    keep(result)
    away = false
  } catch { away ||= final } // a page that is just loading cannot be read. If that stays so, it is another website
  show()
}

// ponytail: three looks after each click instead of watching every change. A shop that needs over 3.5 seconds is read at the next click
const lookSoon = () => { timers.forEach(clearTimeout); timers = [300, 1200, 3500].map((ms, i) => setTimeout(look, ms, i === 2)) }

const listen = () => chrome.scripting.executeScript({ target: { tabId: tab }, files: ['watch.js'] }).catch(() => {})

chrome.runtime.onMessage.addListener((message, sender) => {
  if (message.go === tab) { listen(); lookSoon() }
  if (sender.tab?.id !== tab) return
  if (message.press) look()
  if (typeof message.click !== 'string') return
  words.push(message.click)
  show()
  lookSoon()
})
chrome.tabs.onUpdated.addListener((id, { status }) => { if (id === tab && status) { listen(); lookSoon() } })

// ---------------------------------------------------------------- printing

function print(part, to, found) {
  const lines = []
  for (let step = part.from; step <= to; step++) {
    if (step > part.from) lines.push(el('p', 'line', el('span', '', words[step - 1]), el('span', '', '1')))
    for (const f of found) if (f.step === step && !(step === part.from && part.from > 0)) lines.push(el('p', f.sure ? 'tag pink' : 'tag', el('b', '', f.words), ' ', f.says))
  }
  return lines
}

function show() {
  const part = parts.at(-1), count = words.length - part.from, found = facts(pages, words)
  const joined = parts.findLastIndex(p => p.task === 'Joining'), took = joined >= 0 && joined < parts.length - 1 && parts[joined + 1].from - parts[joined].from
  const lines = print(part, words.length, found)
  if (pages.length) $('where').textContent = new URL(pages.at(-1).address).host
  $('count').textContent = count
  $('unit').textContent = count === 1 ? 'click' : 'clicks'
  $('paper').replaceChildren(
    ...lines.length ? lines : [el('p', 'told', { Buying: 'Go shopping. Each click prints a line here.', Joining: 'Join now. Each click prints a line here.', Leaving: 'Try to leave now. Each click prints a line here.' }[part.task])],
    el('p', 'sum', el('span', '', 'Clicks'), ' ', el('span', '', String(count))))
  $('note').textContent = away ? 'You are on another website, or this page cannot be read. Click the Testkauf button in the toolbar to go on here.'
    : part.task === 'Leaving' && took ? `Joining took you ${took}.` : ''
  $('note').classList.toggle('stop', away)
  $('earlier').replaceChildren(...parts.slice(0, -1).map((p, i) => ({ ...p, to: parts[i + 1].from })).filter(p => p.to > p.from).reverse().map(p =>
    el('details', '', el('summary', '', `${p.task}, ${clicks(p.to - p.from)}`), el('div', 'paper-shadow', el('div', 'paper old', ...print(p, p.to, found))))))
  $('paper').lastChild.scrollIntoView({ block: 'nearest' })
}

document.querySelector('fieldset').addEventListener('change', e => {
  const part = parts.at(-1)
  if (part.from === words.length) part.task = e.target.value
  else parts.push({ task: e.target.value, from: words.length })
  show()
})
$('new').addEventListener('click', () => { reset(); show(); look() })

reset()
show()
Promise.all([listen(), look()]).then(() => { document.body.dataset.ready = '' })

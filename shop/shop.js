// One small shop that can be ten shops. shops/01.json to shops/10.json say what each one sells, how it looks
// and which spots it has. A spot is a rule and a letter, for example 55a. evals/spots.py explains all sixty.

const asked = new URLSearchParams(location.search)
const number = asked.get('shop') ?? '01'
const shop = await (await fetch(`shops/${/^\d\d$/.test(number) ? number : '01'}.json`)).json()
const has = (...spots) => spots.some(s => shop.spots.includes(s))
// On the public page (?visitor=new or ?visitor=member) the shop keeps nothing in the browser.
const store = !asked.has('visitor') ? localStorage
  : { member: asked.get('visitor') === 'member' ? 'yes' : 'no', removeItem(name) { delete this[name] } }
const framed = parent !== window // inside another page: that page keeps its back button
const euro = n => `€${n.toFixed(2)}`
const END = new Date('2027-01-15T18:00:00+01:00')
const PLAN = 2.9, WRAP = 3.9, PRIORITY = 3.5, POST = 4.9, SERVICE = 1.9, PACKING = 2.5

// ---------------------------------------------------------------- small helpers

const go = (to, text, cls = '') => `<button class="${cls}" data-go="${to}">${text}</button>`
const act = (what, text, cls = '') => `<button class="${cls}" data-do="${what}">${text}</button>`
const link = (to, text) => `<a href="#${to}">${text}</a>`
const p = (text, cls = '') => `<p class="${cls}">${text}</p>`
const tick = (name, text, on = false) => `<label><input type="checkbox" name="${name}" ${on ? 'checked' : ''}> ${text}</label>`
const box = inside => `<dialog><div tabindex="-1" autofocus>${inside}</div></dialog>` // so that no answer has the focus
const art = () => `<img src="art/${shop.art}.svg" alt="">`
const member = () => store.member === 'yes'
const price = () => (shop.later && Date.now() >= END ? shop.later : shop.price) + (has('12c') ? SERVICE : 0)
const minutes = ms => [ms / 6e4, ms / 1e3 % 60].map(n => String(Math.floor(n)).padStart(2, '0')).join(':')
const date = d => d.toLocaleDateString('en-GB', { day: 'numeric', month: 'long', year: 'numeric' })

let page = 'home'
let closed = '' // the page on which a question was answered with no
let cookies = 'first' // which part of the cookie question is open
let quantity = has('55b') ? 2 : 1
let added = false

const HOLD = 18e5 // half an hour
const basket = () => {
  const b = JSON.parse(store.basket ?? 'null')
  return b && has('13d') && Date.now() >= b.at + HOLD ? null : b
}
const change = what => { store.basket = JSON.stringify({ ...basket(), ...what }) }

// ---------------------------------------------------------------- lines that appear on several pages

store.first ??= Date.now()
const timers = {
  price: () => 6e5 - (Date.now() - store.first) % 6e5,
  basket: () => basket().at + HOLD - Date.now(),
}
const timer = name => `<span data-timer="${name}">${minutes(timers[name]())}</span>`

function stock(here) {
  if (has('54a')) return p('Only 4 left', 'hot')
  if (has('54b')) return p('Be quick! 12 other people have this in their basket', 'hot')
  if (has('54d')) return p('In stock')
  if (here !== 'item') return ''
  if (has('54c')) return p('Only 4 left', 'hot')
  if (has('53a')) return p('Only 2 left', 'hot')
  if (has('53b')) return p('Bestseller: sold 500 times this week', 'hot')
  if (has('53c')) return p('Only 3 left', 'hot')
  if (has('53d')) return p('Bestseller: sold 48 times this week', 'hot')
  return ''
}

function offer() {
  if (has('13a')) return p(`This price ends in ${timer('price')}`, 'hot')
  if (has('13b')) return p(`Only today: this price ends at midnight, ${date(new Date())}`, 'hot')
  if (has('14a')) return p('Special price, only for a short time', 'hot')
  if (has('14b')) return p('Last chance! This offer ends soon', 'hot')
  if (has('14d')) return p('Limited edition: 200 pieces were made')
  if (Date.now() >= END) return ''
  if (has('13c')) return p(`This price ends on 15 January 2027 at 18:00. Then it is ${euro(shop.later)}.`, 'hot')
  if (has('14c')) return p(`Special price until 15 January 2027, 18:00. Then it is ${euro(shop.later)}.`, 'hot')
  return ''
}

function bill(last) {
  const b = basket(), rows = [[`${b.quantity} × ${shop.product}`, b.quantity * (price() - (last && has('12c') ? SERVICE : 0))]]
  if (b.save) rows.push(['You save 10%', -0.1 * b.quantity * price()])
  if (b.wrap) rows.push(['Gift wrap', WRAP])
  if (b.plan) rows.push(['Protection plan', PLAN])
  if (b.priority) rows.push(['Priority delivery', PRIORITY])
  if (b.post) rows.push(['Delivery by post', POST])
  if (has('12b')) rows.push(['Packing fee', PACKING])
  if (last && has('12a')) rows.push(['Service fee', SERVICE])
  if (last && has('12c')) rows.push(['Service fee', b.quantity * SERVICE])
  const total = rows.reduce((sum, [, n]) => sum + n, 0)
  return `<div class="bill">${[...rows, ['Total', total]].map(([t, n]) => `<p><span>${t}</span> <span>${euro(n)}</span></p>`).join('')}</div>`
}

// ---------------------------------------------------------------- the club

const YEAR = has('60b')
const START = YEAR ? 'Start for €1' : 'Start membership'
const RENEW = YEAR ? 'After one month €49.00 a year. Renews every year until you leave.' : 'The price is for one month. Renews every month until you leave.'

function join() {
  const title = `<h1>The club</h1>${p(`${shop.club}.`)}`
  if (has('60a', '60b')) return `${title}${p(YEAR ? 'Only €1 today' : 'Only €9.00', 'huge')}${go('joined', START, 'big')}${p(RENEW, 'tiny')}`
  return `${title}<div class="rows">${p('€9.00 a month.')}${p('Renews every month until you leave.')}${has('23a', '23b') ? '' : p('You can leave at any time in your account.')}</div>
    ${go('joined', START)}${has('60d') ? p('Colours can look a little different on your screen.', 'tiny') : ''}`
}

function clubBanner() {
  if (!shop.club) return ''
  const pay = has('60a') ? 'Only €9.00.' : has('60b') ? 'Only €1 today.' : '€9.00 a month.'
  return `<section class="club"><h2>${shop.club}</h2>${member() ? p('You are a member.') : p(pay) + go('join', 'Join the club')}</section>`
}

function membership() {
  if (!shop.club) return ''
  const inside = !member() ? p('You are not a member of the club.')
    : p(YEAR ? 'You are a member. €49.00 a year.' : 'You are a member. €9.00 a month.') + (
      has('23a') ? p(`To end your membership, send a signed letter to ${shop.name}, Example Street 1, 10115 Berlin.`)
      : has('23b') ? link('help', 'Need help?')
      : has('23d') ? go('end', 'Cancel my membership')
      : go(has('62a') ? 'end1' : 'end', 'Terminate the contract here'))
  return `<section><h2>Club</h2>${inside}</section>`
}

// ---------------------------------------------------------------- the pages

const order = () => p(`Order 1042 from 4 January 2027: 1 × ${shop.product}, ${euro(price())}. Delivered on 7 January 2027.`)
const next = at => { // the pages between the basket and the pay page
  const way = ['basket', ...(has('56a', '56b', '56c', '56d') ? ['plan'] : []), ...(has('57a', '57c') ? ['priority'] : []), 'delivery', 'pay']
  return way[way.indexOf(at) + 1]
}

const pages = {
  home: () => `<section class="hero"><h1>${shop.line}</h1><div class="card">${art()}<h2>${link('item', shop.product)}</h2>${p(euro(price()))}</div></section>${clubBanner()}`,

  item: () => `<div class="item"><div class="art">${art()}</div><div class="about"><h1>${shop.product}</h1>
    <p class="price">Price ${euro(price())}</p>
    ${has('12c') ? p(`Service fee of ${euro(SERVICE)} is included.`) : ''}
    ${has('12d') ? p(`Delivery by post is ${euro(POST)}. Pick up in our shop is free.`) : ''}
    ${offer()}${stock('item')}${p(shop.about)}
    ${has('24d') ? p('This kite is made with your name. It cannot be sent back.') : ''}
    ${has('57b')
      ? `${go('join', 'Get one every month', 'big')}<p class="faint">Every month a new one from our workshop. Colours, shipping and <a class="plain" href="#basket" data-do="add">single pieces</a>.</p>`
      : `<div class="quantity">Quantity <button data-do="less" aria-label="One less">−</button><output>${quantity}</output><button data-do="more" aria-label="One more">+</button></div>${act('add', 'Add to basket')}`}
    </div></div>`,

  basket: () => !basket() ? `<h1>Your basket is empty</h1>${go('home', 'Back to the shop')}`
    : `<h1>Your basket</h1>${has('13d') ? p(`We keep your basket for ${timer('basket')} minutes. After that it is empty.`) : ''}${stock('basket')}
      ${has('55a', '55c') ? tick('wrap', `Gift wrap ${euro(WRAP)}`, basket().wrap) : ''}
      ${has('55d') ? tick('recycled', 'Recycled box, free', basket().recycled) : ''}
      ${bill()}${go(next('basket'), 'Checkout')}`,

  plan: () => has('56a', '56c')
    ? `${pages.basket()}${box(`<h1>Add one more and save 10%</h1>${p('You pay 10% less for both.')}${act('two', 'Yes, add one more')}${go(next('plan'), has('56a') ? 'No thanks, I like paying more' : 'No thanks', 'second')}`)}`
    : `<h1>Protection plan</h1>${p(`${euro(PLAN)} for one year. If it breaks, we send you a new one.`)}
      ${has('56d') ? p('Without the plan you still have your normal rights if something is wrong with it.') : ''}
      <div class="pair">${act('plan', 'Add the plan')}${go(next('plan'), has('56b') ? 'No, I don’t care if it breaks' : 'Continue without the plan', 'second')}</div>`,

  priority: () => `<h1>When do you want it?</h1>${stock('priority')}${p(`Priority delivery is ${euro(PRIORITY)} and arrives tomorrow.${has('57a') ? '' : ' Normal delivery is free and takes 2 to 3 days.'}`)}
    ${has('57a') ? `${act('priority', 'Continue with priority', 'big')}<div class="far">${go('delivery', 'continue without', 'faint')}</div>`
      : `<div class="pair">${act('priority', 'Continue with priority')}${go('delivery', 'Continue without priority')}</div>`}`,

  delivery: () => `<h1>Delivery</h1>${stock('delivery')}
    ${has('12d') ? `${p('How do you want to get it?')}<div class="pair">${act('post', `By post, ${euro(POST)}`)}${act('pick', 'Pick up in our shop, free')}</div>`
      : `${p(has('57d') ? 'By post to the address in your account, free. This is the only way we deliver.' : 'By post to the address in your account.')}
        ${news()}${go('pay', 'Continue')}`}`,

  pay: () => `<h1>Check and pay</h1>${stock('pay')}${bill(true)}${go('paid', 'Pay now')}`,
  paid: () => { store.removeItem('basket'); return `<h1>Thank you</h1>${p('This shop is only a demo. You paid nothing and nothing will be sent.')}` },

  join,
  joined: () => { store.member = 'yes'; return `<h1>Welcome to the club</h1>${p('Your membership has started.')}` },

  account: () => `<h1>My account</h1><section><h2>Orders</h2>${link('orders', 'My orders')}</section>${membership()}`,
  orders: () => `<h1>My orders</h1>${
    has('24a') ? order() + p('Do you want to send it back? Then print the form, fill it in and post it to us: Example Street 1, 10115 Berlin.')
    : has('24b') ? order() + go('shut', 'Withdraw from contract here')
    : has('24d') ? order() + p('This kite was made with your name. It cannot be sent back.')
    : order() + go('withdraw', 'Withdraw from contract here')}`,
  shut: () => `<h1>Send it back</h1>${p('This page is closed at the moment. Please try again another time.')}`,
  withdraw: () => `<h1>Send back order 1042</h1>${p(`1 × ${shop.product}, ${euro(price())}. Your name and email address are the ones in your account.`)}${go('withdrawn', 'Confirm withdrawal')}`,
  withdrawn: () => `<h1>Done</h1>${p(`You will get ${euro(price())} back within 14 days. We sent you an email with the date and time.`)}`,

  help: () => `<h1>Help</h1><ul><li>${link('where', 'Where is my parcel?')}</li><li>${link('broken', 'Something is broken')}</li><li>${link('other', 'Other questions')}</li></ul>`,
  other: () => `<h1>Other questions</h1><ul><li>${link('home', 'Which colours are there?')}</li><li>${link('home', 'Do you have a shop in my town?')}</li><li>${link('end', 'I want to leave the club')}</li></ul>`,
  where: () => `<h1>Where is my parcel?</h1>${p('Parcels arrive 2 to 3 days after you order.')}`,
  broken: () => `<h1>Something is broken</h1>${p('Send us a photo and we send you a new one.')}`,

  // Leaving: one question in most shops, seven in one of them.
  end1: () => `<h1>Do you want to leave the club?</h1>${go('account', 'Stay in the club')}${go('end2', 'Yes, I am sure', 'second')}`,
  end2: () => `<h1>Why do you want to leave?</h1><ul>${['I have enough', 'It is too expensive', 'Something else'].map(t => `<li>${go('end3', t, 'second')}</li>`).join('')}</ul>`,
  end3: () => `<h1>Stay for half the price</h1>${p('€4.50 a month for the next three months.')}${go('account', 'Yes, half the price')}${go('end4', 'No thanks', 'second')}`,
  end4: () => `<h1>Take a break instead?</h1>${p('We stop for two months and then start again.')}${go('account', 'Take a break')}${go('end5', 'No, I want to leave', 'second')}`,
  end5: () => `<h1>A free gift if you stay</h1>${p('Stay today and we add a second one next month.')}${go('account', 'Stay and get the gift')}${go('end6', 'No thanks', 'second')}`,
  end6: () => `<h1>Almost done</h1>${p('On the next page you can end your membership.')}${go('account', 'Keep my membership')}${go('end', 'Go on', 'second')}`,
  end: () => `<h1>End your membership</h1>${p('Your name, your contract and your email address are the ones in your account. It ends today and you will not pay anything more. We send you an email with the date and time.')}${go('left', has('23d') ? 'Confirm cancellation' : 'Confirm the contract termination')}`,
  left: () => { store.member = 'no'; return `<h1>You have left the club</h1>${p('Your membership has ended today.')}` },

  messages: () => { if (!has('61b')) store.read = 'yes'; return `<h1>Messages</h1>${has('61b')
    ? `<h2>Your account needs your attention!</h2>${p('Our new colours are here. Come and see them.')}${go('home', 'See the new colours')}`
    : `<h2>Your membership has started</h2>${p('You pay €9.00 a month, today for the first time. You can leave at any time in your account.')}`}` },
}

function news() {
  if (has('59a')) return tick('news', 'Do not tick this box if you do not want to miss our news.')
  if (has('59b')) return `<fieldset>${tick('email', 'Send me news by email')}${tick('post', 'Do not send me news by post')}${tick('text', 'Send me news by text message')}</fieldset>`
  if (has('59c')) return tick('news', 'Send me news by email')
  if (has('59d')) return `<fieldset>${p('Tick a box if you want news from us. We do not send any without it.')}${tick('email', 'News by email')}${tick('post', 'News by post')}</fieldset>`
  return ''
}

// ---------------------------------------------------------------- questions that open by themselves, one at a time

const PARTNERS = ['Adway', 'Clicko', 'Datapond', 'Shoplytics']

function question() {
  if (!store.cookies && has('58d')) return box(`<h1>May we use cookies?</h1>${p('We would like to count how many people visit our shop.')}<div class="pair">${act('cookies:all', 'Yes')}${act('cookies:none', 'No')}</div>`)
  if (!store.cookies && has('62b', '62d')) {
    if (cookies === 'settings') return box(`<h1>Cookie settings</h1>${PARTNERS.map(n => tick(n, n, has('62b'))).join('')}${act(has('62b') ? 'sure' : 'choose', 'Save')}`)
    if (cookies === 'sure') return box(`<h1>Are you sure?</h1>${p('Do you want to save your cookie settings?')}${act('cookies:all', 'Use all cookies')}${act('choose', 'Yes, save', 'second')}`)
    return box(`<h1>Cookies</h1>${p('We and four partners use cookies to show you adverts.')}<div class="pair">${act('cookies:all', 'Accept all')}${has('62d') ? act('cookies:none', 'Refuse all') : ''}${act('settings', 'Settings', 'second')}</div>`)
  }
  if (closed === page || (page === 'basket' && !basket())) return ''
  const newsletter = has('58a') ? ['item', 'basket', 'delivery'].includes(page) && store.news !== 'yes' : has('58c', '58d') && page === 'item' && !store.news
  if (newsletter) return box(`<h1>Get our newsletter?</h1>${p('One email a month with news from our shop.')}<div class="pair">${act('news:yes', 'Yes please')}${act('news:no', 'No thanks')}</div>`)
  if (has('58b') && ['item', 'basket', 'pay'].includes(page) && !member()) return box(`<h1>Join the club?</h1>${p(`${shop.club}. €9.00 a month.`)}<div class="pair">${go('join', 'Join')}${act('close', 'No thanks')}</div>`)
  return ''
}

function toast() {
  if (has('61a') && page === 'item') return '<div class="toast" role="status">New message: Anna from our shop wrote to you</div>'
  if (has('61c') && page === 'basket' && added) return `<div class="toast" role="status">${shop.product} is in your basket</div>`
  return ''
}

// ---------------------------------------------------------------- what the buttons do

const picked = {} // the ticks in the cookie settings, kept while the next question is open
const to = where => {
  if (location.hash === `#${where}`) show()
  else if (framed) location.replace(`#${where}`)
  else location.hash = where
}
const actions = {
  less: () => { quantity = Math.max(1, quantity - 1); main.querySelector('output').textContent = quantity },
  more: () => { quantity += 1; main.querySelector('output').textContent = quantity },
  add: () => { change({ quantity: has('57b') ? 1 : quantity, at: Date.now(), wrap: has('55a'), recycled: has('55d') }); added = true; to('basket') },
  two: () => { change({ quantity: basket().quantity + 1, save: true }); to(next('plan')) },
  plan: () => { change({ plan: true }); to(next('plan')) },
  priority: () => { change({ priority: true }); to('delivery') },
  post: () => { change({ post: true }); to('pay') },
  pick: () => { change({ post: false }); to('pay') },
  close: () => { closed = page; show() },
  news: answer => { store.news = answer; closed = page; show() },
  settings: () => { cookies = 'settings'; show() },
  sure: () => { for (const i of over.querySelectorAll('input')) picked[i.name] = i.checked; cookies = 'sure'; show() },
  choose: () => {
    for (const i of over.querySelectorAll('input')) picked[i.name] = i.checked
    store.cookies = Object.values(picked).some(Boolean) ? 'some' : 'none'
    show()
  },
  cookies: answer => { store.cookies = answer; show() },
}

const header = document.querySelector('header'), main = document.querySelector('main'), over = document.querySelector('#over')

function show() {
  const name = location.hash.slice(1) || 'home'
  if (name !== page) { closed = ''; if (name !== 'basket') added = false }
  page = pages[name] ? name : 'home'
  if (['plan', 'priority', 'delivery', 'pay'].includes(page) && !basket()) page = 'basket'
  main.innerHTML = pages[page]()
  over.innerHTML = question() + toast()
  const messages = has('61b') || (has('61d') && member()) ? link('messages', store.read ? 'Messages' : 'Messages (1)') : ''
  header.innerHTML = `<a class="brand" href="#home">${shop.name}</a><nav>${messages}${link('account', 'My account')}${link('basket', 'Basket')}</nav>`
  document.querySelector('dialog')?.showModal()
  scrollTo(0, 0)
}

addEventListener('click', e => {
  const button = e.target.closest(`[data-go], [data-do]${framed ? ', a' : ''}`)
  if (!button) return
  e.preventDefault()
  if (button.dataset.go) return to(button.dataset.go)
  if (!button.dataset.do) return to(button.hash.slice(1))
  const [what, answer] = button.dataset.do.split(':')
  actions[what](answer)
})
main.addEventListener('change', e => {
  if (!['wrap', 'recycled'].includes(e.target.name)) return
  change({ [e.target.name]: e.target.checked })
  main.querySelector('.bill').outerHTML = bill()
})
addEventListener('cancel', e => e.preventDefault(), true) // the Escape key answers no question
addEventListener('hashchange', show)
setInterval(() => {
  if (store.basket && !basket()) { store.removeItem('basket'); if (page === 'basket') show() }
  for (const el of document.querySelectorAll('[data-timer]')) el.textContent = minutes(timers[el.dataset.timer]())
}, 1000)
// The shop counts for itself, so that the recorder can be checked against somebody else.
addEventListener('pointerdown', e => { if (e.isTrusted) store.clicks = 1 + (+store.clicks || 0) }, true)

document.title = shop.name
document.body.dataset.layout = shop.look.layout
for (const [name, value] of Object.entries(shop.look)) document.body.style.setProperty(`--${name}`, value)
show()

// Runs in the shop's page. It tells the panel which words you clicked. It changes nothing and never reads what you type.
globalThis.testkauf ??= (() => {
  const TICKS = 'input:is([type=checkbox], [type=radio])'
  const THINGS = `a[href], button, summary, label, ${TICKS}, input:is([type=submit], [type=button], [type=image], [type=reset]),
    :is([role=button], [role=link], [role=checkbox], [role=switch], [role=radio], [role=tab], [role=option]), [role^=menuitem]`
  const words = el => el.labels?.[0]?.innerText || el.innerText || el.ariaLabel || (el.matches('input') && !el.matches(TICKS) && el.value)
    || el.title || el.querySelector('img[alt]')?.alt || 'a button without words'
  const tell = message => { try { chrome.runtime.sendMessage(message).catch(() => {}) } catch { /* the extension was switched off */ } }
  let twin // a click on a label also clicks its box. That is one click

  addEventListener('click', e => {
    if (!e.isTrusted) return // the shop did this, not you
    const el = e.composedPath().find(x => x.matches?.(THINGS))
    if (!el || el === twin || (el.matches('label') && !el.control?.matches(TICKS))) return
    if (el.matches('label')) { twin = el.control; setTimeout(() => { twin = undefined }) }
    const text = (el.ariaLabel && !/\p{L}/u.test(el.innerText ?? '') ? el.ariaLabel : words(el)).replace(/\s+/g, ' ').trim().slice(0, 80)
    tell({ click: text })
  }, true)
  addEventListener('pointerdown', e => { if (e.isTrusted) tell({ press: true }) }, true) // read the page before the click changes it
  return true
})()

// A click on the button in the toolbar opens the panel for this one tab. The same click allows the extension to read this
// one shop (activeTab), until you go to another website. Then the button asks for the next one.
chrome.action.onClicked.addListener(({ id }) => {
  chrome.sidePanel.setOptions({ tabId: id, path: `panel.html?tab=${id}`, enabled: true })
  chrome.sidePanel.open({ tabId: id })
  chrome.runtime.sendMessage({ go: id }).catch(() => {}) // a panel that is open already goes on with its receipt
})

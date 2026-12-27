// Use an action click so Chrome grants activeTab for the job being reviewed.
chrome.sidePanel.setPanelBehavior({ openPanelOnActionClick: false }).catch(() => {
  console.warn("Reload the extension to restore its toolbar action.")
})
chrome.action.onClicked.addListener((tab) => {
  chrome.sidePanel.open({ windowId: tab.windowId }).catch(() => {
    console.warn("Reopen Placement Intelligence Copilot from the side panel.")
  })
})

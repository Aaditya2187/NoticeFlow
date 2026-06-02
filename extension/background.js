chrome.runtime.onInstalled.addListener(() => {
  chrome.contextMenus.create({
    id: "noticeflow-send",
    title: "Send to NoticeFlow",
    contexts: ["page"],
    documentUrlPatterns: ["https://*.google.com/*", "https://google.com/*"],
  });
});

chrome.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "noticeflow-send" || !tab?.id) return;
  chrome.action.openPopup?.();
});

const statusEl = document.getElementById("status");
const apiUrlEl = document.getElementById("apiUrl");
const tokenEl = document.getElementById("token");

function setStatus(text, isError = false) {
  statusEl.textContent = text;
  statusEl.style.color = isError ? "#c5221f" : "#137333";
}

async function loadSettings() {
  const { apiUrl, token } = await chrome.storage.sync.get(["apiUrl", "token"]);
  apiUrlEl.value = apiUrl || "http://localhost:8000";
  tokenEl.value = token || "";
}

document.getElementById("save").addEventListener("click", async () => {
  await chrome.storage.sync.set({
    apiUrl: apiUrlEl.value.trim().replace(/\/$/, ""),
    token: tokenEl.value.trim(),
  });
  setStatus("Settings saved.");
});

document.getElementById("send").addEventListener("click", async () => {
  const { apiUrl, token } = await chrome.storage.sync.get(["apiUrl", "token"]);
  if (!apiUrl || !token) {
    setStatus("Set API URL and token first.", true);
    return;
  }

  setStatus("Reading page…");
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  if (!tab?.id) {
    setStatus("No active tab.", true);
    return;
  }

  let page;
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: () => ({
        title: document.title,
        url: location.href,
        text: (document.body?.innerText || "").slice(0, 40000),
      }),
    });
    page = result;
  } catch (err) {
    setStatus(String(err), true);
    return;
  }

  if (!page.text || page.text.trim().length < 10) {
    setStatus("Page text too short.", true);
    return;
  }

  setStatus("Sending to NoticeFlow…");
  try {
    const response = await fetch(`${apiUrl.replace(/\/$/, "")}/api/v1/ingest`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify({
        text: page.text,
        url: page.url,
        title: page.title,
      }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      setStatus(data.detail || response.statusText || "Request failed", true);
      return;
    }
    setStatus(
      `Sent. ${data.items_found ?? 0} item(s) found.\n` +
        (data.telegram_notified ? "Check Telegram for the review card." : "Open Telegram bot.")
    );
  } catch (err) {
    setStatus(String(err), true);
  }
});

loadSettings();

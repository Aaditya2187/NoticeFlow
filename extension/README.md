# NoticeFlow browser extension (local / unpacked)

Send text from Google pages to your **local** NoticeFlow API → Telegram review card.

## Prerequisites

1. NoticeFlow API running (Docker: `.\scripts\start.ps1`, or `uvicorn secondbrain.main:app --reload --app-dir src`)
2. Telegram bot running
3. Token from Telegram: `/extension_token`

## Install (Chrome / Edge)

1. Open `chrome://extensions`
2. Enable **Developer mode**
3. **Load unpacked** → select this `extension/` folder
4. Click the extension icon → set **API URL** (`http://localhost:8000`) and **Bearer token**
5. On any `google.com` page, use **Send to NoticeFlow** (context menu or popup)

## How it works

- Reads visible page text (no Google login bypass)
- `POST /api/v1/ingest` with your token
- Same extraction pipeline as Telegram text — confirmation card in Telegram

## Security

- Token is stored in `chrome.storage.sync` on **your** machine only
- Rotate anytime: `/extension_token refresh`
- Not published to the Chrome Web Store — per-user local install only

## Icon

Replace `icon128.png` with any 128×128 PNG, or remove the `icons` block from `manifest.json` for local dev.

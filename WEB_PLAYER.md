# Web Player (merged)

Go web player lives in `webplayer/` and is started automatically by `start`
next to the Python music bot (`WEB_PLAYER=false` turns it off).

## Commands
- Normal voice chat music: `/play`, `/vplay`, `/skip`, ... (unchanged, Python bot)
- Web player: every command has a `w` in front -> `/wplay`, `/wvplay`, `/wfplay`,
  `/wskip`, `/wpause`, `/wresume`, `/wseek`, `/wloop`, `/wqueue`, `/wremove`, `/wstop`,
  `/wauth`, `/wunauth`, `/wauthlist`, `/wsettings`, `/wcreateplaylist`, `/wmyplaylists` ...
- `/player` has no prefix and opens the web player (it was removed from the Python bot).
- Help: `/help` -> page 2 -> **Wᴇʙ-Usᴇʀ / Wᴇʙ-Aᴅᴍɪɴ / Wᴇʙ-Pʟɪsᴛ / Wᴇʙ-Sᴇᴛ**. `/whelp` opens the same menu.

## Env (shared with the Python bot, nothing extra needed except API_KEY)
`API_ID, API_HASH, BOT_TOKEN, MONGO_DB_URI, OWNER_ID, LOGGER_ID, SUPPORT_CHAT` are reused.
Optional: `WEB_BOT_TOKEN` (separate token), `API_KEY` (track API), `COOKIES_URL`, `PORT` (default 6060),
`WEB_DB_NAME` (default `OutlawWebPlayer`).

## Setup notes
1. In @BotFather set the bot's **Mini App / Main App URL** to your public https domain that reaches `PORT`.
2. Inline mode stays with the Python bot (the web player's inline handlers are disabled).
3. Callback data of the web player uses `wplay_`, `whelp_`, `wsettings_` so it never clashes with the Python bot.

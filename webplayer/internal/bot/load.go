/*
 * TgMusicBot - Telegram Music Bot
 *  Copyright (c) 2025-2026 Ashok Shau
 *
 *  Licensed under GNU GPL v3
 *  See https://github.com/AshokShau/TgMusicBot
 */

package bot

import (
	"time"

	"github.com/AshokShau/gotdbot"
	"github.com/AshokShau/gotdbot/filters/callbackquery"
)

var startTime = time.Now()

func LoadModules(c *gotdbot.Client, cancelCleanup func(int64)) {
	register := func(name string, handler func(*gotdbot.Client, *gotdbot.Message) error) {
		c.OnCommand(name, handler)
	}

	// Every web player command carries a "w" prefix so it never clashes with the
	// music bot's own VC commands (/play, /skip, ...). Only /player is unprefixed.
	register("wreload", reloadAdminCacheHandler)
	register("wauthlist", authListHandler)
	register("wauths", authListHandler)
	register("wauth", addAuthHandler)
	register("waddauth", addAuthHandler)
	register("wunauth", removeAuthHandler)
	register("wremoveauth", removeAuthHandler)
	register("wrmauth", removeAuthHandler)
	register("wbroadcast", broadcastHandler)
	register("wgcast", broadcastHandler)
	register("wstop_gcast", cancelBroadcastHandler)
	register("wstop_broadcast", cancelBroadcastHandler)
	register("wav", activeVcHandler)
	register("wactivevc", activeVcHandler)
	register("wlogger", loggerHandler)
	register("wprivacy", privacyHandler)
	register("wloop", loopHandler)
	register("wpause", pauseHandler)
	register("wresume", resumeHandler)
	register("wcplist", createPlaylistHandler)
	register("wcreateplaylist", createPlaylistHandler)
	register("wdeleteplaylist", deletePlaylistHandler)
	register("wqueue", queueHandler)
	register("wseek", seekHandler)
	register("wsh", shellCommand)
	register("wskip", skipHandler)
	register("wstop", stopHandler)
	register("wend", stopHandler)
	register("whelp", webHelpHandler)
	register("wping", pingHandler)
	register("wplay", playHandler)
	register("wvplay", vPlayHandler)
	register("wp", playHandler)
	register("wfplay", fPlayHandler)
	register("wfp", fPlayHandler)
	register("wremove", removeHandler)
	register("wsettings", settingsHandler)
	register("player", webAppCommandHandler)
	register("waddtoplaylist", addToPlaylistHandler)
	register("waddtoplist", addToPlaylistHandler)
	register("wremovefromplaylist", removeFromPlaylistHandler)
	register("wrmplist", removeFromPlaylistHandler)
	register("wplistinfo", playlistInfoHandler)
	register("wplaylistinfo", playlistInfoHandler)
	register("wmyplaylists", myPlaylistsHandler)
	register("wmyplist", myPlaylistsHandler)
	register("wstats", statsHandler)

	c.AddUpdateNewCallbackQueryHandlerGroup(recordTelegramChatContext, nil, -1)
	c.OnUpdateNewCallbackQuery(webAppVerifyCallbackHandler, callbackquery.Prefix("webapp_verify"))
	c.OnUpdateNewCallbackQuery(helpCallbackHandler, callbackquery.Prefix("whelp_"))
	c.OnUpdateNewCallbackQuery(playCallbackHandler, callbackquery.Prefix("wplay_"))
	c.OnUpdateNewCallbackQuery(func(client *gotdbot.Client, cb *gotdbot.UpdateNewCallbackQuery) error {
		return settingsCallbackHandler(client, cb, cancelCleanup)
	}, callbackquery.Prefix("wsettings_"))

	c.OnUpdateChatMember(handleParticipant, nil)
	c.OnUpdateNewGuestQuery(guestHandler, nil)
	// inline mode is handled by the music bot
	c.OnUpdateNewWidgetQuery(menuWidgetQueryHandler, func(q *gotdbot.UpdateNewWidgetQuery) bool {
		return string(q.Data) == "menu:faq"
	})

	c.Logger.Debug("Handlers loaded successfully")
}

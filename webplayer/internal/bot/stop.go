/*
 * TgMusicBot - Telegram Music Bot
 *  Copyright (c) 2025-2026 Ashok Shau
 *
 *  Licensed under GNU GPL v3
 *  See https://github.com/AshokShau/TgMusicBot
 */

package bot

import (
	"ashokshau/tg-web/internal/style"
	"ashokshau/tg-web/internal/webapp"
	"fmt"
	"html"

	td "github.com/AshokShau/gotdbot"
)

// stopHandler handles the /stop command.
func stopHandler(c *td.Client, m *td.Message) error {
	if !adminMode(c, m) {
		return td.EndGroups
	}

	chatID := m.ChatId

	webapp.StopPlayback(c, chatID)
	_, _ = m.ReplyText(c, fmt.Sprintf(style.SC("➻ web stream ended or stopped 🎄\n│ \n└by : ")+"%s 🥀", html.EscapeString(firstName(c, m))), &td.SendMessageOpts{ParseMode: "HTML"})
	return nil
}

/*
 * TgMusicBot - Telegram Music Bot
 *  Copyright (c) 2025-2026 Ashok Shau
 *
 *  Licensed under GNU GPL v3
 *  See https://github.com/AshokShau/TgMusicBot
 */

package bot

import (
	"ashokshau/tg-web/internal/cache"
	"ashokshau/tg-web/internal/style"
	"fmt"
	"html"
	"strconv"

	td "github.com/AshokShau/gotdbot"
)

func loopHandler(c *td.Client, m *td.Message) error {
	if !adminMode(c, m) {
		return td.EndGroups
	}

	chatID := m.ChatId

	if !cache.ChatCache.IsActive(chatID) {
		_, err := m.ReplyText(c, style.SC("There is no active playback."), nil)
		return err
	}

	args := Args(m)
	if args == "" {
		_, err := m.ReplyText(c, style.SC("<b>Loop Control</b>\n\n<b>Usage:</b> <code>/wloop [count]</code>\n0 to disable looping\n1-10 to set the number of repeats"), &td.SendMessageOpts{ParseMode: "HTML"})
		return err
	}

	argsInt, err := strconv.Atoi(args)
	if err != nil {
		_, _ = m.ReplyText(c, style.SC("Invalid loop value. Please provide a number between 0 and 10."), nil)
		return nil
	}

	if argsInt < 0 || argsInt > 10 {
		_, err = m.ReplyText(c, style.SC("Loop count must be between 0 and 10."), nil)
		return err
	}

	cache.ChatCache.SetLoopCount(chatID, argsInt)

	var action string
	if argsInt == 0 {
		action = "Looping has been disabled"
	} else {
		action = fmt.Sprintf("Looping has been set to %d time(s)", argsInt)
	}

	_, err = m.ReplyText(c, fmt.Sprintf("» %s\n\n<b>%s</b> %s", style.SC(action+"."), style.SC("by :"), html.EscapeString(firstName(c, m))), &td.SendMessageOpts{ParseMode: "HTML"})
	return err
}

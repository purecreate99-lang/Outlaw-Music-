/*
 * TgMusicBot - Telegram Music Bot
 * Copyright (c) 2025-2026 Ashok Shau
 *
 * Licensed under GNU GPL v3
 * See https://github.com/AshokShau/TgMusicBot
 */

package bot

import (
	"ashokshau/tg-web/internal/config"
	"ashokshau/tg-web/internal/style"
	"ashokshau/tg-web/internal/utils"
	"fmt"
	"runtime"
	"time"

	td "github.com/AshokShau/gotdbot"
)

// pingHandler handles the /ping command.
func pingHandler(c *td.Client, m *td.Message) error {
	deleteCmd(c, m)

	start := time.Now()

	msg, err := m.ReplyText(c, style.SC("Pinging… please wait…"), nil)
	if err != nil {
		return err
	}

	latency := time.Since(start).Milliseconds()
	uptime := getFormattedDuration(time.Since(startTime))

	response := fmt.Sprintf(
		"<b>📊 System Performance Metrics</b>\n\n"+
			"<b>Bot Latency:</b> <code>%d ms</code>\n"+
			"<b>Uptime:</b> <code>%s</code>\n"+
			"<b>Go Routines:</b> <code>%d</code>\n",
		latency, uptime, runtime.NumGoroutine(),
	)

	_, err = msg.EditText(c, response, &td.EditMessageTextOpts{ParseMode: "HTML"})
	return err
}

// startHandler handles the /start command.
func startHandler(c *td.Client, m *td.Message) error {
	chatID := m.ChatId
	go storeChatToDB(chatID)

	if m.IsPrivate() {
		response := fmt.Sprintf(
			"<img src=\"%s\"/>"+
				"<b>ʜᴇʏ, %s 💗</b><br/><br/>"+
				"<b>๏ ᴛʜɪ𝘴 ɪ𝘴 %s 𝚀ᴛ</b><br/><br/>"+
				"➲ ᴀ ғᴀ𝘴ᴛ & ᴘᴏᴡᴇʀғᴜʟ ᴛᴇʟᴇɢʀᴀᴍ ᴍᴜ𝘴ɪᴄ ᴘʟᴀʏᴇʀ ʙᴏᴛ ᴡɪᴛʜ 𝘴ᴏᴍᴇ ᴀᴡᴇ𝘴ᴏᴍᴇ ғᴇᴀᴛᴜʀᴇ𝘴.<br/><br/>"+
				"➲ 𝘚ᴜᴘᴘᴏʀᴛᴇᴅ 𝘗ʟᴀᴛғᴏʀᴍ𝘴: ʏᴏᴜᴛᴜʙᴇ, 𝘴ᴘᴏᴛɪғʏ, ʀᴇ𝘴𝘴𝘰, ᴀᴘᴘʟᴇ ᴍᴜ𝘴ɪᴄ ᴀɴᴅ 𝘴ᴏᴜɴᴅᴄʟᴏᴜᴅ.<br/><br/>"+
				"➲ ᴄʟɪᴄᴋ ᴏɴ ᴛʜᴇ ʜᴇʟᴘ ʙᴜᴛᴛᴏɴ ᴛᴏ ɢᴇᴛ ɪɴғᴏʀᴍᴀᴛɪᴏɴ ᴀʙᴏᴜᴛ ᴍʏ ᴍᴏᴅᴜʟᴇ𝘴 ᴀɴᴅ ᴄᴏᴍᴍᴀɴᴅ𝘴 🦋✨.<br/><br/>"+
				"Read /wprivacy for data use, shared-room visibility, and deletion requests.",
			config.StartImg,
			firstName(c, m),
			c.Me().FirstName,
		)

		richMessage := &td.InputRichMessage{
			Source: &td.RichMessageSourceHtml{
				Text: response,
			},
		}

		_, err := m.ReplyRichMessage(c, richMessage, &td.SendMessageOpts{
			ReplyMarkup: utils.AddMeMarkup(c.Me().Usernames.EditableUsername, chatID),
		})

		return err
	}

	deleteCmd(c, m)

	uptime := getFormattedDuration(time.Since(startTime))
	htmlText := fmt.Sprintf(
		"<h3>%s is ready!</h3>\n"+
			"<p><b>Uptime:</b> <code>%s</code></p>\n"+
			"<p><i>A feature-rich Web Player music bot for your Telegram groups. Play your favorite tracks seamlessly.</i></p>\n\n"+
			"<p><tg-button type=\"url\" url=\"%s\">Updates</tg-button> <tg-button type=\"url\" url=\"%s\">Group</tg-button></p>",
		c.Me().FirstName,
		uptime,
		config.SupportChannel,
		config.SupportGroup,
	)

	richMessage := &td.InputRichMessage{
		Source: &td.RichMessageSourceHtml{
			Text: htmlText,
		},
	}

	_, err := m.ReplyRichMessage(c, richMessage, nil)
	return err
}

/*
 * TgMusicBot - Telegram Music Bot
 * Copyright (c) 2025-2026 Ashok Shau
 *
 * Licensed under GNU GPL v3
 * See https://github.com/AshokShau/TgMusicBot
 */

package utils

import (
	"ashokshau/tg-web/internal/config"
	"crypto/sha256"
	"encoding/base64"
	"fmt"

	"github.com/AshokShau/gotdbot"
)

func cb(text, data string, style gotdbot.ButtonStyle) gotdbot.InlineKeyboardButton {
	return gotdbot.InlineKeyboardButton{
		Text: text,
		Type: &gotdbot.InlineKeyboardButtonTypeCallback{
			Data: []byte(data),
		},
		Style: style,
	}
}

func url(text, link string, style gotdbot.ButtonStyle) gotdbot.InlineKeyboardButton {
	return gotdbot.InlineKeyboardButton{
		Text: text,
		Type: &gotdbot.InlineKeyboardButtonTypeUrl{
			Url: link,
		},
		Style: style,
	}
}

var CloseBtn = cb("Close", "wplay_dismiss", gotdbot.ButtonStyleDanger{})
var HomeBtn = cb("Home", "whelp_back", gotdbot.ButtonStylePrimary{})
var HelpBtn = cb("Help", "whelp_all", gotdbot.ButtonStyleDefault{})
var UtilityCommandsBtn = cb("UTILITY COMMANDS", "whelp_all", gotdbot.ButtonStylePrimary{})
var UserBtn = cb("Users", "whelp_user", gotdbot.ButtonStyleDefault{})
var AdminBtn = cb("Admins", "whelp_admin", gotdbot.ButtonStyleDefault{})
var OwnerBtn = cb("Owner", "whelp_owner", gotdbot.ButtonStyleDefault{})
var DevsBtn = cb("Devs", "whelp_devs", gotdbot.ButtonStyleDefault{})
var PlaylistBtn = cb("Playlist", "whelp_playlist", gotdbot.ButtonStyleDefault{})

var SourceCodeBtn = url("Owner", "https://t.me/ItzElaraBot", gotdbot.ButtonStylePrimary{})
var channelBtn = url("❖ Uᴘᴅᴀᴛᴇs", config.SupportChannel, gotdbot.ButtonStyleDefault{})
var groupBtn = url("Group", config.SupportGroup, gotdbot.ButtonStyleDefault{})

func SupportKeyboard() *gotdbot.ReplyMarkupInlineKeyboard {
	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{
			{channelBtn, groupBtn},
			{CloseBtn},
		},
	}
}

func SettingsKeyboard(playMode, adminMode string, cmdDelete bool, language string, chatEnabled bool) *gotdbot.ReplyMarkupInlineKeyboard {
	playText := "Everyone"
	if playMode == Admins {
		playText = "Admins"
	}

	deleteText := "False"
	if cmdDelete {
		deleteText = "True"
	}

	adminText := "Everyone"
	if adminMode == Admins {
		adminText = "Admins"
	}

	langText := "English"
	if language != "en" && language != "" {
		langText = language
	}

	chatText := "Disabled"
	if chatEnabled {
		chatText = "Enabled"
	}

	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{
			{
				cb("Play Mode ➜", "wsettings_main", gotdbot.ButtonStyleDefault{}),
				cb(playText, "wsettings_play", gotdbot.ButtonStyleDefault{}),
			},
			{
				cb("Command Delete ➜", "wsettings_main", gotdbot.ButtonStyleDefault{}),
				cb(deleteText, "wsettings_delete", gotdbot.ButtonStyleDefault{}),
			},
			{
				cb("Admin Mode ➜", "wsettings_main", gotdbot.ButtonStyleDefault{}),
				cb(adminText, "wsettings_admin", gotdbot.ButtonStyleDefault{}),
			},
			{
				cb("Chat Mode ➜", "wsettings_main", gotdbot.ButtonStyleDefault{}),
				cb(chatText, "wsettings_chat", gotdbot.ButtonStyleDefault{}),
			},
			{
				cb("Language ➜", "wsettings_main", gotdbot.ButtonStyleDefault{}),
				cb(langText, "wsettings_lang", gotdbot.ButtonStyleDefault{}),
			},
			{CloseBtn},
		},
	}
}

func HelpMenuKeyboard() *gotdbot.ReplyMarkupInlineKeyboard {
	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{
			{UserBtn, AdminBtn, OwnerBtn},
			{PlaylistBtn, DevsBtn},
			{HomeBtn, CloseBtn},
		},
	}
}

func BackHelpMenuKeyboard() *gotdbot.ReplyMarkupInlineKeyboard {
	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{
			{HelpBtn, HomeBtn},
			{CloseBtn, SourceCodeBtn},
		},
	}
}

// AddMeMarkup creates the private start-menu buttons.
func AddMeMarkup(username string, chatID int64) *gotdbot.ReplyMarkupInlineKeyboard {
	addMeBtn := url(
		"+ Aᴅᴅ Mᴇ Iɴ Yᴏᴜʀ Gʀᴏᴜᴘ ๏",
		fmt.Sprintf("https://t.me/%s?startgroup=true", username),
		gotdbot.ButtonStyleSuccess{},
	)

	supportBtn := url(
		"❖ Uᴘᴅᴀᴛᴇs",
		config.SupportGroup,
		gotdbot.ButtonStyleSuccess{},
	)

	updatesBtn := url(
		"❖ Sᴜᴘᴘᴏʀᴛ ",
		config.SupportChannel,
		gotdbot.ButtonStylePrimary{},
	)

	helpBtn := cb(
		"Hᴇʟᴘ",
		"whelp_all",
		gotdbot.ButtonStyleDanger{},
	)

	openPlayerBtn := webAppButton(username, chatID)
	openPlayerBtn.Text = "Oᴘᴇɴ Pʟᴀʏᴇʀ"

	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{
			{addMeBtn},
			{supportBtn, updatesBtn, helpBtn},
			{openPlayerBtn},
		},
	}
}

func PlayNowButton(trackID string, video ...bool) gotdbot.InlineKeyboardButton {
	return cb("Play Now", PlayNowCallbackData(trackID, video...), gotdbot.ButtonStyleDanger{})
}

// PlayNowCallbackData keeps Telegram remote file IDs within the 64-byte callback
// limit without changing the original IDs needed for downloading queued files.
func PlayNowCallbackData(trackID string, video ...bool) string {
	if len(video) > 0 && video[0] {
		hash := sha256.Sum256([]byte("video:" + trackID))
		return "wplay_now_video_hash_" + base64.RawURLEncoding.EncodeToString(hash[:])
	}

	data := "wplay_now_" + trackID
	if len(data) <= 64 {
		return data
	}

	hash := sha256.Sum256([]byte(trackID))
	return "wplay_now_hash_" + base64.RawURLEncoding.EncodeToString(hash[:])
}

func webAppButton(botUsername string, chatID int64) gotdbot.InlineKeyboardButton {
	webAppURL := fmt.Sprintf("https://t.me/%s/web?startapp=%d", botUsername, chatID)
	return url("Web Player", webAppURL, gotdbot.ButtonStylePrimary{})
}

func QueueMarkup(trackID, botUsername string, chatId int64, video ...bool) *gotdbot.ReplyMarkupInlineKeyboard {
	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{
			{PlayNowButton(trackID, video...), webAppButton(botUsername, chatId)},
		},
	}
}

func WebAppControlButtons(mode string, botUsername string, chatID int64) *gotdbot.ReplyMarkupInlineKeyboard {
	webAppBtn := webAppButton(botUsername, chatID)
	skipBtn := cb("‣‣I", "wplay_skip", gotdbot.ButtonStyleDefault{})
	stopBtn := cb("▢", "wplay_stop", gotdbot.ButtonStyleDefault{})
	pauseBtn := cb("II", "wplay_pause", gotdbot.ButtonStyleDefault{})
	resumeBtn := cb("▷", "wplay_resume", gotdbot.ButtonStyleDefault{})

	switch mode {
	case "play", "resume":
		return &gotdbot.ReplyMarkupInlineKeyboard{
			Rows: [][]gotdbot.InlineKeyboardButton{
				{skipBtn, stopBtn, pauseBtn},
				{webAppBtn},
			},
		}
	case "pause":
		return &gotdbot.ReplyMarkupInlineKeyboard{
			Rows: [][]gotdbot.InlineKeyboardButton{
				{skipBtn, stopBtn, resumeBtn},
				{webAppBtn},
			},
		}
	default:
		return &gotdbot.ReplyMarkupInlineKeyboard{
			Rows: [][]gotdbot.InlineKeyboardButton{
				{webAppBtn},
			},
		}
	}
}

var (
	webUserBtn     = cb("Wᴇʙ-Usᴇʀ", "whelp_user", gotdbot.ButtonStylePrimary{})
	webAdminBtn    = cb("Wᴇʙ-Aᴅᴍɪɴ", "whelp_admin", gotdbot.ButtonStyleSuccess{})
	webPlaylistBtn = cb("Wᴇʙ-Pʟɪsᴛ", "whelp_playlist", gotdbot.ButtonStyleDanger{})
	webSettingsBtn = cb("Wᴇʙ-Sᴇᴛ", "whelp_settings", gotdbot.ButtonStylePrimary{})
	webBackBtn     = cb("Bᴀᴄᴋ", "whelp_all", gotdbot.ButtonStyleDefault{})
)

// WebHelpMenuKeyboard is the main page of the web player help (music bot style).
func WebHelpMenuKeyboard(supportGroup string) *gotdbot.ReplyMarkupInlineKeyboard {
	rows := [][]gotdbot.InlineKeyboardButton{
		{webUserBtn, webAdminBtn},
		{webPlaylistBtn, webSettingsBtn},
	}
	last := []gotdbot.InlineKeyboardButton{CloseBtn}
	if supportGroup != "" {
		last = []gotdbot.InlineKeyboardButton{url("Sᴜᴘᴘᴏʀᴛ", supportGroup, gotdbot.ButtonStyleDefault{}), CloseBtn}
	}
	return &gotdbot.ReplyMarkupInlineKeyboard{Rows: append(rows, last)}
}

// WebHelpBackKeyboard is shown under a single help category.
func WebHelpBackKeyboard() *gotdbot.ReplyMarkupInlineKeyboard {
	return &gotdbot.ReplyMarkupInlineKeyboard{
		Rows: [][]gotdbot.InlineKeyboardButton{{webBackBtn, CloseBtn}},
	}
}

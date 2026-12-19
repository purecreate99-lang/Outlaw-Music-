package bot

import (
	"ashokshau/tg-web/internal/config"
	"ashokshau/tg-web/internal/style"
	"ashokshau/tg-web/internal/utils"
	"fmt"
	"html"

	td "github.com/AshokShau/gotdbot"
)

// webHelpCategories mirrors the "Web Player" pages of the music bot's /help menu.
var webHelpCategories = map[string]struct {
	Title   string
	Content string
}{
	"whelp_user": {
		Title:   "Wᴇʙ-Usᴇʀ",
		Content: "<b><u>ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴜsᴇʀ ᴄᴏᴍᴍᴀɴᴅs :</b></u>\n\nᴄᴏᴍᴍᴀɴᴅs ᴀᴠᴀɪʟᴀʙʟᴇ ᴛᴏ ᴇᴠᴇʀʏᴏɴᴇ ɪɴ ᴛʜᴇ ɢʀᴏᴜᴩ. ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴄᴏᴍᴍᴀɴᴅs ᴀʟʟ sᴛᴀʀᴛ ᴡɪᴛʜ <b>ᴡ</b>, ᴇxᴄᴇᴩᴛ /player.\n\n/wplay [song / url / reply] : ᴘʟᴀʏ ᴍᴜsɪᴄ ᴏɴ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ (ʏᴏᴜᴛᴜʙᴇ, sᴘᴏᴛɪғʏ, sᴏᴜɴᴅᴄʟᴏᴜᴅ, ᴀᴘᴘʟᴇ ᴍᴜsɪᴄ...).\n/wvplay [video] : ᴘʟᴀʏ ᴀ ʏᴏᴜᴛᴜʙᴇ ᴠɪᴅᴇᴏ ᴏʀ ᴀ ᴛᴇʟᴇɢʀᴀᴍ ᴠɪᴅᴇᴏ ᴏɴ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ.\n/player : ᴏᴘᴇɴ ᴛʜᴇ ɪɴᴛᴇʀᴀᴄᴛɪᴠᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ ғᴏʀ ᴛʜɪs ᴄʜᴀᴛ.\n/wqueue : sʜᴏᴡ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ ǫᴜᴇᴜᴇ.\n/wping : ᴄʜᴇᴄᴋ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ ʟᴀᴛᴇɴᴄʏ & ᴜᴘᴛɪᴍᴇ.\n/wprivacy : ʀᴇᴀᴅ ʜᴏᴡ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴜsᴇs ʏᴏᴜʀ ᴅᴀᴛᴀ.\n",
	},
	"whelp_admin": {
		Title:   "Wᴇʙ-Aᴅᴍɪɴ",
		Content: "<b><u>ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴀᴅᴍɪɴ ᴄᴏᴍᴍᴀɴᴅs :</b></u>\n\nᴄᴏᴍᴍᴀɴᴅs ғᴏʀ ɢʀᴏᴜᴩ ᴀᴅᴍɪɴs ᴀɴᴅ ᴀᴜᴛʜ ᴜsᴇʀs.\n\n/wfplay [song / url] : ᴘʟᴀʏ ᴀ ᴛʀᴀᴄᴋ ʀɪɢʜᴛ ɴᴏᴡ, sᴋɪᴘᴘɪɴɢ ᴛʜᴇ ǫᴜᴇᴜᴇ.\n/wskip : sᴋɪᴘ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴛʀᴀᴄᴋ.\n/wpause : ᴘᴀᴜsᴇ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ.\n/wresume : ʀᴇsᴜᴍᴇ ᴛʜᴇ ᴘᴀᴜsᴇᴅ ᴡᴇʙ ᴘʟᴀʏᴇʀ.\n/wseek [seconds] : ᴊᴜᴍᴘ ғᴏʀᴡᴀʀᴅ ɪɴ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ.\n/wloop [0-10] : ʀᴇᴘᴇᴀᴛ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ ᴛʀᴀᴄᴋ (0 ᴅɪsᴀʙʟᴇs).\n/wremove [number] : ʀᴇᴍᴏᴠᴇ ᴛʀᴀᴄᴋ(s) ғʀᴏᴍ ᴛʜᴇ ǫᴜᴇᴜᴇ, ᴇ.ɢ. 1, 1-5, 1,3,5.\n/wstop or /wend : sᴛᴏᴘ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴀɴᴅ ᴄʟᴇᴀʀ ɪᴛs ǫᴜᴇᴜᴇ.\n/wauth [user] : ɢɪᴠᴇ ᴀ ᴜsᴇʀ ᴀᴅᴍɪɴ ʀɪɢʜᴛs ғᴏʀ ᴛʜᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ.\n/wunauth [user] : ʀᴇᴍᴏᴠᴇ ᴀ ᴜsᴇʀ's ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴀᴅᴍɪɴ ʀɪɢʜᴛs.\n/wauthlist : sʜᴏᴡ ᴛʜᴇ ᴀᴜᴛʜᴏʀɪᴢᴇᴅ ᴜsᴇʀs ᴏғ ᴛʜɪs ᴄʜᴀᴛ.\n/wreload : ʀᴇғʀᴇsʜ ᴛʜᴇ ᴀᴅᴍɪɴ ᴄᴀᴄʜᴇ.\n",
	},
	"whelp_playlist": {
		Title:   "Wᴇʙ-Pʟɪsᴛ",
		Content: "<b><u>ᴡᴇʙ ᴘʟᴀʏᴇʀ ᴘʟᴀʏʟɪsᴛs :</b></u>\n\nᴄʀᴇᴀᴛᴇ ᴀɴᴅ ᴍᴀɴᴀɢᴇ ʏᴏᴜʀ ᴩᴇʀsᴏɴᴀʟ ᴩʟᴀʏʟɪsᴛs.\n\n/wcreateplaylist [name] : ᴄʀᴇᴀᴛᴇ ᴀ ɴᴇᴡ ᴘʟᴀʏʟɪsᴛ.\n/wdeleteplaylist [id] : ᴅᴇʟᴇᴛᴇ ᴏɴᴇ ᴏғ ʏᴏᴜʀ ᴘʟᴀʏʟɪsᴛs.\n/waddtoplaylist [id] : ᴀᴅᴅ ᴛʜᴇ ᴄᴜʀʀᴇɴᴛ / ʀᴇᴘʟɪᴇᴅ ᴛʀᴀᴄᴋ ᴛᴏ ᴀ ᴘʟᴀʏʟɪsᴛ.\n/wremovefromplaylist [id] : ʀᴇᴍᴏᴠᴇ ᴀ ᴛʀᴀᴄᴋ ғʀᴏᴍ ᴀ ᴘʟᴀʏʟɪsᴛ.\n/wplaylistinfo [id] : sʜᴏᴡ ᴛʜᴇ ᴛʀᴀᴄᴋs ᴏғ ᴀ ᴘʟᴀʏʟɪsᴛ.\n/wmyplaylists : ʟɪsᴛ ᴀʟʟ ᴏғ ʏᴏᴜʀ ᴘʟᴀʏʟɪsᴛs.\n",
	},
	"whelp_settings": {
		Title:   "Wᴇʙ-Sᴇᴛ",
		Content: "<b><u>ᴡᴇʙ ᴘʟᴀʏᴇʀ sᴇᴛᴛɪɴɢs & sᴜᴅᴏ :</b></u>\n\nᴏᴡɴᴇʀ ᴀɴᴅ ᴅᴇᴠ ᴄᴏᴍᴍᴀɴᴅs.\n\n/wsettings : ᴄʜᴀᴛ ᴏᴡɴᴇʀ: ᴘʟᴀʏ ᴍᴏᴅᴇ, ᴀᴅᴍɪɴ ᴍᴏᴅᴇ, ᴀᴜᴛᴏ ᴅᴇʟᴇᴛᴇ, ᴄʜᴀᴛ ᴍᴏᴅᴇ, ʟᴀɴɢᴜᴀɢᴇ.\n/wstats : [sᴜᴅᴏ] ʙᴏᴛ, ʜᴏsᴛ ᴀɴᴅ ᴅᴀᴛᴀʙᴀsᴇ sᴛᴀᴛɪsᴛɪᴄs.\n/wav : [sᴜᴅᴏ] ᴀᴄᴛɪᴠᴇ ᴡᴇʙ ᴘʟᴀʏᴇʀ ʀᴏᴏᴍs.\n/wlogger : [sᴜᴅᴏ] ʟᴏɢɢᴇʀ sᴛᴀᴛᴜs.\n/wbroadcast [text / reply] : [sᴜᴅᴏ] ʙʀᴏᴀᴅᴄᴀsᴛ ᴛᴏ ᴇᴠᴇʀʏ sᴇʀᴠᴇᴅ ᴄʜᴀᴛ.\n/wstop_broadcast : [sᴜᴅᴏ] ᴄᴀɴᴄᴇʟ ᴀ ʀᴜɴɴɪɴɢ ʙʀᴏᴀᴅᴄᴀsᴛ.\n",
	},
}

func webHelpMain(name, botName string) string {
	return fmt.Sprintf(
		"<blockquote expandable><b>🌐 %s</b>\n\n"+
			style.SC("hey, ")+"<b>%s</b> 💗\n\n"+
			style.SC("➲ i am ")+"<b>%s</b>"+style.SC(" — play songs on the synced web player with the w commands.")+"\n\n"+
			style.SC("➲ all web player commands start with ")+"<b>ᴡ</b>"+style.SC(", only ")+"<code>/player</code>"+style.SC(" has no prefix. normal voice chat music still uses ")+"<code>/play</code>"+style.SC(".")+"\n\n"+
			style.SC("➲ pick a category below to see its commands.")+"</blockquote>",
		"Wᴇʙ Pʟᴀʏᴇʀ Hᴇʟᴘ", html.EscapeString(name), html.EscapeString(botName),
	)
}

// webHelpHandler handles /whelp.
func webHelpHandler(c *td.Client, m *td.Message) error {
	deleteCmd(c, m)
	_, err := m.ReplyText(c, webHelpMain(firstName(c, m), c.Me().FirstName), &td.SendMessageOpts{
		ParseMode:             "HTML",
		ReplyMarkup:           utils.WebHelpMenuKeyboard(config.SupportGroup),
		DisableWebPagePreview: true,
	})
	return err
}

func helpCallbackHandler(c *td.Client, cb *td.UpdateNewCallbackQuery) error {
	data := cb.DataString()
	opts := func(kb *td.ReplyMarkupInlineKeyboard) *td.EditMessageTextOpts {
		return &td.EditMessageTextOpts{ParseMode: "HTML", ReplyMarkup: kb, DisableWebPagePreview: true}
	}

	if data == "whelp_all" || data == "whelp_back" {
		user, err := c.GetUser(cb.SenderUserId)
		name := "User"
		if err == nil && user != nil {
			name = user.FirstName
		}
		_ = cb.Answer(c, "", nil)
		_, _ = cb.EditMessageText(c, webHelpMain(name, c.Me().FirstName), opts(utils.WebHelpMenuKeyboard(config.SupportGroup)))
		return nil
	}

	if category, ok := webHelpCategories[data]; ok {
		_ = cb.Answer(c, "", nil)
		_, _ = cb.EditMessageText(c, category.Content, opts(utils.WebHelpBackKeyboard()))
		return nil
	}

	_ = cb.Answer(c, style.SC("unknown help category."), nil)
	return nil
}

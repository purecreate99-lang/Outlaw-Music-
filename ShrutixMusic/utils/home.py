"""Home screen as a Telegram rich message: the buttons sit inside the message."""
import asyncio

from pyrogram.enums import ButtonStyle
from pyrogram.types import (
    InputMediaPhoto,
    InputRichBlockBlockQuotation,
    InputRichBlockButtons,
    InputRichBlockParagraph,
    InputRichBlockPhoto,
    InputRichMessage,
    RichMessageButton,
    RichTextBold,
    RichTextTextMention,
)

import config
from ShrutixMusic import nand

COLOR_DELAY = 3.5  # seconds between colour changes
COLOR_CHANGES = 17  # about one minute; endless edits get the bot rate limited
COLORS = (ButtonStyle.SUCCESS, ButtonStyle.PRIMARY, ButtonStyle.DANGER)
_tasks = {}


def home_message(user, step: int = 0, photo: str = None) -> InputRichMessage:
    add, links, helper = (COLORS[(step + i) % 3] for i in range(3))

    def quote(*lines):
        return InputRichBlockBlockQuotation(blocks=[InputRichBlockParagraph(text=list(lines))])

    def row(*buttons):
        return InputRichBlockButtons(buttons=list(buttons), align="center")

    return InputRichMessage(blocks=[
        InputRichBlockPhoto(photo=InputMediaPhoto(media=photo or config.START_IMG_URL)),
        InputRichBlockParagraph(text=[
            "✨ ʜᴇʏ ", RichTextBold(text=RichTextTextMention(text=user.first_name or "there", user=user))]),
        quote(RichTextBold(text=f"🎧 {nand.name}"), "\nᴘʀᴇᴍɪᴜᴍ ᴍᴜsɪᴄ ғᴏʀ ʏᴏᴜʀ ɢʀᴏᴜᴘ"),
        quote("🎵 ʏᴏᴜᴛᴜʙᴇ, sᴘᴏᴛɪғʏ ᴀɴᴅ ᴀᴘᴘʟᴇ ᴍᴜsɪᴄ\n📺 ʜᴅ ᴀᴜᴅɪᴏ ᴀɴᴅ ᴠɪᴅᴇᴏ ᴘʟᴀʏ\n"
              "📜 sᴍᴀʀᴛ ǫᴜᴇᴜᴇ ᴀɴᴅ ᴘʟᴀʏʟɪsᴛs\n⚡ ғᴀsᴛ ᴀɴᴅ sᴍᴏᴏᴛʜ ᴘʟᴀʏʙᴀᴄᴋ"),
        InputRichBlockParagraph(text=RichTextBold(text="👇 ᴛᴀᴘ ʜᴇʟᴘ ғᴏʀ ᴄᴏᴍᴍᴀɴᴅs ᴀɴᴅ ғᴇᴀᴛᴜʀᴇs")),
        row(RichMessageButton(text="➕ Add me to your group", style=add,
                              url=f"https://t.me/{nand.username}?startgroup=true")),
        row(RichMessageButton(text="💬 Support", style=links, url=config.SUPPORT_CHAT),
            RichMessageButton(text="📢 Channel", style=links, url=config.SUPPORT_CHANNEL)),
        row(RichMessageButton(text="📚 Help & Commands", style=helper,
                              callback_data="settings_back_helper")),
    ])


def stop_colors(chat_id: int, message_id: int = None):
    current = _tasks.get(chat_id)
    if current and message_id in (None, current[0]):
        _tasks.pop(chat_id)[1].cancel()


async def _rotate(chat_id: int, message_id: int, user):
    try:
        for step in range(1, COLOR_CHANGES + 1):
            await asyncio.sleep(COLOR_DELAY)
            await nand.edit_message_text(chat_id, message_id, rich_message=home_message(user, step))
    except Exception as e:  # deleted message or flood wait: stop
        print(f"[home] colour change stopped: {type(e).__name__}: {e}")
    finally:
        if _tasks.get(chat_id, (None,))[0] == message_id:
            _tasks.pop(chat_id, None)


async def send_home(chat_id: int, user, **kwargs):
    stop_colors(chat_id)
    sent = await nand.send_rich_message(chat_id, home_message(user), **kwargs)
    _tasks[chat_id] = (sent.id, asyncio.create_task(_rotate(chat_id, sent.id, user)))
    return sent

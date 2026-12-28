"""Home screen as a Telegram rich message: the buttons sit inside the message."""
import asyncio
from html.parser import HTMLParser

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
    RichTextCode,
    RichTextItalic,
    RichTextTextMention,
    RichTextUnderline,
    RichTextUrl,
)

import config
from ShrutixMusic import nand

COLOR_DELAY = 3.5  # seconds between colour changes
COLOR_CHANGES = 17  # about one minute; endless edits get the bot rate limited
COLORS = (ButtonStyle.SUCCESS, ButtonStyle.PRIMARY, ButtonStyle.DANGER)
_tasks = {}

EMOJI = ["👮", "🔐", "📣", "🚫", "🙅", "📺", "🔨", "🔁", "🛠", "📶",
         "▶️", "🔀", "⏩", "🎵", "⚡", "♾", "🙋", "🧑‍💻", "📜", "⚙️"]


class _RichHTML(HTMLParser):
    """Turns the simple HTML of the help texts into rich text."""

    TAGS = {"b": RichTextBold, "u": RichTextUnderline, "i": RichTextItalic, "code": RichTextCode}

    def __init__(self):
        super().__init__()
        self.stack = [(None, {}, [])]

    def handle_starttag(self, tag, attrs):
        if tag in self.TAGS or tag == "a":
            self.stack.append((tag, dict(attrs), []))
        elif tag != "blockquote":
            self.stack[-1][2].append(self.get_starttag_text())  # e.g. <username>

    def handle_endtag(self, tag):
        if len(self.stack) > 1 and self.stack[-1][0] == tag:
            _, attrs, parts = self.stack.pop()
            node = (RichTextUrl(text=parts, url=attrs.get("href", "")) if tag == "a"
                    else self.TAGS[tag](text=parts))
            self.stack[-1][2].append(node)

    def handle_data(self, data):
        self.stack[-1][2].append(data)


def _rich_text(html: str) -> list:
    parser = _RichHTML()
    parser.feed(html.strip())
    parser.close()
    while len(parser.stack) > 1:  # unclosed tags
        parser.handle_endtag(parser.stack[-1][0])
    return parser.stack[0][2]


def _photo():
    return InputRichBlockPhoto(photo=InputMediaPhoto(media=config.START_IMG_URL))


def _row(*buttons):
    return InputRichBlockButtons(buttons=list(buttons), align="center")


def help_message(_, page: int = 1, step: int = 0) -> InputRichMessage:
    sf = "1"
    numbers = list(range(1, 10) if page == 1 else range(10, 21))
    buttons = [
        RichMessageButton(
            text=f"{EMOJI[n - 1]} {_[f'H_B_{n}']}",
            callback_data=f"help_callback hb{n} {sf}",
            style=COLORS[(step + 1 + i % 3 + i // 3) % 3],
        )
        for i, n in enumerate(numbers)
    ]
    turn = (RichMessageButton(text="Next ➡️", callback_data=f"help_page 2 {sf}", style=COLORS[(step + 1) % 3])
            if page == 1 else
            RichMessageButton(text="⬅️ Back", callback_data=f"help_page 1 {sf}", style=COLORS[(step + 1) % 3]))
    return InputRichMessage(blocks=[
        _photo(),
        InputRichBlockParagraph(text="👆 Click the buttons below to get information about my commands."),
        InputRichBlockParagraph(text=RichTextItalic(text="⚙️ Note: All commands can be used with /")),
        *[_row(*buttons[i:i + 3]) for i in range(0, len(buttons), 3)],
        _row(turn),
        _row(
            RichMessageButton(text="🏠 Home", callback_data="settingsback_helper", style=COLORS[step % 3]),
            RichMessageButton(text="✖️ Close", callback_data="close", style=COLORS[(step + 2) % 3]),
        ),
    ])


def topic_message(text: str, page: int) -> InputRichMessage:
    return InputRichMessage(blocks=[
        InputRichBlockParagraph(text=_rich_text(text)),
        _row(
            RichMessageButton(text="⬅️ Back", callback_data=f"help_page {page} 1", style=ButtonStyle.PRIMARY),
            RichMessageButton(text="✖️ Close", callback_data="close", style=ButtonStyle.DANGER),
        ),
    ])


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


async def _rotate(chat_id: int, message_id: int, build):
    try:
        for step in range(1, COLOR_CHANGES + 1):
            await asyncio.sleep(COLOR_DELAY)
            await nand.edit_message_text(chat_id, message_id, rich_message=build(step))
    except Exception as e:  # deleted message or flood wait: stop
        print(f"[home] colour change stopped: {type(e).__name__}: {e}")
    finally:
        if _tasks.get(chat_id, (None,))[0] == message_id:
            _tasks.pop(chat_id, None)


def _start_colors(chat_id: int, message_id: int, build):
    stop_colors(chat_id)
    _tasks[chat_id] = (message_id, asyncio.create_task(_rotate(chat_id, message_id, build)))


async def send_home(chat_id: int, user, **kwargs):
    sent = await nand.send_rich_message(chat_id, home_message(user), **kwargs)
    _start_colors(chat_id, sent.id, lambda step: home_message(user, step))
    return sent


async def send_help(chat_id: int, _, page: int = 1, **kwargs):
    sent = await nand.send_rich_message(chat_id, help_message(_, page), **kwargs)
    _start_colors(chat_id, sent.id, lambda step: help_message(_, page, step))
    return sent


async def show(message, rich: InputRichMessage, build=None):
    """Edit a rich message in place; replace an ordinary one with a new rich message."""
    chat_id = message.chat.id
    stop_colors(chat_id)
    if getattr(message, "rich_message", None):
        await nand.edit_message_text(chat_id, message.id, rich_message=rich)
        message_id = message.id
    else:
        message_id = (await nand.send_rich_message(chat_id, rich)).id
        await message.delete()
    if build:
        _start_colors(chat_id, message_id, build)

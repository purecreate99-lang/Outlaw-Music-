import random

from pyrogram.enums import ButtonStyle
from pyrogram.types import InlineKeyboardButton

import config
from ShrutixMusic import nand

COLORS = (ButtonStyle.PRIMARY, ButtonStyle.SUCCESS, ButtonStyle.DANGER)


def _random_styles(count, blanks):
    blank_at = set(random.sample(range(count), blanks))
    colored = [i for i in range(count) if i not in blank_at]
    while True:
        picks = {i: random.choice(COLORS) for i in colored}
        if len(colored) < 3 or len(set(picks.values())) > 1:
            break
    return [picks.get(i, ButtonStyle.DEFAULT) for i in range(count)]


def start_panel(_):
    s = _random_styles(2, random.choice((0, 1)))
    buttons = [
        [
            InlineKeyboardButton(
                text=_["S_B_1"],
                url=f"https://t.me/{nand.username}?startgroup=true",
                style=s[0],
            ),
            InlineKeyboardButton(
                text=_["S_B_2"],
                url=config.SUPPORT_CHAT,
                style=s[1],
            ),
        ],
    ]
    return buttons


def private_panel(_, step=None):
    colors = (ButtonStyle.SUCCESS, ButtonStyle.PRIMARY, ButtonStyle.DANGER)
    if step is None:
        step = 0
    add, links, helper = (colors[(step + i) % 3] for i in range(3))
    return [
        [InlineKeyboardButton(text=_["S_B_3"], url=f"https://t.me/{nand.username}?startgroup=true", style=add)],
        [
            InlineKeyboardButton(text=_["S_B_2"], url=config.SUPPORT_CHAT, style=links),
            InlineKeyboardButton(text=_["S_B_6"], url=config.SUPPORT_CHANNEL, style=links),
        ],
        [InlineKeyboardButton(text=_["S_B_4"], callback_data="settings_back_helper", style=helper)],
    ]

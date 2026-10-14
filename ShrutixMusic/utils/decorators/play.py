import asyncio

from pyrogram.enums import ChatMemberStatus
from pyrogram.errors import (
    ChatAdminRequired,
    InviteRequestSent,
    UserAlreadyParticipant,
    UserNotParticipant,
)
from pyrogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from ShrutixMusic import YouTube, nand
from ShrutixMusic.misc import SUDOERS
from ShrutixMusic.utils.database import (
    get_assistant,
    get_cmode,
    get_lang,
    get_playmode,
    get_playtype,
    is_active_chat,
    is_maintenance,
)
from ShrutixMusic.utils.inline import botplaylist_markup
from config import PLAYLIST_IMG_URL, SUPPORT_CHAT, adminlist
from strings import get_string

links = {}


async def _bot_rights(chat_id):
    """Return dict: {'ban': bool, 'invite': bool} — ya False agar admin nahi."""
    try:
        me = await nand.get_chat_member(chat_id, nand.id)
        if me.status != ChatMemberStatus.ADMINISTRATOR:
            return False
        priv = getattr(me, "privileges", None)
        if not priv:
            return {"ban": False, "invite": False}
        return {
            "ban": bool(getattr(priv, "can_restrict_members", False)),
            "invite": bool(getattr(priv, "can_invite_users", False)),
        }
    except Exception:
        return False


async def _try_unban_assistant(chat_id, userbot, _):
    """Agar assistant banned hai aur bot ke paas ban rights hain to unban karo."""
    rights = await _bot_rights(chat_id)
    if not rights or not rights.get("ban"):
        return False, _["call_2"].format(
            nand.mention, userbot.id, userbot.name, userbot.username
        )
    try:
        await nand.unban_chat_member(chat_id, userbot.id)
        await asyncio.sleep(1)
        print(f"[AutoUnban] Assistant {userbot.id} unbanned in {chat_id}")
        return True, None
    except Exception as e:
        print(f"[AutoUnban] Failed in {chat_id}: {e}")
        return False, _["call_2"].format(
            nand.mention, userbot.id, userbot.name, userbot.username
        )


async def _join_assistant(chat_id, userbot, message, _):
    """Assistant ko join karwao + auto-approve join request."""
    if chat_id in links:
        invitelink = links[chat_id]
    else:
        if message.chat.username:
            invitelink = message.chat.username
            try:
                await userbot.resolve_peer(invitelink)
            except Exception:
                pass
        else:
            try:
                invitelink = await nand.export_chat_invite_link(chat_id)
            except ChatAdminRequired:
                return False, _["call_1"]
            except Exception as e:
                return False, _["call_3"].format(
                    nand.mention, type(e).__name__
                )

    if invitelink.startswith("https://t.me/+"):
        invitelink = invitelink.replace(
            "https://t.me/+", "https://t.me/joinchat/"
        )

    myu = await message.reply_text(_["call_4"].format(nand.mention))
    joined_ok = False

    try:
        await asyncio.sleep(1)
        await userbot.join_chat(invitelink)
        joined_ok = True

    except InviteRequestSent:
        # Bot ke paas invite rights hain to auto-approve
        rights = await _bot_rights(chat_id)
        if rights and rights.get("invite"):
            try:
                await asyncio.sleep(1)
                await nand.approve_chat_join_request(chat_id, userbot.id)
                print(
                    f"[AutoApprove] Approved assistant {userbot.id} in {chat_id}"
                )
                await asyncio.sleep(2)
                joined_ok = True
            except Exception as e:
                print(f"[AutoApprove] Failed in {chat_id}: {e}")
                return False, _["call_3"].format(
                    nand.mention, type(e).__name__
                )
        else:
            return False, _["call_3"].format(nand.mention, "NoInviteRights")

    except UserAlreadyParticipant:
        joined_ok = True

    except Exception as e:
        return False, _["call_3"].format(nand.mention, type(e).__name__)

    if not joined_ok:
        return False, None

    links[chat_id] = invitelink

    try:
        await userbot.resolve_peer(chat_id)
    except Exception:
        pass

    try:
        await myu.edit(_["call_5"].format(nand.mention))
    except Exception:
        pass

    return True, None


async def _ensure_assistant_ready(chat_id, userbot, message, _):
    """Full flow: check → unban → join."""
    # Step 1: Status check
    try:
        member = await nand.get_chat_member(chat_id, userbot.id)
    except ChatAdminRequired:
        return False, _["call_1"]
    except UserNotParticipant:
        # Assistant chat mein nahi hai — join karwao
        return await _join_assistant(chat_id, userbot, message, _)
    except Exception:
        return True, None  # kuch aur error, aage try karo

    # Step 2: Banned ya restricted hai?
    if member.status in (
        ChatMemberStatus.BANNED,
        ChatMemberStatus.RESTRICTED,
    ):
        ok, err = await _try_unban_assistant(chat_id, userbot, _)
        if not ok:
            return False, err
        # Unban ke baad join ensure karo
        await asyncio.sleep(1)
        try:
            await nand.get_chat_member(chat_id, userbot.id)
        except UserNotParticipant:
            return await _join_assistant(chat_id, userbot, message, _)
        except Exception:
            pass
        return True, None

    return True, None


def PlayWrapper(command):
    async def wrapper(client, message):
        language = await get_lang(message.chat.id)
        _ = get_string(language)

        if message.sender_chat:
            upl = InlineKeyboardMarkup(
                [
                    [
                        InlineKeyboardButton(
                            text="ʜᴏᴡ ᴛᴏ ғɪx ?",
                            callback_data="AnonymousAdmin",
                        ),
                    ]
                ]
            )
            return await message.reply_text(_["general_3"], reply_markup=upl)

        if await is_maintenance() is False:
            if message.from_user.id not in SUDOERS:
                return await message.reply_text(
                    text=f"{nand.mention} ɪs ᴜɴᴅᴇʀ ᴍᴀɪɴᴛᴇɴᴀɴᴄᴇ, ᴠɪsɪᴛ <a href={SUPPORT_CHAT}>sᴜᴘᴘᴏʀᴛ ᴄʜᴀᴛ</a> ғᴏʀ ᴋɴᴏᴡɪɴɢ ᴛʜᴇ ʀᴇᴀsᴏɴ.",
                    disable_web_page_preview=True,
                )

        try:
            await message.delete()
        except Exception:
            pass

        audio_telegram = (
            (message.reply_to_message.audio or message.reply_to_message.voice)
            if message.reply_to_message
            else None
        )
        video_telegram = (
            (message.reply_to_message.video or message.reply_to_message.document)
            if message.reply_to_message
            else None
        )
        url = await YouTube.url(message)

        if audio_telegram is None and video_telegram is None and url is None:
            if len(message.command) < 2:
                if "stream" in message.command:
                    return await message.reply_text(_["str_1"])
                buttons = botplaylist_markup(_)
                return await message.reply_photo(
                    photo=PLAYLIST_IMG_URL,
                    caption=_["play_18"],
                    reply_markup=InlineKeyboardMarkup(buttons),
                )

        if message.command[0][0] == "c":
            chat_id = await get_cmode(message.chat.id)
            if chat_id is None:
                return await message.reply_text(_["setting_7"])
            try:
                chat = await nand.get_chat(chat_id)
            except Exception:
                return await message.reply_text(_["cplay_4"])
            channel = chat.title
        else:
            chat_id = message.chat.id
            channel = None

        playmode = await get_playmode(message.chat.id)
        playty = await get_playtype(message.chat.id)

        if playty != "Everyone":
            if message.from_user.id not in SUDOERS:
                admins = adminlist.get(message.chat.id)
                if not admins:
                    return await message.reply_text(_["admin_13"])
                if message.from_user.id not in admins:
                    return await message.reply_text(_["play_4"])

        if message.command[0][0] == "v":
            video = True
        else:
            if "-v" in message.text:
                video = True
            else:
                video = True if message.command[0][1] == "v" else None

        if message.command[0][-1] == "e":
            if not await is_active_chat(chat_id):
                return await message.reply_text(_["play_16"])
            fplay = True
        else:
            fplay = None

        # 🆕 ASSISTANT READY CHECK
        if not await is_active_chat(chat_id):
            userbot = await get_assistant(chat_id)
            ok, err = await _ensure_assistant_ready(
                chat_id, userbot, message, _
            )
            if not ok:
                if err:
                    return await message.reply_text(err)
                return

        return await command(
            client,
            message,
            _,
            chat_id,
            video,
            channel,
            playmode,
            url,
            fplay,
        )

    return wrapper

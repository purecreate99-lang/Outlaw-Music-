import asyncio

from pyrogram import filters
from pyrogram.enums import ChatMemberStatus
from pyrogram.types import ChatJoinRequest

from ShrutixMusic import nand
from ShrutixMusic.core.userbot import assistants
from ShrutixMusic.core.call import Shruti

# Assistant client IDs cache (jo userbot.py se aate hain)
_assistant_ids = set()


def _get_assistant_ids():
    """Assistant user IDs return karo (cache ke saath)."""
    global _assistant_ids
    if _assistant_ids:
        return _assistant_ids

    # Har assistant se uska ID lo
    try:
        if nand and hasattr(nand, "id"):
            pass
    except Exception:
        pass

    from ShrutixMusic import userbot as ub
    for key in ("one", "two", "three", "four", "five"):
        client = getattr(ub, key, None)
        if client is None:
            continue
        try:
            me = client.me
            if me:
                _assistant_ids.add(me.id)
        except Exception:
            continue

    return _assistant_ids


async def _bot_rights(chat_id):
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


@nand.on_chat_join_request()
async def auto_approve_assistant(client, request: ChatJoinRequest):
    """
    Jab bhi koi join request aaye:
    1. Check karo ye assistant hai ya nahi
    2. Bot ke paas invite rights hain to approve karo
    """
    try:
        user_id = request.from_user.id
        chat_id = request.chat.id

        # Assistant IDs refresh karo (agar pehle se cache nahi)
        ids = _get_assistant_ids()

        # Agar list empty hai, dobara try karo (startup race)
        if not ids:
            await asyncio.sleep(1)
            global _assistant_ids
            _assistant_ids = set()
            ids = _get_assistant_ids()

        if user_id not in ids:
            return  # Normal user ka request — kuch na karo

        # Bot ke paas invite rights check
        rights = await _bot_rights(chat_id)
        if not rights or not rights.get("invite"):
            print(
                f"[JoinReq] Assistant {user_id} requested {chat_id}, "
                f"but bot lacks invite rights"
            )
            return

        # Approve karo
        try:
            await nand.approve_chat_join_request(chat_id, user_id)
            print(f"[JoinReq] Auto-approved assistant {user_id} in {chat_id}")
            await asyncio.sleep(1)
        except Exception as e:
            print(f"[JoinReq] Failed to approve {user_id} in {chat_id}: {e}")
            return

        # 🆕 Agar assistant pehle se banned tha to unban bhi kar do
        try:
            member = await nand.get_chat_member(chat_id, user_id)
            if member.status == ChatMemberStatus.BANNED:
                if rights.get("ban"):
                    await nand.unban_chat_member(chat_id, user_id)
                    print(
                        f"[JoinReq] Also unbanned assistant {user_id} in {chat_id}"
                    )
        except Exception:
            pass

    except Exception as e:
        print(f"[JoinReq] Handler error: {e}")


@nand.on_message(filters.command(["unbanassistant", "unbanassist"]) & filters.group)
async def force_unban_assistant(client, message):
    """Manual command: assistant ko force unban karo (SUDOERS only)."""
    from ShrutixMusic.misc import SUDOERS

    if message.from_user.id not in SUDOERS:
        return

    try:
        await message.delete()
    except Exception:
        pass

    rights = await _bot_rights(message.chat.id)
    if not rights or not rights.get("ban"):
        return await message.reply_text(
            "❌ ʙᴏᴛ ᴋᴇ ᴩᴀᴀs <b>ʙᴀɴ ᴜsᴇʀs</b> ʀɪɢʜᴛs ɴᴀʜɪ ʜᴀɪɴ."
        )

    from ShrutixMusic.utils.database import get_assistant

    userbot = await get_assistant(message.chat.id)
    try:
        await nand.unban_chat_member(message.chat.id, userbot.id)
        await message.reply_text(
            f"✅ ᴀssɪsᴛᴀɴᴛ ᴜɴʙᴀɴɴᴇᴅ: <a href='tg://user?id={userbot.id}'>{userbot.name}</a>"
        )
    except Exception as e:
        await message.reply_text(f"❌ ꜰᴀɪʟᴇᴅ: <code>{type(e).__name__}</code>")

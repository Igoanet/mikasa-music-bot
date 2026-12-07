# Copyright (c) 2025 Bobby Maharaj
# Licensed under the MIT License.
# This file is part of BobbyXMusic

import json
import os
import aiohttp
from pyrogram import types
from bobby import config

START_IMG_FILE_ID = "AgACAgQAAyEGAAMBBc0zVQACBSdq8UvK3kHxnjo5hnqxe7j2iNlHIAACEA5rG3aQiVOG1scuN2Og2AEAAwIAA3kAAz0E"


def _convert_markup(reply_markup):
    if not reply_markup:
        return None
    if hasattr(reply_markup, "inline_keyboard"):
        kb = []
        for row in reply_markup.inline_keyboard:
            r = []
            for b in row:
                item = {"text": b.text or "\u200b"}
                if b.url:
                    item["url"] = b.url
                elif b.callback_data:
                    item["callback_data"] = b.callback_data
                elif b.copy_text:
                    item["copy_text"] = {"text": b.copy_text.text}

                # Preserve button style and custom emoji
                if getattr(b, "icon_custom_emoji_id", None):
                    item["icon_custom_emoji_id"] = str(b.icon_custom_emoji_id)
                if getattr(b, "style", None):
                    item["style"] = getattr(b.style, "value", str(b.style).lower())
                r.append(item)
            kb.append(r)
        return {"inline_keyboard": kb}
    if isinstance(reply_markup, dict):
        return reply_markup
    return None


async def send_rich_message(
    chat_id: int | str,
    blocks: list[dict],
    reply_markup: types.InlineKeyboardMarkup | None = None,
    photo_path: str | None = None,
    message_effect_id: str | int | None = None,
) -> dict:
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/sendRichMessage"
    markup = _convert_markup(reply_markup)

    def _track_result(r):
        try:
            if isinstance(r, dict) and r.get("ok"):
                res = r.get("result", {})
                cid = (res.get("chat", {}) or {}).get("id") or chat_id
                mid = res.get("message_id")
                if cid and mid and int(cid) < 0:
                    from bobby.helpers.group_cleaner import track_group_message
                    track_group_message(int(cid), int(mid), 3600.0)
        except Exception:
            pass

    _pstr = str(photo_path) if photo_path else ""
    if _pstr and os.path.exists(_pstr) and os.path.getsize(_pstr) > 0:
        with open(_pstr, "rb") as _pf:
            _photo_bytes = _pf.read()
        _lower_p = _pstr.lower()
        _ctype = "image/png" if _lower_p.endswith(".png") else ("image/webp" if _lower_p.endswith(".webp") else "image/jpeg")
        data = aiohttp.FormData()
        data.add_field("chat_id", str(chat_id))
        data.add_field(
            "photo_file",
            _photo_bytes,
            filename=os.path.basename(_pstr),
            content_type=_ctype,
        )
        data.add_field("rich_message", json.dumps({"blocks": blocks}))
        if markup:
            data.add_field("reply_markup", json.dumps(markup))
        if message_effect_id:
            data.add_field("message_effect_id", str(message_effect_id))
        async with aiohttp.ClientSession() as session:
            async with session.post(url, data=data) as resp:
                res_data = await resp.json()
                _track_result(res_data)
                return res_data

    payload = {
        "chat_id": chat_id,
        "rich_message": {"blocks": blocks},
    }
    if markup:
        payload["reply_markup"] = markup
    if message_effect_id:
        payload["message_effect_id"] = str(message_effect_id)

    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as resp:
            res_data = await resp.json()
            _track_result(res_data)
            return res_data


async def edit_rich_message(
    chat_id: int | str,
    message_id: int,
    blocks: list[dict],
    reply_markup: types.InlineKeyboardMarkup | None = None,
) -> dict:
    url = f"https://api.telegram.org/bot{config.BOT_TOKEN}/editMessageText"
    payload = {
        "chat_id": chat_id,
        "message_id": message_id,
        "rich_message": {"blocks": blocks},
    }
    markup = _convert_markup(reply_markup)
    if markup:
        payload["reply_markup"] = markup

    async with aiohttp.ClientSession() as session:
        async with session.post(url, json=payload) as resp:
            res_data = await resp.json()
            if (
                isinstance(res_data, dict)
                and not res_data.get("ok")
                and "not modified" in str(res_data.get("description", "")).lower()
            ):
                return {"ok": True, "not_modified": True}
            return res_data


def get_start_chat_button_blocks(
    bot_user: str,
    support_channel: str,
    support_chat: str,
    photo_file_id: str | None = None,
    is_group: bool = False,
) -> list[dict]:
    if not support_channel.startswith("http"):
        support_channel = f"https://t.me/{support_channel.lstrip('@')}"

    owner_url = config.OWNER_CHAT or "https://t.me/RohanDevta"
    if not owner_url.startswith("http"):
        owner_url = f"https://t.me/{owner_url.lstrip('@')}"
    owner_handle = owner_url.rstrip("/").split("/")[-1]
    if not owner_handle.startswith("@"):
        owner_handle = f"@{owner_handle}"

    photo_id = photo_file_id or START_IMG_FILE_ID

    blocks = [
        {
            "type": "photo",
            "photo": {
                "type": "photo",
                "media": photo_id,
            },
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "6269555901628159084", "alternative_text": "🎧"},
                "  ",
                {
                    "type": "url",
                    "url": f"https://t.me/{bot_user}",
                    "text": "˹ᴍɪᴋᴀꜱᴀ 𓆩⚔️𓆪 ᴍᴜꜱɪᴄ♪",
                },
                "  ",
                {"type": "custom_emoji", "custom_emoji_id": "5316740183222140641", "alternative_text": "🕊️"},
                "\n\n",
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                "  ᴀᴅᴠᴀɴᴄᴇᴅ ᴍᴜsɪᴄ ᴘʟᴀʏᴇʀ ʙᴏᴛ ғᴏʀ ᴛᴇʟᴇɢʀᴀᴍ ɢʀᴏᴜᴘ ᴠɪᴅᴇᴏᴄʜᴀᴛs. ",
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "expandable_blockquote",
            "text": [
                {"type": "bold", "text": "ᴡʜʏ ᴄʜᴏᴏsᴇ ᴍɪᴋᴀsᴀ ᴍᴜsɪᴄ ?\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5893048571560726748", "alternative_text": "⚡️"},
                {"type": "bold", "text": "  ʟᴀɢ ғʀᴇᴇ — ᴜʟᴛʀᴀ-ғᴀsᴛ ʜǫ sᴛʀᴇᴀᴍɪɴɢ\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5902016123972358349", "alternative_text": "🛡"},
                {"type": "bold", "text": "  ɴᴏ ᴘʀᴏᴍᴏ & ᴀᴅs — 100% ᴄʟᴇᴀɴ & sᴘᴀᴍ ғʀᴇᴇ\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5893102202817352158", "alternative_text": "🕞"},
                {"type": "bold", "text": "  24×7 ᴜᴘᴛɪᴍᴇ — ɴᴏɴ-sᴛᴏᴘ sᴛᴀʙʟᴇ ᴘʟᴀʏʙᴀᴄᴋ\n\n"},
                {"type": "custom_emoji", "custom_emoji_id": "5895770017458294953", "alternative_text": "💫"},
                {"type": "bold", "text": "  ᴜɴᴍᴀᴛᴄʜᴇᴅ sᴏᴜɴᴅ — ᴄʀʏsᴛᴀʟ ᴄʟᴇᴀʀ sᴏᴜɴᴅ ᴀᴜᴅɪᴏ"},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5212982655343141065", "alternative_text": "🛡"},
                " ᴠɪsɪᴛ  ғᴏʀ ᴍᴏʀᴇ...",
            ],
        },
        {
            "type": "buttons",
            "buttons": [
                {
                    "style": "primary",
                    "url": owner_url,
                    "text": [
                        {
                            "type": "custom_emoji",
                            "custom_emoji_id": "5199612362021157840",
                            "alternative_text": "❄️",
                        },
                        "  Support Chat",
                    ],
                },
                {
                    "style": "primary",
                    "url": support_channel,
                    "text": [
                        {
                            "type": "custom_emoji",
                            "custom_emoji_id": "5398024200235529935",
                            "alternative_text": "❄️",
                        },
                        "  Support Channel",
                    ],
                },
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893402730268987918", "alternative_text": "🍀"},
                "  ",
                {"type": "bold", "text": "ᴜɴʟᴇᴀsʜ ᴍɪᴋᴀsᴀ ᴍᴜsɪᴄ ɪɴ ʏᴏᴜʀ ɢʀᴏᴜᴘ — ᴛᴀᴘ ʙᴇʟᴏᴡ ᴛᴏ ᴀᴅᴅ ᴍᴇ !"},
            ],
        },
    ]

    return blocks


def _cmd_item(emoji_id: str, fallback: str, desc: str) -> dict:
    return {
        "text": [
            {"type": "custom_emoji", "custom_emoji_id": emoji_id, "alternative_text": fallback},
            f" {desc}",
        ],
        "align": "left",
    }


def _cat_header(emoji_id: str, fallback: str, title: str) -> dict:
    return {
        "text": [
            {"type": "custom_emoji", "custom_emoji_id": emoji_id, "alternative_text": fallback},
            {"type": "bold", "text": f" {title}"},
        ],
        "is_header": True,
        "colspan": 2,
        "align": "left",
    }


# Paginated public /help pages (Staff & Owner commands are intentionally kept
# on dedicated separated views, never mixed into public Help pages).
_HELP_PAGES: list[dict] = [
    {
        "title": "PLAYBACK & CONTROLS",
        "tip": "PAGE 1/3  ·  PLAY MUSIC, VIDEO, CHANNEL STREAMS & LIVE CONTROLS.",
        "sections": [
            (
                "6269555901628159084", "🎧", "PLAY COMMANDS",
                [
                    ("/play", "5334665104677941170", "🎵", "Stream Audio In VC"),
                    ("/vplay", "5258234027046883085", "🎬", "Stream Video In VC"),
                    ("/playforce", "5893048571560726748", "⚡", "Force Immediate Audio"),
                    ("/vplayforce", "5372917041193828849", "🚀", "Force Immediate Video"),
                    ("/song", "5892966078123872045", "🎶", "Download Track Audio"),
                ],
            ),
            (
                "5258234027046883085", "💿", "STREAM CONTROLS",
                [
                    ("/pause", "5278619986238122736", "⏸", "Pause Current Stream"),
                    ("/resume", "6258076978759339419", "▶", "Resume Stream Playback"),
                    ("/skip", "6255624844491100107", "⏭", "Skip To Next Song"),
                    ("/stop", "5319109106793986870", "⏹", "Stop & Leave VC"),
                ],
            ),
        ],
    },
    {
        "title": "QUEUE, SEEK & ENGINES",
        "tip": "PAGE 2/3  ·  SEEKING, SPEED, QUEUE MIXING & SMART AUTOPLAY.",
        "sections": [
            (
                "5316575093269214796", "⏱", "SEEK, SPEED & LOOP",
                [
                    ("/seek", "5258113901106580375", "⏳", "Seek To Timestamp (sec)"),
                    ("/seekback", "6257833351034441574", "↩", "Seek Duration Back"),
                    ("/seekforth", "6258229583242333883", "↪", "Seek Duration Forward"),
                    ("/loop", "5292226786229236118", "🔁", "Loop Track Or Queue"),
                    ("/speed", "5893321843149902412", "✨", "Playback Speed (0.5x–2x)"),
                ],
            ),
            (
                "5892966078123872045", "🎶", "QUEUE & AUTOPLAY",
                [
                    ("/queue", "5895440460322706085", "📌", "View Queued Playlist"),
                    ("/shuffle", "5893494861612455015", "⭐", "Shuffle Queue Tracks"),
                    ("/export", "5213002459437342368", "💾", "Export Queue File"),
                    ("/import", "5902449142575141204", "🔗", "Import Saved Queue"),
                    ("/autoplay", "5893048571560726748", "⚡", "Toggle Smart Autoplay"),
                ],
            ),
        ],
    },
    {
        "title": "GROUP SETTINGS & TOOLS",
        "tip": "PAGE 3/3  ·  CHAT POLICY, VC CONTROLLERS, LANGUAGE & BOT HEALTH.",
        "sections": [
            (
                "5893161718179173515", "⚙️", "GROUP & ACCESS",
                [
                    ("/settings", "5893161718179173515", "⚙️", "Group Settings Panel"),
                    ("/playmode", "5902016123972358349", "🛡", "Admins / Everyone Mode"),
                    ("/vcmonitor", "5431374840332302296", "🔔", "VC Join Notice Toggle"),
                    ("/auth", "5316705578670636235", "👥", "Authorize VC Controllers"),
                    ("/unauth", "5893163582194978381", "❌", "Remove VC Controller"),
                    ("/authlist", "5902335789798265487", "👤", "List Auth Controllers"),
                    ("/admincache", "6257944822615641633", "🔄", "Refresh Admin Cache"),
                ],
            ),
            (
                "5895444149699612825", "📊", "SYSTEM & INFO",
                [
                    ("/lang", "5355051922862653659", "🤖", "Switch Bot Language"),
                    ("/ping", "5319164151094849427", "📶", "Check Latency & Uptime"),
                    ("/stats", "5895444149699612825", "📊", "Overall Bot Stats"),
                    ("/links", "5902449142575141204", "🔗", "Support & Owner Links"),
                ],
            ),
        ],
    },
]

_STAFF_SECTION = {
    "title": "STAFF COMMANDS",
    "tip": "SUDO & STAFF TOOLS  ·  SEPARATE FROM PUBLIC HELP.",
    "sections": [
        (
            "5902016123972358349", "🛡", "STAFF & MODERATION",
            [
                ("/activevc", "6246851227032753502", "🎙", "List Active Voice Chats"),
                ("/broadcast", "5431374840332302296", "🔔", "Global Broadcast"),
                ("/blacklist", "6258239736545021832", "🔒", "Blacklist User Or Chat"),
                ("/unblacklist", "5895514131896733546", "✅", "Unblacklist User / Chat"),
                ("/whitelist", "5895514131896733546", "✅", "Restore Restricted User"),
                ("/logs", "5895440460322706085", "📌", "Fetch Recent Bot Logs"),
                ("/restart", "5292226786229236118", "🔄", "Restart Bot Engine"),
            ],
        ),
    ],
}

_OWNER_SECTION = {
    "title": "OWNER COMMANDS",
    "tip": "BOT OWNER ONLY  ·  OPEN FULL DASHBOARD VIA OWNER PANEL.",
    "sections": [
        (
            "5893376775781617954", "👑", "OWNER CONSOLE & FLEET",
            [
                ("/owner", "5893376775781617954", "👑", "Open Interactive Owner Panel"),
                ("/manage", "5902016123972358349", "🛡", "Group Console (Link, Bans)"),
                ("/massban", "5453991094435997597", "⚔️", "Silent Mass-Ban Group"),
                ("/groups", "5316705578670636235", "👥", "List All Managed Groups"),
                ("/ginfo", "5895444149699612825", "📊", "Inspect Group Bot Rights"),
                ("/gsay", "5431374840332302296", "🔔", "Send Message As Bot"),
                ("/chatlink", "5902449142575141204", "🔗", "Export Group Invite Link"),
                ("/bans", "6258239736545021832", "🔒", "List Banned Members"),
                ("/unban", "5895514131896733546", "✅", "Unban Group Member"),
            ],
        ),
        (
            "5893161718179173515", "⚙️", "ASSISTANTS, SUDO & LOGS",
            [
                ("/accounts", "5355051922862653659", "🤖", "Manage Assistant Accounts"),
                ("/addsudo", "5893494861612455015", "⭐", "Add Bot Sudo User"),
                ("/delsudo", "5893163582194978381", "❌", "Remove Bot Sudo User"),
                ("/listsudo", "5316705578670636235", "👥", "List Bot Sudo Users"),
                ("/restrict", "6257963359694491109", "🔑", "Restrict User Globally"),
                ("/clean", "5904542823167824187", "🗑", "Clean Cache & Downloads"),
                ("/setlog", "5895440460322706085", "📌", "Bind / Test Log Channel"),
                ("/setsupport", "5902449142575141204", "🔗", "Update Support / Owner Links"),
            ],
        ),
    ],
}

HELP_PAGE_COUNT = len(_HELP_PAGES)


def _select_help_view(page: int = 1, section: str | None = None) -> tuple[dict, str]:
    if section == "owner":
        return _OWNER_SECTION, "OWNER COMMANDS"
    if section == "staff":
        return _STAFF_SECTION, "STAFF COMMANDS"
    idx = max(1, min(int(page or 1), HELP_PAGE_COUNT)) - 1
    return _HELP_PAGES[idx], f"HELP & COMMANDS · {idx + 1}/{HELP_PAGE_COUNT}"


def get_help_text(
    staff: bool = False,
    owner: bool = False,
    page: int = 1,
    section: str | None = None,
) -> str:
    """Clean HTML fallback matching the paginated rich-message Help view."""
    import html as _html
    spec, heading = _select_help_view(page=page, section=section)
    lines = [
        f'<tg-emoji emoji-id="5893494861612455015">⭐</tg-emoji>  <b>{heading}</b>',
        "",
        f'<blockquote><tg-emoji emoji-id="5893321843149902412">✨</tg-emoji>  <b>{spec["tip"]}</b></blockquote>',
        "",
    ]
    for sec_eid, sec_fb, sec_title, items in spec["sections"]:
        lines.append(f'<tg-emoji emoji-id="{sec_eid}">{sec_fb}</tg-emoji>  <b>{sec_title}</b>')
        lines.append("<blockquote expandable>")
        for cmd, eid, fb, desc in items:
            lines.append(
                f'<code>{_html.escape(cmd):<12}</code>  <tg-emoji emoji-id="{eid}">{fb}</tg-emoji>  {_html.escape(desc)}'
            )
        lines.append("</blockquote>")
        lines.append("")
    return "\n".join(lines).strip()


def get_help_menu_blocks(
    staff: bool = False,
    owner: bool = False,
    photo_file_id: str | None = None,
    page: int = 1,
    section: str | None = None,
) -> list[dict]:
    """Paginated Help & Commands Rich Message (Owner/Staff stay separated)."""
    spec, heading = _select_help_view(page=page, section=section)
    cells = []
    for sec_eid, sec_fb, sec_title, items in spec["sections"]:
        cells.append([_cat_header(sec_eid, sec_fb, sec_title)])
        for cmd, eid, fb, desc in items:
            cells.append([
                {"text": [{"type": "code", "text": cmd}], "align": "left"},
                _cmd_item(eid, fb, desc),
            ])

    photo_id = photo_file_id or START_IMG_FILE_ID
    blocks = [
        {
            "type": "photo",
            "photo": {
                "type": "photo",
                "media": photo_id,
            },
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893494861612455015", "alternative_text": "⭐"},
                "  ",
                {"type": "bold", "text": heading},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "expandable_blockquote",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                "  ",
                {"type": "bold", "text": spec["tip"]},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "table",
            "is_bordered": True,
            "is_striped": True,
            "cells": cells,
        },
    ]
    return blocks


def get_playback_blocks(
    clean_track: str,
    track_url: str,
    duration: str,
    user_name: str,
    support_chat: str,
    support_channel: str,
    has_photo: bool = False,
    photo_file_id: str | None = None,
) -> list[dict]:
    blocks = []
    if has_photo:
        blocks.append({
            "type": "photo",
            "photo": {
                "type": "photo",
                "media": photo_file_id or "attach://photo_file",
            },
        })
    elif photo_file_id:
        blocks.append({
            "type": "photo",
            "photo": {
                "type": "photo",
                "media": photo_file_id,
            },
        })

    blocks.extend([
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "6269555901628159084", "alternative_text": "🎧"},
                "  ",
                {"type": "bold", "text": "˹ᴍɪᴋᴀꜱᴀ 𓆩⚔️𓆪 ᴍᴜꜱɪᴄ♪"},
                "  ",
                {"type": "custom_emoji", "custom_emoji_id": "5316740183222140641", "alternative_text": "🕊️"},
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "expandable_blockquote",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893321843149902412", "alternative_text": "✨"},
                "  ",
                {"type": "bold", "text": "ᴛʀᴀᴄᴋ : "},
                {"type": "url", "url": track_url, "text": clean_track},
                "\n\u2800\n",
                {"type": "custom_emoji", "custom_emoji_id": "5316575093269214796", "alternative_text": "⏰"},
                "  ",
                {"type": "bold", "text": "ᴅᴜʀᴀᴛɪᴏɴ : "},
                duration,
                "\n\u2800\n",
                {"type": "custom_emoji", "custom_emoji_id": "5902335789798265487", "alternative_text": "👤"},
                "  ",
                {"type": "bold", "text": "ʀᴇǫᴜᴇsᴛᴇᴅ ʙʏ : "},
                user_name,
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5212982655343141065", "alternative_text": "🛡"},
                "  ",
                {"type": "bold", "text": "ɪғ ʏᴏᴜ ғᴏᴜɴᴅ ᴀɴʏ ɪssᴜᴇ ʀᴇᴘᴏʀᴛ ɪᴍᴍᴇᴅɪᴀᴛᴇʟʏ :"},
            ],
        },
        {
            "type": "buttons",
            "buttons": [
                {
                    "style": "primary",
                    "url": support_chat,
                    "text": [
                        {
                            "type": "custom_emoji",
                            "custom_emoji_id": "5199612362021157840",
                            "alternative_text": "❄️",
                        },
                        "  Support Chat",
                    ],
                },
                {
                    "style": "primary",
                    "url": support_channel,
                    "text": [
                        {
                            "type": "custom_emoji",
                            "custom_emoji_id": "5398024200235529935",
                            "alternative_text": "❄️",
                        },
                        "  Support Channel",
                    ],
                },
            ],
        },
        {
            "type": "paragraph",
            "text": ["\u2800"],
        },
        {
            "type": "paragraph",
            "text": [
                {"type": "custom_emoji", "custom_emoji_id": "5893402730268987918", "alternative_text": "🍀"},
                "  ",
                {"type": "bold", "text": "ᴜsᴇ ᴛʜᴇ ᴄᴏɴᴛʀᴏʟ ʙᴜᴛᴛᴏɴs ʙᴇʟᴏᴡ ᴛᴏ ᴍᴀɴᴀɢᴇ ᴘʟᴀʏ"},
            ],
        },
    ])
    return blocks


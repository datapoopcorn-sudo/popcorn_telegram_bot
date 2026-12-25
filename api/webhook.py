import html
import json
import os
import re
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
SUPABASE_PROJECT_ID = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
SUPABASE_API_KEY = os.environ.get("SUPABASE_API_KEY", "").strip()

BOT_USERNAME = os.environ.get("BOT_USERNAME", "popcorn_and_watch_bot").strip().lstrip("@")

def share_url(payload: str) -> str:
    return f"https://t.me/{BOT_USERNAME}?start={quote(payload)}" if BOT_USERNAME else ""


TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
SUPABASE_REST = (
    f"https://{SUPABASE_PROJECT_ID}.supabase.co/rest/v1"
    if SUPABASE_PROJECT_ID
    else ""
)

WEBAPP_BASE_URL = os.environ.get(
    "WEBAPP_BASE_URL", "https://popcorn-telegram-bot.vercel.app"
).rstrip("/")

ADMIN_CHAT_ID = os.environ.get("ADMIN_CHAT_ID", "").strip()
NEWS_CHANNEL_ID = os.environ.get("NEWS_CHANNEL_ID", "").strip()

NEWS_CHANNEL_URL = os.environ.get("NEWS_CHANNEL_URL", "").strip()
SUPPORT_USERNAME = "itsEL3OMDA"

DISCLAIMER_TEXT = (
    "⚠️ <b>إخلاء مسؤولية</b>\n\n"
    "هذا البوت مجرد أداة بحث وفهرسة لمعلومات وروابط متاحة للعامة، ولا يرفع أو يستضيف أي محتوى بنفسه.\n"
    "بصفتي مسلماً، أبرئ ذمتي أمام الله من أي استخدام خاطئ أو مشاهدة لمحتوى غير مناسب أو محرّم، "
    "وتقع المسؤولية الكاملة على عاتق كل مستخدم فيما يختار مشاهدته أو تحميله."
)


def is_admin(chat_id: int) -> bool:
    if not ADMIN_CHAT_ID or not chat_id:
        return False
    admin_ids = {x.strip() for x in ADMIN_CHAT_ID.split(",") if x.strip()}
    return str(int(chat_id)) in admin_ids


def send_share_link_message(chat_id: int, payload_code: str, label: str = "العمل"):
    url = share_url(payload_code)
    if not url:
        send_message(chat_id, "❌ تعذر إنشاء رابط المشاركة.", delete_prev=False)
        return
    text = (
        f"🔗 <b>رابط مشاركة {esc(label)}:</b>\n"
        f"<code>{esc(url)}</code>\n\n"
        "اضغط على الرابط لنسخه أو أعد توجيه الرسالة."
    )
    send_message(chat_id, text, delete_prev=False)

HEADERS_SB = {
    "apikey": SUPABASE_API_KEY,
    "Authorization": f"Bearer {SUPABASE_API_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

DRAMA_PROJECT_ID = os.environ.get("DRAMA_PROJECT_ID", "ezbryqcjdxtrdldzicdr").strip()
DRAMA_API_KEY = os.environ.get(
    "DRAMA_API_KEY",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImV6YnJ5cWNqZHh0cmRsZHppY2RyIiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc5Nzg1MDI1MywiZXhwIjoyMTEzNDI2MjUzfQ.Goq-y4tXOUvL7uUICDv8cvSv333FZfOoiSFoCcV9hHs",
).strip()
DRAMA_REST = f"https://{DRAMA_PROJECT_ID}.supabase.co/rest/v1" if DRAMA_PROJECT_ID else ""

HEADERS_DRAMA = {
    "apikey": DRAMA_API_KEY,
    "Authorization": f"Bearer {DRAMA_API_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

PAGE_SIZE = 10
MEMORY_MODES = {}

DRAMA_SEARCH_STATE = {}  # {chat_id: {"section": "all|ar|hi|tr", "lang": "all|مترجم|مدبلج"}}

GENRE_CATEGORIES = [
    ("Action", "أكشن"),
    ("Comedy", "كوميدي"),
    ("Drama", "دراما"),
    ("Horror", "رعب"),
    ("Thriller", "إثارة وغموض"),
    ("Sci-Fi", "خيال علمي"),
    ("Adventure", "مغامرات"),
    ("Animation", "أنمي / رسوم متحركة"),
    ("Romance", "رومانسي"),
    ("Crime", "جريمة"),
    ("Family", "عائلي"),
    ("Fantasy", "فانتازيا"),
]

LANGUAGE_OPTIONS = [
    ("English", "الإنجليزية"),
    ("Arabic", "العربية"),
    ("Hindi", "الهندية"),
    ("Turkish", "التركية"),
    ("Korean", "الكورية"),
    ("Japanese", "اليابانية"),
    ("Spanish", "الإسبانية"),
    ("French", "الفرنسية"),
]


# ==========================================
# الشبكة وتليجرام
# ==========================================

import time

RECENT_CLICKS = {}
RECENT_MESSAGES = {}

def delete_message(chat_id: int, message_id: int):
    if not chat_id or not message_id:
        return
    tg_post("deleteMessage", {"chat_id": chat_id, "message_id": message_id})


def reply_home_keyboard() -> dict:
    return {
        "keyboard": [[{"text": "🏠 القائمة الرئيسية"}]],
        "resize_keyboard": True,
        "is_persistent": True,
    }

def is_duplicate_action(key: str, cooldown_sec: float = 1.4) -> bool:
    now = time.monotonic()
    last = RECENT_CLICKS.get(key, 0.0)
    if now - last < cooldown_sec:
        return True
    RECENT_CLICKS[key] = now
    if len(RECENT_CLICKS) > 2000:
        cutoff = now - 30.0
        for k in [k for k, ts in RECENT_CLICKS.items() if ts < cutoff]:
            RECENT_CLICKS.pop(k, None)
    return False

def http_json_request(method: str, url: str, payload: dict = None, extra_headers: dict = None):
    if not url:
        return None
    headers = {"User-Agent": "FasharBot/3.0"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)

    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=12) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except (HTTPError, URLError, Exception) as e:
        print(f"HTTP {method} Error ({url}):", e)
        return None


def tg_post(method: str, payload: dict):
    if not TG_API:
        return None
    return http_json_request("POST", f"{TG_API}/{method}", payload=payload)


def sb_post(path: str, payload: dict):
    if not SUPABASE_REST or not SUPABASE_API_KEY:
        return None
    return http_json_request(
        "POST",
        f"{SUPABASE_REST}{path}",
        payload=payload,
        extra_headers=HEADERS_SB,
    )


def sb_patch(path: str, payload: dict):
    if not SUPABASE_REST or not SUPABASE_API_KEY:
        return None
    return http_json_request(
        "PATCH",
        f"{SUPABASE_REST}{path}",
        payload=payload,
        extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
    )

def send_message(
    chat_id: int,
    text: str,
    reply_markup: dict = None,
    message_id: int = None,
    delete_prev: bool = True,
):
    if not chat_id or not text:
        return

    if len(text) > 4000:
        text = text[:3997] + "..."

    prev_id = message_id or RECENT_MESSAGES.get(chat_id)
    if delete_prev and prev_id:
        delete_message(chat_id, prev_id)

    payload = {
        "chat_id": int(chat_id),
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
        "reply_markup": reply_home_keyboard(),
    }
    if reply_markup and isinstance(reply_markup, dict) and reply_markup.get("inline_keyboard"):
        payload["reply_markup"] = reply_markup
        
    res = tg_post("sendMessage", payload)
    if res and res.get("ok") and isinstance(res.get("result"), dict):
        new_mid = res["result"].get("message_id")
        if new_mid:
            RECENT_MESSAGES[chat_id] = new_mid
        return

    # محاولة احتياطية بدون parse_mode لو النص فيه رموز تسبب 400 مع HTML
    fallback_payload = {
        "chat_id": int(chat_id),
        "text": text,
        "disable_web_page_preview": True,
    }
    if "reply_markup" in payload:
        fallback_payload["reply_markup"] = payload["reply_markup"]

    res2 = tg_post("sendMessage", fallback_payload)
    if res2 and res2.get("ok") and isinstance(res2.get("result"), dict):
        new_mid = res2["result"].get("message_id")
        if new_mid:
            RECENT_MESSAGES[chat_id] = new_mid


def send_photo(
    chat_id: int,
    photo_url: str,
    caption: str,
    reply_markup: dict = None,
    message_id: int = None,
    delete_prev: bool = True,
):
    if not chat_id:
        return

    safe_caption = caption or ""
    if len(safe_caption) > 1015:
        safe_caption = safe_caption[:1012] + "..."

    prev_id = message_id or RECENT_MESSAGES.get(chat_id)
    if delete_prev and prev_id:
        delete_message(chat_id, prev_id)

    valid_photo = bool(photo_url and str(photo_url).strip().startswith(("http://", "https://")))
    if valid_photo:
        payload = {
            "chat_id": int(chat_id),
            "photo": str(photo_url).strip(),
            "caption": safe_caption,
            "parse_mode": "HTML",
            "reply_markup": reply_home_keyboard(),
        }
        if reply_markup and isinstance(reply_markup, dict) and reply_markup.get("inline_keyboard"):
            payload["reply_markup"] = reply_markup

        res = tg_post("sendPhoto", payload)
        if res and res.get("ok") and isinstance(res.get("result"), dict):
            new_mid = res["result"].get("message_id")
            if new_mid:
                RECENT_MESSAGES[chat_id] = new_mid
            return

    send_message(
        int(chat_id),
        safe_caption,
        reply_markup=reply_markup,
        delete_prev=False,
    )


def answer_callback(callback_id: str, text: str = ""):
    payload = {"callback_query_id": callback_id}
    if text:
        payload["text"] = text[:190]
    tg_post("answerCallbackQuery", payload)


USED_CALLBACKS = {}


def clear_message_markup(chat_id: int, message_id: int):
    if not chat_id or not message_id:
        return
    tg_post(
        "editMessageReplyMarkup",
        {
            "chat_id": int(chat_id),
            "message_id": int(message_id),
            "reply_markup": {"inline_keyboard": []},
        },
    )


def consume_button_once(callback_id: str, chat_id: int, message_id: int, data: str, persist_db: bool = True) -> bool:
    """
    يرجع True لو الضغطة جديدة ومسموح تنفيذها،
    ويرجع False لو الزر اتضغط عليه قبل كده على نفس الرسالة أو نفس callback_id.
    """
    now = time.monotonic()
    # تنظيف الكاش المحلي القديم كل فترة
    if len(USED_CALLBACKS) > 4000:
        cutoff = now - 3600.0
        for k, ts in [item for item in USED_CALLBACKS.items() if item[1] < cutoff]:
            USED_CALLBACKS.pop(k, None)

    cb_unique = f"cbid:{callback_id}"
    btn_unique = f"btn:{int(chat_id)}:{int(message_id or 0)}:{data}"

    if cb_unique in USED_CALLBACKS or btn_unique in USED_CALLBACKS:
        return False

    USED_CALLBACKS[cb_unique] = now
    USED_CALLBACKS[btn_unique] = now

    if persist_db and SUPABASE_REST and SUPABASE_API_KEY:
        safe_key = quote(btn_unique[:180])
        existing = sb_get(f"/bot_used_callbacks?select=callback_key&callback_key=eq.{safe_key}&limit=1")
        if existing:
            return False
        http_json_request(
            "POST",
            f"{SUPABASE_REST}/bot_used_callbacks",
            payload={
                "callback_key": btn_unique[:180],
                "chat_id": int(chat_id),
            },
            extra_headers={**HEADERS_SB, "Prefer": "resolution=ignore-duplicates,return=minimal"},
        )

    return True

def build_franchise_buttons(franchises: list, is_drama: bool = False, subscribed_ids: set = None) -> list:
    subscribed_ids = subscribed_ids or set()
    rows = []
    for f in franchises:
        fid = int(f["id"])
        title = (f.get("title") or "سلسلة").strip()
        is_sub = fid in subscribed_ids

        url = (
            f"{WEBAPP_BASE_URL}/franchise.html?source=drama&id={fid}"
            if is_drama
            else f"{WEBAPP_BASE_URL}/franchise.html?id={fid}"
        )
        sub_cb = f"drm_frsub_{fid}" if is_drama else f"frsub_{fid}"
        sub_txt = "🔕 إلغاء المتابعة" if is_sub else "🔔 متابعة"

        rows.append([
            {"text": f"🎬 {title}", "web_app": {"url": url}},
            {"text": sub_txt, "callback_data": sub_cb},
        ])
    return rows

def get_user_franchise_sub_ids(chat_id: int, is_drama: bool = False) -> set:
    cid = int(chat_id)
    if is_drama:
        rows = drama_get(f"/drama_franchise_subscriptions?select=franchise_id&chat_id=eq.{cid}")
    else:
        rows = sb_get(f"/franchise_subscriptions?select=franchise_id&chat_id=eq.{cid}")
    return {int(r["franchise_id"]) for r in rows if r.get("franchise_id") is not None}



# ==========================================
# النصوص والأسماء الإنجليزية والتصنيفات
# ==========================================
def esc(val) -> str:
    if val is None:
        return ""
    return html.escape(str(val).strip())


def has_english(text: str) -> bool:
    return bool(re.search(r"[A-Za-z]", text or ""))


def pick_english_title(row: dict, kind: str = "movie") -> str:
    """يرجع الاسم الإنجليزي دائماً"""
    if kind == "movie":
        candidates = [row.get("title_en"), row.get("scraped_title")]
    else:
        candidates = [row.get("title_en"), row.get("parsed_title")]

    for c in candidates:
        if c and str(c).strip() and has_english(str(c)):
            return str(c).strip()

    for c in candidates:
        if c and str(c).strip():
            return str(c).strip()

    return "Untitled"


def make_media_key(row: dict, kind: str) -> str:
    title = re.sub(r"[^a-z0-9]+", "-", pick_english_title(row, kind).lower()).strip("-")
    yr = str(row.get("year") or row.get("scraped_year") or row.get("release_year") or "").strip()
    return f"{kind}:{title}:{yr}"[:120]


def pick_basic_or_tmdb(row: dict, basic_keys: list[str], tmdb_keys: list[str], default=""):
    """يعرض البيانات الأساسية أولاً، ولو مش موجودة يرجع لبيانات TMDB"""
    for k in basic_keys:
        val = row.get(k)
        if val is not None and str(val).strip() != "" and str(val).strip() != "[]":
            return val
    for k in tmdb_keys:
        val = row.get(k)
        if val is not None and str(val).strip() != "" and str(val).strip() != "[]":
            return val
    return default


def format_category_ar(raw_val) -> str:
    if not raw_val:
        return "غير محدد"
    parts = []
    if isinstance(raw_val, list):
        parts = [str(x).strip() for x in raw_val if str(x).strip()]
    else:
        parts = [x.strip() for x in re.split(r"[,،/|+]+", str(raw_val)) if x.strip()]

    mapping = {eng.lower(): ar for eng, ar in GENRE_CATEGORIES}
    mapping.update({
        "action & adventure": "أكشن ومغامرات",
        "sci-fi & fantasy": "خيال علمي وفانتازيا",
        "science fiction": "خيال علمي",
        "mystery": "غموض",
        "war": "حرب",
        "history": "تاريخي",
        "western": "ويسترن",
        "documentary": "وثائقي",
        "music": "موسيقي",
    })

    out = []
    for p in parts:
        ar = mapping.get(p.lower(), p)
        if ar not in out:
            out.append(ar)
    return "، ".join(out) if out else "غير محدد"


def format_cast(cast_data) -> str:
    if not cast_data:
        return ""
    items = cast_data
    if isinstance(cast_data, str):
        try:
            items = json.loads(cast_data)
        except Exception:
            return cast_data.strip()
    if not isinstance(items, list):
        return ""

    names = []
    for actor in items[:8]:
        if isinstance(actor, dict):
            name = (actor.get("name") or "").strip()
            role = (actor.get("character") or "").strip()
            if name:
                names.append(f"{name} ({role})" if role else name)
        elif isinstance(actor, str) and actor.strip():
            names.append(actor.strip())
    return "، ".join(names)


def normalize_query(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"[ىي]", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"[^\w\s\u0600-\u06FF-]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def build_ilike_tokens(query: str) -> list[str]:
    norm = normalize_query(query)
    raw = (query or "").strip()
    tokens = []
    for c in [raw, norm] + norm.split(" "):
        c = c.strip()
        if len(c) >= 2 and c not in tokens:
            tokens.append(c)
    return tokens[:4]


# ==========================================
# Supabase والمستخدمون والمتابعة
# ==========================================
def sb_get(path: str) -> list:
    if not SUPABASE_REST or not SUPABASE_API_KEY:
        return []
    res = http_json_request("GET", f"{SUPABASE_REST}{path}", extra_headers=HEADERS_SB)
    return res if isinstance(res, list) else []

from datetime import datetime, timezone
def register_or_touch_user(chat_id: int, username: str = "", first_name: str = ""):
    existed = bool(sb_get(f"/bot_users?select=chat_id&chat_id=eq.{int(chat_id)}&limit=1"))
    now_iso = datetime.now(timezone.utc).isoformat()
    payload = {
        "chat_id": int(chat_id),
        "username": username or None,
        "first_name": first_name or None,
        "last_seen": now_iso,
    }
    http_json_request(
        "POST",
        f"{SUPABASE_REST}/bot_users?on_conflict=chat_id",
        payload=payload,
        extra_headers={**HEADERS_SB, "Prefer": "resolution=merge-duplicates,return=minimal"},
    )
    if not existed and ADMIN_CHAT_ID:
        uname = f"@{esc(username)}" if username else "بدون يوزر"
        fname = esc(first_name or "مستخدم")
        for aid in [x.strip() for x in ADMIN_CHAT_ID.split(",") if x.strip()]:
            tg_post("sendMessage", {
                "chat_id": int(aid),
                "text": f"🆕 <b>مستخدم جديد دخل البوت</b>\n👤 الاسم: <b>{fname}</b>\n🔗 اليوزر: {uname}\n🆔 ID: <code>{int(chat_id)}</code>",
                "parse_mode": "HTML",
            })


def get_user_mode(chat_id: int) -> str:
    rows = sb_get(f"/bot_users?select=search_mode&chat_id=eq.{chat_id}&limit=1")
    if rows and rows[0].get("search_mode"):
        mode = rows[0]["search_mode"]
        MEMORY_MODES[chat_id] = mode
        return mode
    return MEMORY_MODES.get(chat_id, "all")


def set_user_mode(chat_id: int, mode: str):
    MEMORY_MODES[chat_id] = mode
    http_json_request(
        "PATCH",
        f"{SUPABASE_REST}/bot_users?chat_id=eq.{chat_id}",
        payload={"search_mode": mode},
        extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
    )


def is_subscribed(chat_id: int, media_type: str, media_key: str) -> bool:
    clean_key = (media_key or "").strip()
    if not clean_key:
        return False
    ek = quote(clean_key)
    rows = sb_get(
        f"/bot_subscriptions?select=id&chat_id=eq.{int(chat_id)}"
        f"&media_type=eq.{media_type}&media_key=eq.{ek}&limit=1"
    )
    return bool(rows)


def toggle_subscription(chat_id: int, media_type: str, media_key: str, title_en: str, state_tag: str = "") -> bool:
    """يرجع True لو بقى متابع، وFalse لو ألغى المتابعة"""
    register_or_touch_user(chat_id)
    clean_key = (media_key or title_en or "").strip()
    if not clean_key:
        return False

    ek = quote(clean_key)
    existing = sb_get(
        f"/bot_subscriptions?select=id&chat_id=eq.{int(chat_id)}"
        f"&media_type=eq.{media_type}&media_key=eq.{ek}&limit=1"
    )
    if existing:
        http_json_request(
            "DELETE",
            f"{SUPABASE_REST}/bot_subscriptions?chat_id=eq.{int(chat_id)}"
            f"&media_type=eq.{media_type}&media_key=eq.{ek}",
            extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
        )
        return False

    res = http_json_request(
        "POST",
        f"{SUPABASE_REST}/bot_subscriptions",
        payload={
            "chat_id": int(chat_id),
            "media_type": media_type,
            "media_key": clean_key,
            "title_en": title_en,
            "last_known_state": state_tag,
        },
        extra_headers={**HEADERS_SB, "Prefer": "resolution=ignore-duplicates,return=representation"},
    )
    if res is None:
        print(f"[SUBSCRIPTION ERROR] failed to insert for chat_id={chat_id}, key={clean_key}")
        return False
    return True



def get_user_subscriptions(chat_id: int) -> list:
    rows = sb_get(
        f"/bot_subscriptions?select=id,media_type,media_key,title_en,last_known_state"
        f"&chat_id=eq.{int(chat_id)}&order=id.desc&limit=30"
    )
    return rows if isinstance(rows, list) else []

def drama_get(path: str) -> list:
    if not DRAMA_REST or not DRAMA_API_KEY:
        return []
    res = http_json_request("GET", f"{DRAMA_REST}{path}", extra_headers=HEADERS_DRAMA)
    return res if isinstance(res, list) else []


def drama_post(path: str, payload: dict):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return None
    return http_json_request("POST", f"{DRAMA_REST}{path}", payload=payload, extra_headers=HEADERS_DRAMA)


def drama_patch(path: str, payload: dict):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return None
    return http_json_request(
        "PATCH",
        f"{DRAMA_REST}{path}",
        payload=payload,
        extra_headers={**HEADERS_DRAMA, "Prefer": "return=minimal"},
    )


def drama_delete(path: str):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return None
    return http_json_request(
        "DELETE",
        f"{DRAMA_REST}{path}",
        extra_headers={**HEADERS_DRAMA, "Prefer": "return=minimal"},
    )


def sb_delete(path: str):
    if not SUPABASE_REST or not SUPABASE_API_KEY:
        return None
    return http_json_request(
        "DELETE",
        f"{SUPABASE_REST}{path}",
        extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
    )

def edit_message_reply_markup(chat_id: int, message_id: int, reply_markup: dict):
    if not chat_id or not message_id:
        return None
    return tg_post(
        "editMessageReplyMarkup",
        {
            "chat_id": int(chat_id),
            "message_id": int(message_id),
            "reply_markup": reply_markup,
        },
    )


def set_drama_state(chat_id: int, section: str = None, lang: str = None):
    cur = DRAMA_SEARCH_STATE.get(chat_id, {"section": "all", "lang": "all"})
    if section is not None:
        cur["section"] = section
    if lang is not None:
        cur["lang"] = lang
    DRAMA_SEARCH_STATE[chat_id] = cur


def get_drama_state(chat_id: int) -> dict:
    return DRAMA_SEARCH_STATE.get(chat_id, {"section": "all", "lang": "all"})

def pick_drama_title(s: dict) -> str:
    for k in ("title_ar", "parsed_title", "title_en"):
        v = (s.get(k) or "").strip()
        if v:
            return v
    return "بدون عنوان"


def pick_drama_story(s: dict) -> str:
    for k in ("story_ar", "story", "story_en"):
        v = (s.get(k) or "").strip()
        if v:
            return v
    return "لا يتوفر وصف حالياً."


def toggle_franchise_sub(chat_id: int, franchise_id: int, is_drama: bool = False) -> bool:
    cid = int(chat_id)
    fid = int(franchise_id)

    if is_drama:
        existing = drama_get(
            f"/drama_franchise_subscriptions?select=id&chat_id=eq.{cid}&franchise_id=eq.{fid}&limit=1"
        )
        if existing:
            drama_delete(
                f"/drama_franchise_subscriptions?chat_id=eq.{cid}&franchise_id=eq.{fid}"
            )
            return False

        items = drama_get(f"/series_franchise_items?select=id&franchise_id=eq.{fid}")
        drama_post(
            "/drama_franchise_subscriptions?on_conflict=chat_id,franchise_id",
            {
                "chat_id": cid,
                "franchise_id": fid,
                "last_known_count": len(items),
            },
        )
        return True

    existing = sb_get(
        f"/franchise_subscriptions?select=id&chat_id=eq.{cid}&franchise_id=eq.{fid}&limit=1"
    )
    if existing:
        sb_delete(f"/franchise_subscriptions?chat_id=eq.{cid}&franchise_id=eq.{fid}")
        return False

    items = sb_get(f"/franchise_items?select=id&franchise_id=eq.{fid}")
    sb_post(
        "/franchise_subscriptions?on_conflict=chat_id,franchise_id",
        {
            "chat_id": cid,
            "franchise_id": fid,
            "last_known_count": len(items),
        },
    )
    return True


def notify_franchise_subscribers(is_drama: bool = False) -> int:
    notified = 0

    if is_drama:
        subs = drama_get(
            "/drama_franchise_subscriptions?select=id,chat_id,franchise_id,last_known_count&limit=500"
        )
        for sub in subs:
            fid = int(sub["franchise_id"])
            items = drama_get(f"/series_franchise_items?select=id&franchise_id=eq.{fid}")
            cur_cnt = len(items)
            prev_cnt = int(sub.get("last_known_count") or 0)
            if cur_cnt <= prev_cnt:
                continue

            frs = drama_get(f"/series_franchises?select=title&id=eq.{fid}&limit=1")
            title = frs[0].get("title") if frs else f"#{fid}"
            url = f"{WEBAPP_BASE_URL}/franchise.html?source=drama&id={fid}"

            send_message(
                sub["chat_id"],
                f"🗂 <b>تمت إضافة عمل جديد إلى السلسلة:</b>\n<b>{esc(title)}</b>",
                reply_markup={
                    "inline_keyboard": [
                        [{"text": "🎬 فتح السلسلة", "web_app": {"url": url}}]
                    ]
                },
            )
            drama_patch(
                f"/drama_franchise_subscriptions?id=eq.{int(sub['id'])}",
                {"last_known_count": cur_cnt},
            )
            notified += 1
        return notified

    subs = sb_get(
        "/franchise_subscriptions?select=id,chat_id,franchise_id,last_known_count&limit=500"
    )
    for sub in subs:
        fid = int(sub["franchise_id"])
        items = sb_get(f"/franchise_items?select=id&franchise_id=eq.{fid}")
        cur_cnt = len(items)
        prev_cnt = int(sub.get("last_known_count") or 0)
        if cur_cnt <= prev_cnt:
            continue

        frs = sb_get(f"/franchises?select=title&id=eq.{fid}&limit=1")
        title = frs[0].get("title") if frs else f"#{fid}"
        url = f"{WEBAPP_BASE_URL}/franchise.html?id={fid}"

        send_message(
            sub["chat_id"],
            f"🗂 <b>تمت إضافة عمل جديد إلى السلسلة:</b>\n<b>{esc(title)}</b>",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "🎬 فتح السلسلة", "web_app": {"url": url}}]
                ]
            },
        )
        sb_patch(
            f"/franchise_subscriptions?id=eq.{int(sub['id'])}",
            {"last_known_count": cur_cnt},
        )
        notified += 1

    return notified

def normalize_ep_lang(raw_lang: str) -> str:
    val = (raw_lang or "").strip().lower()
    if "مدبلج" in val or "dub" in val:
        return "مدبلج"
    if "مترجم" in val or "sub" in val or "ترجم" in val:
        return "مترجم"
    return (raw_lang or "عربي").strip()


def is_drama_subscribed(chat_id: int, series_id: int, lang_variant: str = "الكل") -> bool:
    lv = quote(lang_variant or "الكل")
    rows = drama_get(
        f"/drama_subscriptions?select=id&chat_id=eq.{int(chat_id)}"
        f"&series_id=eq.{int(series_id)}&lang_variant=eq.{lv}&limit=1"
    )
    return bool(rows)


def toggle_drama_subscription(chat_id: int, series_id: int, lang_variant: str = "الكل", last_ep: str = "") -> bool:
    lv = (lang_variant or "الكل").strip()
    lv_q = quote(lv)
    existing = drama_get(
        f"/drama_subscriptions?select=id&chat_id=eq.{int(chat_id)}"
        f"&series_id=eq.{int(series_id)}&lang_variant=eq.{lv_q}&limit=1"
    )
    if existing:
        drama_delete(
            f"/drama_subscriptions?chat_id=eq.{int(chat_id)}"
            f"&series_id=eq.{int(series_id)}&lang_variant=eq.{lv_q}"
        )
        return False

    res = drama_post(
        "/drama_subscriptions?on_conflict=chat_id,series_id,lang_variant",
        {
            "chat_id": int(chat_id),
            "series_id": int(series_id),
            "lang_variant": lv,
            "last_known_ep": last_ep,
        },
    )
    return res is not None


DRAMA_SECTIONS = [
    ("ar", "🇸🇦 عربي"),
    ("hi", "🇮🇳 هندي"),
    ("tr", "🇹🇷 تركي"),
]


def _section_filter_qs(section: str) -> str:
    s = (section or "all").lower()
    if s == "ar":
        return "&or=(section_type.eq.ar,section_type.eq.arabic,country.in.(EG,SA,AE,SY,LB,KW,IQ,MA,TN,DZ))"
    if s == "hi":
        return "&or=(section_type.eq.hi,section_type.eq.hindi,country.eq.IN)"
    if s == "tr":
        return "&or=(section_type.eq.tr,section_type.eq.turkish,country.eq.TR)"
    return ""

def drama_section_label(sec: str) -> str:
    return {
        "ar": "قسم المسلسلات العربية",
        "hi": "قسم المسلسلات الهندية",
        "tr": "قسم المسلسلات التركية",
    }.get((sec or "").lower(), "قسم المسلسلات")

def show_drama_hub(chat_id: int, message_id: int = None):
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🎲 اقتراح مسلسل", "callback_data": "drm_random"},
                {"text": "🆕 آخر المسلسلات المضافة", "callback_data": "drm_list_all_all_0"},
            ],
            [
                {"text": "🇸🇦 عربي", "callback_data": "drm_sec_ar"},
                {"text": "🇮🇳 هندي", "callback_data": "drm_sec_hi"},
                {"text": "🇹🇷 تركي", "callback_data": "drm_sec_tr"},
            ],
            [
                {"text": "🗂 سلاسل المسلسلات", "callback_data": "drm_fr_0"},
                {"text": "🔔 متابعات المسلسلات", "callback_data": "drm_subs_0"},
            ],
            [
                {"text": "🔎 بحث في كل المسلسلات", "callback_data": "drm_mode_all_all"},
            ],
            [
                {"text": "🔙 القائمة الرئيسية", "callback_data": "home"},
            ],
        ]
    }
    send_message(
        chat_id,
        "📺 <b>قسم المسلسلات (عربي • هندي • تركي)</b>\n\n"
        "اختر اقتراحاً عشوائياً، أو تصفح الأحدث، أو حدد القسم والنسخة.",
        reply_markup=keyboard,
        message_id=message_id,
    )

def show_drama_section_menu(chat_id: int, section: str, message_id: int = None):
    set_drama_state(chat_id, section=section, lang="all")
    items, has_more = fetch_drama_list(section, "all", page=0, limit=PAGE_SIZE)
    buttons = []
    for en in items:
        r = en["series"]
        title = pick_drama_title(r)
        yr = str(r.get("release_year") or "")[:4]
        tag = ""
        if section in ("hi", "tr"):
            v = _get_series_variants(int(r["id"]))
            if v:
                tag = f" [{v[0]}]"
        label = f"📺 {title}{tag}" + (f" ({yr})" if yr else "")
        buttons.append([{"text": label[:62], "callback_data": f"drm_card_{r['id']}_all"}])
    nav = []
    if has_more:
        nav.append({"text": "التالي ➡️", "callback_data": f"drm_list_{section}_all_1"})
    if nav:
        buttons.append(nav)
    buttons.append([{"text": "🔙 رجوع للأقسام", "callback_data": "drm_hub"}])
    sec_label = drama_section_label(section)
    send_message(chat_id, f"📺 <b>{sec_label}</b> — صفحة <b>1</b>:", reply_markup={"inline_keyboard": buttons}, message_id=message_id)

def _lang_code_to_ar(code: str) -> str:
    return {"sub": "مترجم", "dub": "مدبلج"}.get((code or "").lower(), "الكل")


def _get_series_variants(series_id: int) -> list[str]:
    eps = drama_get(f"/episodes?select=language&series_id=eq.{int(series_id)}&limit=200")
    found = []
    for e in eps:
        lbl = normalize_ep_lang(e.get("language"))
        if lbl in ("مترجم", "مدبلج") and lbl not in found:
            found.append(lbl)
    return found


def fetch_drama_list(section: str, lang_code: str, page: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    offset = max(0, page) * limit
    sec_qs = _section_filter_qs(section)
    target_lang = _lang_code_to_ar(lang_code)

    if target_lang in ("مترجم", "مدبلج"):
        ep_rows = drama_get(
            "/episodes?select=series_id,language,season_number,episode_number,id"
            "&order=id.desc&limit=400"
        )
        seen_sids = []
        latest_lang_map = {}
        for ep in ep_rows:
            sid = ep.get("series_id")
            if sid is None:
                continue
            sid_int = int(sid)
            if sid_int not in seen_sids:
                seen_sids.append(sid_int)
                latest_lang_map[sid_int] = normalize_ep_lang(ep.get("language"))
    
        if not seen_sids:
            return [], False
    
        id_list = ",".join(str(x) for x in seen_sids[:150])
        rows = drama_get(
            f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating,section_type"
            f"&id=in.({id_list}){sec_qs}&limit=200"
        )
        row_map = {int(r["id"]): r for r in rows if r.get("id") is not None}
        ordered = [row_map[sid] for sid in seen_sids if sid in row_map]
    
        page_rows = ordered[offset : offset + limit]
        has_more = (offset + limit) < len(ordered)
        return [
            {"series": r, "lang": latest_lang_map.get(int(r["id"]), "الكل")}
            for r in page_rows
        ], has_more

    base_path = (
        f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating,section_type"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    if sec_qs:
        base_path = (
            f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating,section_type"
            f"?{sec_qs[1:]}&order=id.desc&offset={offset}&limit={limit + 1}".replace("??", "&")
        )
        # الأفضل والأدق:
        base_path = (
            f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating,section_type"
            f"{sec_qs}&order=id.desc&offset={offset}&limit={limit + 1}"
        )
    rows = drama_get(base_path)
    has_more = len(rows) > limit
    return [{"series": r, "lang": "الكل"} for r in rows[:limit]], has_more


def run_drama_search(chat_id: int, query: str, section: str = "all", lang_code: str = "all", page: int = 0, message_id: int = None):
    tokens = build_ilike_tokens(query)
    sec_qs = _section_filter_qs(section)
    target_lang = _lang_code_to_ar(lang_code)

    seen_ids = set()
    rows = []
    for tok in tokens:
        q = quote(f"*{tok}*")
        found = drama_get(
            f"/series?select=id,title_ar,parsed_title,title_en,release_year,rate,tmdb_rating,section_type"
            f"&or=(title_ar.ilike.{q},parsed_title.ilike.{q},title_en.ilike.{q}){sec_qs}&order=id.desc&limit=30"
        )
        for r in found:
            if r["id"] not in seen_ids:
                seen_ids.add(r["id"])
                rows.append(r)

    entries = []
    for r in rows:
        sid = int(r["id"])
        variants = _get_series_variants(sid)
        if target_lang in ("مترجم", "مدبلج"):
            if target_lang in variants or not variants:
                entries.append({"series": r, "lang": target_lang})
        else:
            if len(variants) > 1:
                for v in variants:
                    entries.append({"series": r, "lang": v})
            else:
                entries.append({"series": r, "lang": variants[0] if variants else "الكل"})

    if not entries:
        send_message(
            chat_id,
            f"😕 لم أجد مسلسلات مطابقة لـ <b>{esc(query)}</b>.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 قسم المسلسلات", "callback_data": "drm_hub"}]]},
            message_id=message_id,
        )
        return

    start = page * PAGE_SIZE
    page_entries = entries[start : start + PAGE_SIZE]
    has_more = (start + PAGE_SIZE) < len(entries)

    buttons = []
    for en in page_entries:
        r = en["series"]
        lv = en["lang"]
        title = pick_drama_title(r)
        yr = str(r.get("release_year") or "")[:4]
        tag = f" [{lv}]" if lv in ("مترجم", "مدبلج") else ""
        label = f"📺 {title}{tag}" + (f" ({yr})" if yr else "")
        if len(label) > 62:
            label = label[:59] + "..."
        lang_param = "dub" if lv == "مدبلج" else ("sub" if lv == "مترجم" else "all")
        buttons.append([{"text": label, "callback_data": f"drm_card_{r['id']}_{lang_param}"}])

    nav = []
    enc_q = quote(query[:35])
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"drm_srch_{section}_{lang_code}_{page - 1}_{enc_q}"})
    if has_more:
        nav.append({"text": "التالي ➡️", "callback_data": f"drm_srch_{section}_{lang_code}_{page + 1}_{enc_q}"})
    if nav:
        buttons.append(nav)

    buttons.append([{"text": "🔙 قسم المسلسلات", "callback_data": "drm_hub"}])
    send_message(
        chat_id,
        f"🔎 نتائج المسلسلات عن <b>{esc(query)}</b> — صفحة <b>{page + 1}</b>:",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def send_drama_series_card(chat_id: int, series_id: int, lang_code: str = "all", message_id: int = None):
    rows = drama_get(f"/series?id=eq.{int(series_id)}&limit=1")
    if not rows:
        send_message(chat_id, "❌ المسلسل غير موجود.")
        return

    s = rows[0]
    title = pick_drama_title(s)
    variant_ar = _lang_code_to_ar(lang_code)
    sub_key = variant_ar if variant_ar in ("مترجم", "مدبلج") else "الكل"
    subscribed = is_drama_subscribed(chat_id, int(series_id), sub_key)

    eps_query = f"/episodes?select=season_number,language&series_id=eq.{int(series_id)}"
    if variant_ar in ("مترجم", "مدبلج"):
        eps_query += f"&language=ilike.{quote(f'*{variant_ar}*')}"
    eps = drama_get(eps_query)
    seasons = sorted(list({e["season_number"] for e in eps if e.get("season_number") is not None}))

    lines = [f"📺 <b>{esc(title)}</b>"]
    if variant_ar in ("مترجم", "مدبلج"):
        lines.append(f"🎙 النسخة: <b>{esc(variant_ar)}</b>")
    if s.get("section_type"):
        lines.append(f"🗂 القسم: <b>{esc(drama_section_label(s.get('section_type')))}</b>")
    if s.get("release_year"):
        lines.append(f"📅 السنة: <b>{esc(s['release_year'])}</b>")
    if s.get("rate") or s.get("tmdb_rating"):
        lines.append(f"⭐ التقييم: <b>{esc(s.get('rate') or s.get('tmdb_rating'))}</b>")
    story = pick_drama_story(s)
    lines.append(f"\n📝 <b>الوصف:</b>\n{esc(story)}")

    buttons = []
    row = []
    for sn in seasons:
        row.append({"text": f"📂 الموسم {sn}", "callback_data": f"drm_sea_{series_id}_{sn}_{lang_code}_0"})
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    sub_label = f"🔕 إلغاء متابعة ({sub_key})" if subscribed else f"🔔 متابعة ({sub_key})"
    buttons.append([{"text": sub_label, "callback_data": f"drm_sub_{series_id}_{lang_code}"}])
    buttons.append([
        {
            "text": "▶️ فتح صفحة المشاهدة",
            "web_app": {"url": f"{WEBAPP_BASE_URL}/watch.html?type=drama_series&id={series_id}&lang={lang_code}"},
        }
    ])
    ds_share = share_url(f"ds_{series_id}")
    if ds_share:
        buttons.append([{"text": "📤 إرسال رابط المشاركة", "callback_data": "share_ds_" + str(series_id)}])
    buttons.append([{"text": "🔙 قسم المسلسلات", "callback_data": "drm_hub"}])

    poster = pick_basic_or_tmdb(s, ["mdb_cover_url", "cover_url"], ["backdrop_url"], "")
    if poster and str(poster).startswith("http") and message_id is None:
        send_photo(chat_id, poster, "\n".join(lines), reply_markup={"inline_keyboard": buttons})
    else:
        send_message(chat_id, "\n".join(lines), reply_markup={"inline_keyboard": buttons}, message_id=message_id)
        
# ==========================================
# الاستعلامات والبحث
# ==========================================
def search_movies_smart(query: str, limit: int = 24) -> list:
    tokens = build_ilike_tokens(query)
    seen = set()
    out = []
    for tok in tokens:
        q = quote(f"*{tok}*")
        rows = sb_get(
            f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,rate,tmdb_rating"
            f"&or=(title_en.ilike.{q},scraped_title.ilike.{q},title_ar.ilike.{q})"
            f"&order=id.desc&limit={limit}"
        )
        for r in rows:
            if r["id"] not in seen:
                seen.add(r["id"])
                out.append(r)
                if len(out) >= limit:
                    return out
    return out


def search_series_smart(query: str, limit: int = 24) -> list:
    tokens = build_ilike_tokens(query)
    seen = set()
    out = []
    for tok in tokens:
        q = quote(f"*{tok}*")
        rows = sb_get(
            f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating"
            f"&or=(title_en.ilike.{q},parsed_title.ilike.{q},title_ar.ilike.{q})"
            f"&order=id.desc&limit={limit}"
        )
        for r in rows:
            if r["id"] not in seen:
                seen.add(r["id"])
                out.append(r)
                if len(out) >= limit:
                    return out
    return out


def fetch_by_genre(genre_en: str, offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    q = quote(f"*{genre_en}*")
    rows = sb_get(
        f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,rate,tmdb_rating"
        f"&or=(genres.ilike.{q},category.ilike.{q})"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "movie", "row": r} for r in rows]
    return items[:limit], len(items) > limit

def resolve_media_language(row: dict) -> str:
    # الأولوية للغة الأساسية المسحوبة في عمود language، ثم حقول TMDB كبديل
    lang = pick_basic_or_tmdb(
        row,
        basic_keys=["language"],
        tmdb_keys=["tmdb_language", "original_language"],
        default="",
    )
    return str(lang).strip()

LANGUAGE_ALIASES = {
    "english": ["english", "انجليزي", "انجليزية", "الانجليزية", "الأنجليزية", "الإنجليزية"],
    "arabic": ["arabic", "عربي", "عربية", "العربية"],
    "hindi": ["hindi", "هندي", "هندية", "الهندية"],
    "turkish": ["turkish", "تركي", "تركية", "التركية"],
    "korean": ["korean", "كوري", "كورية", "الكورية"],
    "japanese": ["japanese", "ياباني", "يابانية", "اليابانية", "انمي", "أنمي"],
    "spanish": ["spanish", "اسباني", "إسباني", "اسبانية", "الإسبانية"],
    "french": ["french", "فرنسي", "فرنسية", "الفرنسية"],
}


def fetch_by_language(lang_name: str, offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    key = (lang_name or "").strip().lower()
    terms = LANGUAGE_ALIASES.get(key, [key])

    seen_movies = set()
    movies = []
    for t in terms:
        q = quote(f"*{t}*")
        rows = sb_get(
            f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,rate,tmdb_rating,language"
            f"&language.ilike.{q}&order=id.desc&limit=100"
        )
        for r in rows:
            if r["id"] not in seen_movies:
                seen_movies.add(r["id"])
                movies.append(r)

    seen_series = set()
    series = []
    for t in terms:
        q = quote(f"*{t}*")
        rows = sb_get(
            f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating,language"
            f"&language.ilike.{q}&order=id.desc&limit=100"
        )
        for r in rows:
            if r["id"] not in seen_series:
                seen_series.add(r["id"])
                series.append(r)

    combined = [{"kind": "movie", "row": r} for r in movies] + [
        {"kind": "series", "row": r} for r in series
    ]
    combined.sort(key=lambda x: int(x["row"].get("id") or 0), reverse=True)

    page_items = combined[offset : offset + limit]
    has_more = (offset + limit) < len(combined)
    return page_items, has_more


def fetch_latest_movies(offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    rows = sb_get(
        f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,rate,tmdb_rating"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "movie", "row": r} for r in rows]
    return items[:limit], len(items) > limit


def fetch_latest_series(offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    rows = sb_get(
        f"/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "series", "row": r} for r in rows]
    return items[:limit], len(items) > limit


# ==========================================
# القوائم والـ Pagination
# ==========================================
def main_menu_markup(chat_id: int = None) -> dict:
    rows = [
        [
            {"text": "🎭 تصفح بالأقسام", "callback_data": "cat_menu_0"},
            {"text": "🌐 تصفح باللغة", "callback_data": "lang_menu_0"},
        ],
        [
            {"text": "🎬 بحث عن فيلم", "callback_data": "mode_movie"},
            {"text": "📺 بحث عن مسلسل", "callback_data": "mode_series"},
        ],
        [
            {"text": "🆕 أحدث الأفلام", "callback_data": "list_movies_0"},
            {"text": "🆕 أحدث المسلسلات", "callback_data": "list_series_0"},
        ],
        [
            {"text": "🎲 اقتراح عشوائي", "callback_data": "rnd_start"},
            {"text": "🔔 متابعاتي", "callback_data": "my_subs_0"},
        ],
        [{"text": "📺 مسلسلات (عربي • هندي • تركي)", "callback_data": "drm_hub"}],
        [
            {"text": "🗂 سلاسل الأفلام والمسلسلات", "callback_data": "franchises_0"},
        ],
        [
            {"text": "📢 قناة فشار للأخبار", "url": NEWS_CHANNEL_URL or "https://t.me/"},
        ],
        [
            {"text": "⚠️ إخلاء مسؤولية", "callback_data": "disclaimer"},
            {"text": "💬 الدعم الفني", "url": f"https://t.me/{SUPPORT_USERNAME}"},
        ],
    ]
    if chat_id and is_admin(chat_id):
        rows.append([
            {
                "text": "🛠 لوحة تحكم المدير",
                "web_app": {"url": f"{WEBAPP_BASE_URL}/admin.html"},
            }
        ])
    return {"inline_keyboard": rows}

def show_main_menu(chat_id: int, message_id: int = None, delete_prev: bool = True):
    set_user_mode(chat_id, "all")
    text = (
        "🍿 <b>أهلاً بك في بوت فشار</b>\n\n"
        "اختر من الأزرار للتصفح أو البحث، أو اكتب اسم الفيلم أو المسلسل مباشرة.\n"
    )
    send_message(
        chat_id,
        text,
        reply_markup=main_menu_markup(chat_id),
        message_id=message_id,
        delete_prev=delete_prev,
    )

def show_categories_menu(chat_id: int, page: int = 0, message_id: int = None):
    start = page * PAGE_SIZE
    chunk = GENRE_CATEGORIES[start : start + PAGE_SIZE]
    if not chunk and page > 0:
        page = 0
        chunk = GENRE_CATEGORIES[0:PAGE_SIZE]

    buttons = []
    for i in range(0, len(chunk), 2):
        row = []
        for eng, ar in chunk[i : i + 2]:
            row.append({"text": f"{ar} ({eng})", "callback_data": f"cat_go_{eng}_0"})
        buttons.append(row)

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"cat_menu_{page - 1}"})
    if start + PAGE_SIZE < len(GENRE_CATEGORIES):
        nav.append({"text": "التالي ➡️", "callback_data": f"cat_menu_{page + 1}"})
    if nav:
        buttons.append(nav)

    buttons.append([{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}])
    send_message(
        chat_id,
        f"🎭 <b>تصفح بالأقسام</b> (صفحة {page + 1}):",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def show_languages_menu(chat_id: int, page: int = 0, message_id: int = None):
    start = page * PAGE_SIZE
    chunk = LANGUAGE_OPTIONS[start : start + PAGE_SIZE]
    if not chunk and page > 0:
        page = 0
        chunk = LANGUAGE_OPTIONS[0:PAGE_SIZE]

    buttons = []
    for i in range(0, len(chunk), 2):
        row = []
        for eng, ar in chunk[i : i + 2]:
            row.append({"text": f"{ar} ({eng})", "callback_data": f"lang_go_{eng}_0"})
        buttons.append(row)

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"lang_menu_{page - 1}"})
    if start + PAGE_SIZE < len(LANGUAGE_OPTIONS):
        nav.append({"text": "التالي ➡️", "callback_data": f"lang_menu_{page + 1}"})
    if nav:
        buttons.append(nav)

    buttons.append([{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}])
    send_message(
        chat_id,
        f"🌐 <b>تصفح باللغة</b> (صفحة {page + 1}):",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def build_paginated_markup(items: list, page: int, has_more: bool, prev_cb: str, next_cb: str, back_cb: str) -> dict:
    buttons = []
    for entry in items:
        kind = entry["kind"]
        row = entry["row"]
        title = pick_english_title(row, kind=kind)
        year = pick_basic_or_tmdb(row, ["year", "scraped_year", "release_year"], ["release_date"], "")
        yr_str = str(year)[:4] if year else ""
        rating = pick_basic_or_tmdb(row, ["rate"], ["tmdb_rating"], "")
        icon = "🎬" if kind == "movie" else "📺"
        meta = f" ({yr_str})" if yr_str else ""
        if rating:
            meta += f" ⭐{rating}"
        cb = f"movie_{row['id']}_{quote(back_cb)}" if kind == "movie" else f"series_{row['id']}_{quote(back_cb)}"
        label = f"{icon} {title}{meta}"
        if len(label) > 62:
            label = label[:59] + "..."
        buttons.append([{"text": label, "callback_data": cb}])

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": prev_cb})
    if has_more:
        nav.append({"text": "التالي ➡️", "callback_data": next_cb})
    if nav:
        buttons.append(nav)

    buttons.append([{"text": "🔙 رجوع", "callback_data": back_cb}])
    return {"inline_keyboard": buttons}


def show_paginated_list(
    chat_id: int,
    header_title: str,
    items: list,
    page: int,
    has_more: bool,
    base_prefix: str,
    back_cb: str,
    message_id: int = None,
):
    if not items and page == 0:
        send_message(
            chat_id,
            f"😕 لا توجد نتائج متاحة في <b>{esc(header_title)}</b>.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": back_cb}]]},
            message_id=message_id,
        )
        return

    markup = build_paginated_markup(
        items=items,
        page=page,
        has_more=has_more,
        prev_cb=f"{base_prefix}_{page - 1}",
        next_cb=f"{base_prefix}_{page + 1}",
        back_cb=back_cb,
    )
    send_message(
        chat_id,
        f"📋 <b>{esc(header_title)}</b> — صفحة <b>{page + 1}</b>:",
        reply_markup=markup,
        message_id=message_id,
    )



def _find_media_id_for_sub(sub: dict) -> tuple[str | None, int | None]:
    mtype = sub.get("media_type")
    title_en = (sub.get("title_en") or "").strip()
    mkey = (sub.get("media_key") or "").strip()

    candidate_names = []
    if title_en:
        candidate_names.append(title_en)
    if mkey:
        parts = mkey.split(":")
        if len(parts) >= 2 and parts[1]:
            candidate_names.append(parts[1].replace("-", " "))

    if mtype == "movie":
        for name in candidate_names:
            q = quote(f"*{name[:35]}*")
            rows = sb_get(
                f"/movies?select=id&or=(title_en.ilike.{q},scraped_title.ilike.{q})&limit=1"
            )
            if rows:
                return "movie", int(rows[0]["id"])
    elif mtype == "series":
        for name in candidate_names:
            q = quote(f"*{name[:35]}*")
            rows = sb_get(
                f"/series?select=id&or=(title_en.ilike.{q},parsed_title.ilike.{q})&limit=1"
            )
            if rows:
                return "series", int(rows[0]["id"])

    return None, None


def show_my_subscriptions(chat_id: int, page: int = 0, message_id: int = None):
    subs = get_user_subscriptions(chat_id)
    if not subs:
        send_message(
            chat_id,
            "🔔 <b>قائمة متابعاتي فارغة</b>\n\nافتح أي فيلم أو مسلسل واضغط على زر <b>متابعة</b> ليصلك إشعار تلقائي عند نزول جديد.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]]},
            message_id=message_id,
        )
        return

    start = page * PAGE_SIZE
    chunk = subs[start : start + PAGE_SIZE]
    has_more = (start + PAGE_SIZE) < len(subs)
    if not chunk and page > 0:
        page = 0
        chunk = subs[0:PAGE_SIZE]
        has_more = PAGE_SIZE < len(subs)

    buttons = []
    for s in chunk:
        icon = "📺" if s["media_type"] == "series" else "🎬"
        title_txt = s.get("title_en") or "عمل"
        if len(title_txt) > 28:
            title_txt = title_txt[:25] + "..."

        row_btns = [
            {"text": f"❌ إلغاء ({title_txt})", "callback_data": f"unsub_{s['id']}_{page}"}
        ]
        found_kind, found_id = _find_media_id_for_sub(s)
        if found_kind == "movie" and found_id:
            row_btns.append({"text": f"{icon} عرض", "callback_data": f"movie_{found_id}_my_subs_0"})
        elif found_kind == "series" and found_id:
            row_btns.append({"text": f"{icon} عرض", "callback_data": f"series_{found_id}_my_subs_0"})

        buttons.append(row_btns)

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"my_subs_{page - 1}"})
    if has_more:
        nav.append({"text": "التالي ➡️", "callback_data": f"my_subs_{page + 1}"})
    if nav:
        buttons.append(nav)

    buttons.append([{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}])
    send_message(
        chat_id,
        f"🔔 <b>الأعمال التي تتابعها</b> — صفحة <b>{page + 1}</b>:",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def show_franchises_menu(chat_id: int, page: int = 0, message_id: int = None):
    offset = max(0, page) * PAGE_SIZE
    rows = sb_get(
        f"/franchises?select=id,title&is_active=eq.true"
        f"&order=sort_order.asc,id.desc&offset={offset}&limit={PAGE_SIZE + 1}"
    )
    has_more = len(rows) > PAGE_SIZE
    chunk = rows[:PAGE_SIZE]

    if not chunk and page == 0:
        send_message(
            chat_id,
            "🗂 <b>سلاسل الأفلام والمسلسلات</b>\n\nلا توجد سلاسل مضافة حالياً.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 القائمة الرئيسية", "callback_data": "home"}]]},
            message_id=message_id,
        )
        return

    sub_ids = get_user_franchise_sub_ids(chat_id, is_drama=False)
    buttons = []
    for f in chunk:
        fid = int(f["id"])
        title = (f.get("title") or "سلسلة").strip()
        is_sub = fid in sub_ids
        buttons.append([
            {
                "text": f"🎬 {title[:26]}",
                "web_app": {"url": f"{WEBAPP_BASE_URL}/franchise.html?id={fid}"},
            },
            {
                "text": "🔕 إلغاء" if is_sub else "🔔 متابعة",
                "callback_data": f"frsub_{fid}_{page}",
            },
        ])

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"franchises_{page - 1}"})
    if has_more:
        nav.append({"text": "التالي ➡️", "callback_data": f"franchises_{page + 1}"})
    if nav:
        buttons.append(nav)

    buttons.append([{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}])
    send_message(
        chat_id,
        f"🗂 <b>سلاسل الأفلام والمسلسلات</b> — صفحة <b>{page + 1}</b>\nاضغط على أي سلسلة لفتح التايم لاين التفاعلي أو تابعها ليصلك جديدها:",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )

# ==========================================
# عرض الكروت (الأساسي أولاً ثم TMDB، بدون ID)
# ==========================================
def send_movie_card(chat_id: int, movie_id: int, back_cb: str = "home", extra_action_btn: dict = None):
    rows = sb_get(f"/movies?id=eq.{movie_id}&limit=1")
    if not rows:
        send_message(
            chat_id,
            "❌ الفيلم غير موجود حالياً.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": back_cb}]]},
        )
        return

    m = rows[0]
    title_en = pick_english_title(m, kind="movie")
    media_key = make_media_key(m, "movie")
    subscribed = is_subscribed(chat_id, "movie", media_key)

    year = pick_basic_or_tmdb(m, ["year", "scraped_year"], ["release_date"], "")
    yr_display = str(year)[:4] if year else ""
    rating = pick_basic_or_tmdb(m, ["rate"], ["tmdb_rating"], "")
    votes = m.get("votes")
    runtime = pick_basic_or_tmdb(m, ["duration"], ["runtime"], "")
    category_raw = pick_basic_or_tmdb(m, ["category"], ["genres"], "")
    category_ar = format_category_ar(category_raw)
    story_ar = pick_basic_or_tmdb(m, ["story"], ["story_ar", "story_en"], "لا يتوفر وصف حالياً.")
    cast_str = format_cast(m.get("cast_members"))
    views_count = record_and_get_views("movies", int(movie_id), m.get("views"))

    lines = [f"🎬 <b>{esc(title_en)}</b>"]
    if yr_display:
        lines.append(f"📅 السنة: <b>{esc(yr_display)}</b>")
    if rating:
        vote_txt = f" ({esc(votes)} تقييم)" if votes else ""
        lines.append(f"⭐ التقييم: <b>{esc(rating)}</b>{vote_txt}")
    if runtime:
        unit = " دقيقة" if str(runtime).isdigit() else ""
        lines.append(f"⏱ المدة: <b>{esc(runtime)}{unit}</b>")
    if m.get("quality"):
        lines.append(f"🎞 الجودة: <b>{esc(m['quality'])}</b>")
    if m.get("language"):
        lines.append(f"🌐 اللغة: <b>{esc(m['language'])}</b>")
    lines.append(f"🏷 التصنيف: <b>{esc(category_ar)}</b>")
    lines.append(f"👁 المشاهدات: <b>{esc(views_count)}</b>")
    if cast_str:
        lines.append(f"🎭 طاقم العمل: {esc(cast_str)}")
    lines.append(f"\n📝 <b>الوصف:</b>\n{esc(story_ar)}")

    caption = "\n".join(lines)

    buttons = []
    dl_row = []
    if m.get("download_720") and str(m["download_720"]).startswith("http"):
        dl_row.append({"text": "📥 720p", "url": m["download_720"]})
    if m.get("download_480") and str(m["download_480"]).startswith("http"):
        dl_row.append({"text": "📥 480p", "url": m["download_480"]})
    if m.get("download_240") and str(m["download_240"]).startswith("http"):
        dl_row.append({"text": "📥 240p", "url": m["download_240"]})
    if dl_row:
        buttons.append(dl_row)

    sub_label = "🔕 إلغاء متابعة الفيلم" if subscribed else "🔔 متابعة الفيلم"
    action_row = [{"text": sub_label, "callback_data": f"sub_movie_{movie_id}"}]
    if m.get("trailer_url") and str(m["trailer_url"]).startswith("http"):
        action_row.append({"text": "▶️ الإعلان", "url": m["trailer_url"]})
    buttons.append(action_row)

    buttons.append([
        {
            "text": "🎬 المشاهدة",
            "web_app": {"url": f"{WEBAPP_BASE_URL}/watch.html?type=movie&id={movie_id}"},
        }
    ])

    if extra_action_btn:
        buttons.append([extra_action_btn])
    m_share = share_url(f"m_{movie_id}")
    if m_share:
        buttons.append([{"text": "📤 إرسال رابط المشاركة", "callback_data": "share_m_" + str(movie_id)}])
        
    buttons.append([
        {"text": "🔙 رجوع", "callback_data": back_cb},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])

    poster = pick_basic_or_tmdb(m, ["cover_url"], ["mdb_cover_url", "backdrop_url"], "")
    if poster and str(poster).startswith("http"):
        send_photo(chat_id, poster, caption, reply_markup={"inline_keyboard": buttons})
    else:
        send_message(chat_id, caption, reply_markup={"inline_keyboard": buttons})


def send_series_card(
    chat_id: int,
    series_id: int,
    back_cb: str = "home",
    message_id: int = None,
    extra_action_btn: dict = None,
):
    rows = sb_get(f"/series?id=eq.{series_id}&limit=1")
    if not rows:
        send_message(
            chat_id,
            "❌ المسلسل غير موجود حالياً.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": back_cb}]]},
            message_id=message_id,
        )
        return

    s = rows[0]
    title_en = pick_english_title(s, kind="series")
    media_key = make_media_key(s, "series")
    subscribed = is_subscribed(chat_id, "series", media_key)

    year = pick_basic_or_tmdb(s, ["release_year"], ["release_date"], "")
    yr_display = str(year)[:4] if year else ""
    rating = pick_basic_or_tmdb(s, ["rate"], ["tmdb_rating"], "")
    votes = s.get("votes")
    runtime = pick_basic_or_tmdb(s, [], ["episode_run_time"], "")
    category_raw = pick_basic_or_tmdb(s, ["category"], ["genres"], "")
    category_ar = format_category_ar(category_raw)
    story_ar = pick_basic_or_tmdb(s, ["story"], ["story_ar", "story_en"], "لا يتوفر وصف حالياً.")
    cast_str = format_cast(s.get("cast_members"))

    lines = [f"📺 <b>{esc(title_en)}</b>"]
    if yr_display:
        lines.append(f"📅 السنة: <b>{esc(yr_display)}</b>")
    if rating:
        vote_txt = f" ({esc(votes)} تقييم)" if votes else ""
        lines.append(f"⭐ التقييم: <b>{esc(rating)}</b>{vote_txt}")
    if s.get("status"):
        lines.append(f"📌 الحالة: <b>{esc(s['status'])}</b>")
    if s.get("number_of_seasons") or s.get("number_of_episodes"):
        lines.append(
            f"📚 المواسم: <b>{esc(s.get('number_of_seasons') or '-')}</b> | "
            f"الحلقات: <b>{esc(s.get('number_of_episodes') or '-')}</b>"
        )
    if runtime:
        lines.append(f"⏱ مدة الحلقة: <b>{esc(runtime)}</b>")
    if s.get("quality"):
        lines.append(f"🎞 الجودة: <b>{esc(s['quality'])}</b>")
    if s.get("language"):
        lines.append(f"🌐 اللغة: <b>{esc(s['language'])}</b>")
    if s.get("country"):
        lines.append(f"🌍 الدولة: <b>{esc(s['country'])}</b>")
    if s.get("networks"):
        lines.append(f"📡 الشبكة: <b>{esc(s['networks'])}</b>")
    lines.append(f"🏷 التصنيف: <b>{esc(category_ar)}</b>")
    if cast_str:
        lines.append(f"🎭 طاقم العمل: {esc(cast_str)}")
    lines.append(f"\n📝 <b>الوصف:</b>\n{esc(story_ar)}")

    caption = "\n".join(lines)

    eps = sb_get(f"/episodes?select=season_number&series_id=eq.{series_id}")
    seasons = sorted(list({e["season_number"] for e in eps if e.get("season_number") is not None}))

    buttons = []
    row = []
    for sn in seasons:
        row.append({"text": f"📂 الموسم {sn}", "callback_data": f"season_{series_id}_{sn}_0"})
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    sub_label = "🔕 إلغاء متابعة المسلسل" if subscribed else "🔔 متابعة المسلسل"
    action_row = [{"text": sub_label, "callback_data": f"sub_series_{series_id}"}]
    if s.get("trailer_url") and str(s["trailer_url"]).startswith("http"):
        action_row.append({"text": "▶️ الإعلان", "url": s["trailer_url"]})
    buttons.append(action_row)

    buttons.append([
        {
            "text": "📺 المشاهدة",
            "web_app": {"url": f"{WEBAPP_BASE_URL}/watch.html?type=series&id={series_id}"},
        }
    ])

    if extra_action_btn:
        buttons.append([extra_action_btn])
    s_share = share_url(f"s_{series_id}")
    if s_share:
        buttons.append([{"text": "📤 إرسال رابط المشاركة", "callback_data": "share_s_" + str(series_id)}])
        
    buttons.append([
        {"text": "🔙 رجوع", "callback_data": back_cb},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])

    poster = pick_basic_or_tmdb(s, ["cover_url"], ["mdb_cover_url", "backdrop_url"], "")
    if poster and str(poster).startswith("http") and message_id is None:
        send_photo(chat_id, poster, caption, reply_markup={"inline_keyboard": buttons})
    else:
        send_message(chat_id, caption, reply_markup={"inline_keyboard": buttons}, message_id=message_id)

def send_season_episodes(chat_id: int, series_id: int, season_num: int, page: int = 0, message_id: int = None):
    offset = page * PAGE_SIZE
    eps = sb_get(
        f"/episodes?select=id,episode_number,name,is_last_episode"
        f"&series_id=eq.{series_id}&season_number=eq.{season_num}"
        f"&order=episode_number.asc&offset={offset}&limit={PAGE_SIZE + 1}"
    )
    has_more = len(eps) > PAGE_SIZE
    page_eps = eps[:PAGE_SIZE]

    if not page_eps and page == 0:
        send_message(
            chat_id,
            "❌ لا توجد حلقات مضافة لهذا الموسم حالياً.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للمسلسل", "callback_data": f"series_{series_id}_home"}]]},
            message_id=message_id,
        )
        return

    buttons = []
    for ep in page_eps:
        ep_num = ep["episode_number"]
        ep_title = (ep.get("name") or "").strip()
        last_tag = " [الأخيرة]" if ep.get("is_last_episode") else ""
        label = f"الحلقة {ep_num}" + (f" - {ep_title}" if ep_title else "") + last_tag
        if len(label) > 62:
            label = label[:59] + "..."
        buttons.append([{"text": label, "callback_data": f"ep_{ep['id']}_{season_num}_{page}"}])

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"season_{series_id}_{season_num}_{page - 1}"})
    if has_more:
        nav.append({"text": "التالي ➡️", "callback_data": f"season_{series_id}_{season_num}_{page + 1}"})
    if nav:
        buttons.append(nav)

    buttons.append([
        {"text": "🔙 رجوع للمسلسل", "callback_data": f"series_{series_id}_home"},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])

    send_message(
        chat_id,
        f"🎬 <b>حلقات الموسم {season_num}</b> — صفحة <b>{page + 1}</b>:",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def send_episode_links(chat_id: int, ep_id: int, season_num: int, ep_page: int):
    rows = sb_get(f"/episodes?id=eq.{ep_id}&limit=1")
    if not rows:
        send_message(chat_id, "❌ الحلقة غير موجودة.")
        return

    ep = rows[0]
    views_count = record_and_get_views("episodes", int(ep_id), ep.get("views"))

    lines = [f"📺 <b>الموسم {ep['season_number']} — الحلقة {ep['episode_number']}</b>"]
    if ep.get("name"):
        lines.append(f"📌 الاسم: <b>{esc(ep['name'])}</b>")
    if ep.get("air_date"):
        lines.append(f"📅 تاريخ العرض: <b>{esc(ep['air_date'])}</b>")
    if ep.get("runtime"):
        lines.append(f"⏱ المدة: <b>{esc(ep['runtime'])} دقيقة</b>")
    if ep.get("is_last_episode"):
        lines.append("🏁 الحالة: <b>الحلقة الأخيرة</b>")
    lines.append(f"👁 المشاهدات: <b>{esc(views_count)}</b>")
    if ep.get("overview"):
        lines.append(f"\n📝 <b>الوصف:</b>\n{esc(ep['overview'])}")

    text = "\n".join(lines)

    buttons = []
    dl_row = []
    if ep.get("download_720") and str(ep["download_720"]).startswith("http"):
        dl_row.append({"text": "📥 720p", "url": ep["download_720"]})
    if ep.get("download_480") and str(ep["download_480"]).startswith("http"):
        dl_row.append({"text": "📥 480p", "url": ep["download_480"]})
    if ep.get("download_240") and str(ep["download_240"]).startswith("http"):
        dl_row.append({"text": "📥 240p", "url": ep["download_240"]})
    if dl_row:
        buttons.append(dl_row)

    buttons.append([
        {
            "text": "▶️ المشاهدة",
            "web_app": {"url": f"{WEBAPP_BASE_URL}/watch.html?type=episode&id={ep_id}"},
        }
    ])
    ep_share = share_url(f"ep_{ep_id}")
    if ep_share:
        buttons.append([{"text": "📤 إرسال رابط المشاركة", "callback_data": "share_ep_" + str(ep_id)}])
    buttons.append([
        {"text": "🔙 رجوع للحلقات", "callback_data": f"season_{ep['series_id']}_{season_num}_{ep_page}"},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])
    send_message(chat_id, text, reply_markup={"inline_keyboard": buttons})


# ==========================================
# البحث والتحديثات
# ==========================================
from difflib import SequenceMatcher

BANNED_SEARCH_WORDS = {
    "sex", "porn", "xxx", "18+", "سكس", "اباحي", "إباحي", "بورنو",
}


def _is_banned_query(query: str) -> bool:
    q_low = (query or "").strip().lower()
    q_norm = normalize_query(query)
    for bad in BANNED_SEARCH_WORDS:
        if bad in q_low or bad in q_norm:
            return True
    return False


def _fuzzy_score(q_clean: str, candidate: str) -> float:
    if not q_clean or not candidate:
        return 0.0
    c_clean = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", candidate.lower())
    if not c_clean:
        return 0.0
    if q_clean in c_clean:
        return 0.92
    # تحقق من التتابع الجزئي للحروف (مفيد للأخطاء الإملائية مثل spidr man -> spiderman)
    seq = SequenceMatcher(None, q_clean, c_clean).ratio()
    # فحص تشابه كل كلمة في العنوان
    words = re.findall(r"[a-z0-9\u0600-\u06ff]{2,}", candidate.lower())
    best_word = max([SequenceMatcher(None, q_clean, w).ratio() for w in words] or [0.0])
    return max(seq, best_word)


def find_fuzzy_suggestions(query: str, mode: str = "all", limit: int = 5) -> list[dict]:
    q_clean = re.sub(r"[^a-z0-9\u0600-\u06ff]+", "", (query or "").lower())
    if len(q_clean) < 2:
        return []

    scored = []
    if mode in ("all", "movie"):
        m_rows = sb_get("/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,rate,tmdb_rating&order=id.desc&limit=250") or []
        for r in m_rows:
            titles = [r.get("title_en"), r.get("scraped_title"), r.get("title_ar")]
            best = max([_fuzzy_score(q_clean, t) for t in titles if t] or [0.0])
            if best >= 0.52:
                scored.append((best, {"kind": "movie", "row": r}))

    if mode in ("all", "series"):
        s_rows = sb_get("/series?select=id,parsed_title,title_ar,title_en,release_year,rate,tmdb_rating&order=id.desc&limit=250") or []
        for r in s_rows:
            titles = [r.get("title_en"), r.get("parsed_title"), r.get("title_ar")]
            best = max([_fuzzy_score(q_clean, t) for t in titles if t] or [0.0])
            if best >= 0.52:
                scored.append((best, {"kind": "series", "row": r}))

    scored.sort(key=lambda x: x[0], reverse=True)
    return [item for _, item in scored[:limit]]


def _send_did_you_mean(chat_id: int, query: str, suggestions: list[dict], message_id: int = None, reason_text: str = ""):
    buttons = []
    for entry in suggestions:
        kind = entry["kind"]
        row = entry["row"]
        title = pick_english_title(row, kind=kind)
        yr = str(pick_basic_or_tmdb(row, ["year", "scraped_year", "release_year"], ["release_date"], ""))[:4]
        icon = "🎬" if kind == "movie" else "📺"
        label = f"{icon} {title}" + (f" ({yr})" if yr else "")
        if len(label) > 62:
            label = label[:59] + "..."
        cb = f"movie_{row['id']}_home" if kind == "movie" else f"series_{row['id']}_home"
        buttons.append([{"text": label, "callback_data": cb}])

    buttons.append([{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}])
    prefix = f"{reason_text}\n\n" if reason_text else f"😕 لم أجد نتيجة مباشرة لـ <b>{esc(query)}</b>.\n"
    send_message(
        chat_id,
        f"{prefix}🤔 <b>هل تقصد:</b>",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def run_search_view(chat_id: int, query: str, mode: str, page: int = 0, message_id: int = None):
    if _is_banned_query(query):
        fallback_items, _ = fetch_latest_movies(offset=0, limit=4)
        _send_did_you_mean(
            chat_id=chat_id,
            query=query,
            suggestions=fallback_items,
            message_id=message_id,
            reason_text="⚠️ هذه الكلمة غير متاحة في البحث، إليك بعض الترشيحات المتاحة:",
        )
        return

    combined = []
    if mode in ("all", "movie"):
        for m in search_movies_smart(query, limit=24):
            combined.append({"kind": "movie", "row": m})
    if mode in ("all", "series"):
        for s in search_series_smart(query, limit=24):
            combined.append({"kind": "series", "row": s})

    if not combined:
        suggestions = find_fuzzy_suggestions(query, mode=mode, limit=5)
        if suggestions:
            _send_did_you_mean(chat_id, query, suggestions, message_id=message_id)
            return

        send_message(
            chat_id,
            f"😕 لم أجد نتائج مطابقة لـ <b>{esc(query)}</b>.\nجرّب كلمة أبسط أو بالإنجليزية.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]]},
            message_id=message_id,
        )
        return

    start = page * PAGE_SIZE
    page_items = combined[start : start + PAGE_SIZE]
    has_more = (start + PAGE_SIZE) < len(combined)
    if not page_items and page > 0:
        page = 0
        page_items = combined[0:PAGE_SIZE]
        has_more = PAGE_SIZE < len(combined)

    encoded_q = quote(query[:40])
    mode_label = {"movie": "أفلام", "series": "مسلسلات", "all": "الكل"}.get(mode, "الكل")

    markup = build_paginated_markup(
        items=page_items,
        page=page,
        has_more=has_more,
        prev_cb=f"srch_{mode}_{page - 1}_{encoded_q}",
        next_cb=f"srch_{mode}_{page + 1}_{encoded_q}",
        back_cb="home",
    )
    send_message(
        chat_id,
        f"🔎 نتائج البحث ({mode_label}) عن <b>{esc(query)}</b> — صفحة <b>{page + 1}</b>:",
        reply_markup=markup,
        message_id=message_id,
    )

import random

RANDOM_GENRES = [
    ("رعب", "Horror"),
    ("أكشن", "Action"),
    ("كوميدي", "Comedy"),
    ("دراما", "Drama"),
    ("خيال علمي", "Sci-Fi"),
    ("غموض", "Mystery"),
    ("رومانسي", "Romance"),
    ("جريمة", "Crime"),
]


def _extract_rating_num(row: dict) -> float:
    raw = pick_basic_or_tmdb(
        row,
        basic_keys=["rate", "rating", "imdb_rating"],
        tmdb_keys=["tmdb_rating", "vote_average"],
        default=None,
    )
    if raw is None:
        return -1.0
    try:
        cleaned = str(raw).split("/")[0].strip()
        return float(cleaned)
    except (ValueError, TypeError):
        return -1.0

GENRE_ALIASES = {
    "horror": ["horror", "رعب"],
    "action": ["action", "أكشن", "اكشن"],
    "comedy": ["comedy", "كوميدي", "كوميديا"],
    "drama": ["drama", "دراما"],
    "sci-fi": ["sci-fi", "science fiction", "خيال علمي"],
    "mystery": ["mystery", "غموض"],
    "romance": ["romance", "رومانسي", "رومانسية"],
    "crime": ["crime", "جريمة"],
    "thriller": ["thriller", "إثارة", "اثارة", "غموض"],
    "adventure": ["adventure", "مغامرات", "مغامرة"],
    "animation": ["animation", "أنمي", "انمي", "رسوم متحركة"],
    "family": ["family", "عائلي", "عائليه"],
    "fantasy": ["fantasy", "فانتازيا"],
}


def _matches_genre(row: dict, genre_en: str) -> bool:
    if not genre_en or genre_en == "any":
        return True

    key = genre_en.strip().lower()
    terms = GENRE_ALIASES.get(key, [key])

    val = pick_basic_or_tmdb(
        row,
        basic_keys=["category", "genre", "genres"],
        tmdb_keys=["genres", "genre_names"],
        default="",
    )
    if isinstance(val, list):
        haystack = " ".join(str(x) for x in val).lower()
    else:
        haystack = str(val or "").lower()

    haystack_norm = normalize_query(haystack)
    for t in terms:
        t_low = t.lower()
        t_norm = normalize_query(t)
        if (t_low and t_low in haystack) or (t_norm and t_norm in haystack_norm):
            return True
    return False


def show_random_type_menu(chat_id: int, message_id: int = None):
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🎬 فيلم", "callback_data": "rnd_type_movie"},
                {"text": "📺 مسلسل", "callback_data": "rnd_type_series"},
            ],
            [
                {"text": "🎲 أي نوع (فيلم أو مسلسل)", "callback_data": "rnd_type_any"},
            ],
            [
                {"text": "🔙 القائمة الرئيسية", "callback_data": "home"},
            ],
        ]
    }
    send_message(
        chat_id,
        "🎲 <b>اقتراح عشوائي ذكي</b>\nأولاً، اختر النوع اللي حابب تقترح منه:",
        reply_markup=keyboard,
        message_id=message_id,
    )


def show_random_genre_menu(chat_id: int, media_kind: str, message_id: int = None):
    rows = []
    temp_row = []
    for label_ar, genre_en in RANDOM_GENRES:
        temp_row.append(
            {"text": label_ar, "callback_data": f"rnd_gen_{media_kind}_{genre_en}"}
        )
        if len(temp_row) == 2:
            rows.append(temp_row)
            temp_row = []
    if temp_row:
        rows.append(temp_row)

    rows.append([{"text": "🎲 أي تصنيف", "callback_data": f"rnd_gen_{media_kind}_any"}])
    rows.append([{"text": "🔙 رجوع لاختيار النوع", "callback_data": "rnd_start"}])

    kind_ar = "فيلم" if media_kind == "movie" else "مسلسل" if media_kind == "series" else "أي نوع"
    send_message(
        chat_id,
        f"🎭 <b>النوع:</b> {kind_ar}\nثانياً، اختر التصنيف المطلوب:",
        reply_markup={"inline_keyboard": rows},
        message_id=message_id,
    )


def show_random_rating_menu(chat_id: int, media_kind: str, genre_en: str, message_id: int = None):
    keyboard = {
        "inline_keyboard": [
            [
                {
                    "text": "⭐ تقييم مرتفع",
                    "callback_data": f"rnd_pick_{media_kind}_{genre_en}_high",
                },
                {
                    "text": "📉 تقييم منخفض",
                    "callback_data": f"rnd_pick_{media_kind}_{genre_en}_low",
                },
            ],
            [
                {
                    "text": "🎲 أي تقييم",
                    "callback_data": f"rnd_pick_{media_kind}_{genre_en}_any",
                },
            ],
            [
                {
                    "text": "🔙 رجوع للتصنيفات",
                    "callback_data": f"rnd_type_{media_kind}",
                },
            ],
        ]
    }
    send_message(
        chat_id,
        "⭐ <b>ثالثاً، حدد مستوى التقييم:</b>",
        reply_markup=keyboard,
        message_id=message_id,
    )

def pick_and_send_random_media(
    chat_id: int,
    media_kind: str,
    genre_en: str,
    rating_tier: str,
    message_id: int = None,
):
    candidates = []

    if media_kind in ("movie", "any"):
        m_rows = sb_get("/movies?select=*&order=id.desc&limit=300") or []
        for r in m_rows:
            if _matches_genre(r, genre_en):
                candidates.append(("movie", r))

    if media_kind in ("series", "any"):
        s_rows = sb_get("/series?select=*&order=id.desc&limit=300") or []
        for r in s_rows:
            if _matches_genre(r, genre_en):
                candidates.append(("series", r))

    rated_pool = []
    for kind, row in candidates:
        score = _extract_rating_num(row)
        rated_pool.append((kind, row, score))

    valid_scores = [x for x in rated_pool if x[2] >= 0]

    if rating_tier == "high":
        if valid_scores:
            high_list = [x for x in valid_scores if x[2] >= 6.5]
            if not high_list:
                valid_scores.sort(key=lambda x: x[2], reverse=True)
                high_list = valid_scores[: max(1, len(valid_scores) // 2)]
            pool = [(k, r) for k, r, _ in high_list]
        else:
            pool = [(k, r) for k, r, _ in rated_pool]
    elif rating_tier == "low":
        if valid_scores:
            low_list = [x for x in valid_scores if x[2] < 6.0]
            if not low_list:
                valid_scores.sort(key=lambda x: x[2])
                low_list = valid_scores[: max(1, len(valid_scores) // 2)]
            pool = [(k, r) for k, r, _ in low_list]
        else:
            pool = [(k, r) for k, r, _ in rated_pool]
    else:
        pool = [(k, r) for k, r, _ in rated_pool]

    if not pool:
        send_message(
            chat_id,
            "😔 ملقيناش أعمال مطابقة للفلاتر دي حالياً، جرّب تغيّر التصنيف أو التقييم.",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "🔄 تجربة فلاتر تانية", "callback_data": "rnd_start"}],
                    [{"text": "🔙 القائمة الرئيسية", "callback_data": "home"}],
                ]
            },
            message_id=message_id,
        )
        return

    chosen_kind, chosen_row = random.choice(pool)
    retry_cb = f"rnd_pick_{media_kind}_{genre_en}_{rating_tier}"
    retry_btn = {
        "text": "🎲 اقتراح آخر بنفس الاختيارات",
        "callback_data": retry_cb,
    }

    if chosen_kind == "movie":
        send_movie_card(
            chat_id,
            int(chosen_row["id"]),
            back_cb="rnd_start",
            extra_action_btn=retry_btn,
        )
    else:
        send_series_card(
            chat_id,
            int(chosen_row["id"]),
            back_cb="rnd_start",
            extra_action_btn=retry_btn,
        )
def handle_update(update: dict):

    
    if "message" in update:
        msg = update["message"]
        chat_id = msg["chat"]["id"]
        from_user = msg.get("from") or {}
        text = (msg.get("text") or "").strip()

        if is_duplicate_action(f"msg:{chat_id}:{text}", cooldown_sec=1.2):
            return

        register_or_touch_user(
            chat_id=chat_id,
            username=from_user.get("username") or "",
            first_name=from_user.get("first_name") or "",
        )

        if text.startswith("/start") or text.startswith("/menu"):
            parts = text.split(maxsplit=1)
            arg = parts[1].strip() if len(parts) > 1 else ""
        
            # لو /start جاي مع باراميتر مشاركة، افتح العنصر مباشرة بدون القائمة الرئيسية
            if text.startswith("/start") and arg:
                if arg.startswith("m_"):
                    movie_id = arg[2:].strip()
                    if movie_id:
                        send_movie_card(chat_id, movie_id)
                        return
                elif arg.startswith("s_"):
                    series_id = arg[2:].strip()
                    if series_id:
                        send_series_card(chat_id, series_id)
                        return
                elif arg.startswith("d_"):
                    drama_id = arg[2:].strip()
                    if drama_id:
                        send_drama_series_card(chat_id, drama_id)
                        return
        
            # في الحالات العادية (/menu أو /start بدون arg أو باراميتر غير معروف)
            tg_post("sendMessage", {
                "chat_id": int(chat_id),
                "text": "⌨️ تم تفعيل القائمة السفلية.",
                "reply_markup": reply_home_keyboard(),
            })
            
            show_main_menu(chat_id)
            return
            
        if text == "🏠 القائمة الرئيسية":
            last_mid = RECENT_MESSAGES.get(chat_id)
            if last_mid:
                delete_message(chat_id, last_mid)
            if msg.get("message_id"):
                delete_message(chat_id, msg["message_id"])
            show_main_menu(chat_id, delete_prev=False)
            return
        elif arg.startswith("ds_") and arg[3:].isdigit():
            send_drama_series_card(chat_id, int(arg[3:]))
            return
        elif arg.startswith("d_") and arg[2:].isdigit():
            send_drama_series_card(chat_id, int(arg[2:]))
            return

            
        if len(text) < 2:
            send_message(
                chat_id,
                "اكتب اسم الفيلم أو المسلسل (حرفين على الأقل) 🔍",
                reply_markup={"inline_keyboard": [[{"text": "🔙 القائمة الرئيسية", "callback_data": "home"}]]},
            )
            return

        mode = get_user_mode(chat_id)
        if mode == "drama":
            st = get_drama_state(chat_id)
            run_drama_search(
                chat_id,
                text,
                section=st.get("section", "all"),
                lang_code=st.get("lang", "all"),
                page=0,
            )
            return
        run_search_view(chat_id, text, mode=mode, page=0)

    elif "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb["id"]
        from_user = cb.get("from") or {}
        msg_obj = cb.get("message") or {}
        chat_id = (msg_obj.get("chat") or {}).get("id")
        message_id = msg_obj.get("message_id")
        data = cb.get("data", "")

        if not chat_id:
            answer_callback(cb_id)
            return

        if not consume_button_once(cb_id, chat_id, message_id, data, persist_db=True):
            answer_callback(cb_id, "تم استخدام هذا الزر مسبقاً")
            return

        register_or_touch_user(
            chat_id=chat_id,
            username=from_user.get("username") or "",
            first_name=from_user.get("first_name") or "",
        )

        if data == "home":
            answer_callback(cb_id)
            show_main_menu(chat_id, message_id=message_id)

        elif data == "mode_movie":
            answer_callback(cb_id)
            set_user_mode(chat_id, "movie")
            send_message(
                chat_id,
                "🎬 <b>وضع البحث عن فيلم مفعّل</b>\nاكتب اسم الفيلم الآن:",
                reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]]},
                message_id=message_id,
            )

        elif data == "mode_series":
            answer_callback(cb_id)
            set_user_mode(chat_id, "series")
            send_message(
                chat_id,
                "📺 <b>وضع البحث عن مسلسل مفعّل</b>\nاكتب اسم المسلسل الآن:",
                reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]]},
                message_id=message_id,
            )

        elif data.startswith("my_subs_"):
            answer_callback(cb_id)
            show_my_subscriptions(chat_id, page=int(data.split("_")[2]), message_id=message_id)

        elif data.startswith("share_"):
            answer_callback(cb_id, "تم إرسال الرابط")
                rest = data.replace("share_", "", 1)
            if rest.startswith("m_") and rest[2:].isdigit():
                send_share_link_message(chat_id, f"m_{rest[2:]}", "الفيلم")
            elif rest.startswith("s_") and rest[2:].isdigit():
                send_share_link_message(chat_id, f"s_{rest[2:]}", "المسلسل")
            elif rest.startswith("ep_") and rest[3:].isdigit():
                send_share_link_message(chat_id, f"ep_{rest[3:]}", "الحلقة")
            elif rest.startswith("ds_") and rest[3:].isdigit():
                send_share_link_message(chat_id, f"ds_{rest[3:]}", "المسلسل")
        
        elif data.startswith("unsub_"):
            _, sub_id, pg = data.split("_")
            http_json_request(
                "DELETE",
                f"{SUPABASE_REST}/bot_subscriptions?id=eq.{int(sub_id)}&chat_id=eq.{chat_id}",
                extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
            )
            clear_message_markup(chat_id, message_id)
            answer_callback(cb_id, "تم إلغاء المتابعة")
            show_my_subscriptions(chat_id, page=int(pg), message_id=message_id)

        elif data.startswith("sub_movie_"):
            mid = int(data.split("_")[2])
            rows = sb_get(f"/movies?id=eq.{mid}&limit=1")
            if rows:
                title_en = pick_english_title(rows[0], "movie")
                mkey = make_media_key(rows[0], "movie")
                now_sub = toggle_subscription(chat_id, "movie", mkey, title_en, "available")
                clear_message_markup(chat_id, message_id)
                answer_callback(cb_id, "تمت متابعة الفيلم 🔔" if now_sub else "تم إلغاء المتابعة 🔕")
            else:
                answer_callback(cb_id, "غير متاح")

        elif data.startswith("sub_series_"):
            sid = int(data.split("_")[2])
            rows = sb_get(f"/series?id=eq.{sid}&limit=1")
            if rows:
                title_en = pick_english_title(rows[0], "series")
                mkey = make_media_key(rows[0], "series")
                eps = sb_get(
                    f"/episodes?select=season_number,episode_number&series_id=eq.{sid}"
                    f"&order=season_number.desc,episode_number.desc&limit=1"
                )
                latest_tag = f"S{eps[0]['season_number']}E{eps[0]['episode_number']}" if eps else ""
                now_sub = toggle_subscription(chat_id, "series", mkey, title_en, latest_tag)
                clear_message_markup(chat_id, message_id)
                answer_callback(cb_id, "تمت متابعة المسلسل 🔔" if now_sub else "تم إلغاء المتابعة 🔕")
            else:
                answer_callback(cb_id, "غير متاح")

        elif data.startswith("cat_menu_"):
            answer_callback(cb_id)
            show_categories_menu(chat_id, page=int(data.split("_")[2]), message_id=message_id)

        elif data.startswith("lang_menu_"):
            answer_callback(cb_id)
            show_languages_menu(chat_id, page=int(data.split("_")[2]), message_id=message_id)

        elif data.startswith("cat_go_"):
            answer_callback(cb_id)
            _, _, genre_en, pg = data.split("_")
            items, has_more = fetch_by_genre(genre_en, offset=int(pg) * PAGE_SIZE, limit=PAGE_SIZE)
            show_paginated_list(
                chat_id=chat_id,
                header_title=f"قسم {genre_en}",
                items=items,
                page=int(pg),
                has_more=has_more,
                base_prefix=f"cat_go_{genre_en}",
                back_cb="cat_menu_0",
                message_id=message_id,
            )

        elif data.startswith("lang_go_"):
            answer_callback(cb_id)
            _, _, lang_name, pg = data.split("_")
            items, has_more = fetch_by_language(lang_name, offset=int(pg) * PAGE_SIZE, limit=PAGE_SIZE)
            show_paginated_list(
                chat_id=chat_id,
                header_title=f"لغة {lang_name}",
                items=items,
                page=int(pg),
                has_more=has_more,
                base_prefix=f"lang_go_{lang_name}",
                back_cb="lang_menu_0",
                message_id=message_id,
            )

        elif data.startswith("list_movies_"):
            answer_callback(cb_id)
            pg = int(data.split("_")[2])
            items, has_more = fetch_latest_movies(offset=pg * PAGE_SIZE, limit=PAGE_SIZE)
            show_paginated_list(
                chat_id=chat_id,
                header_title="أحدث الأفلام",
                items=items,
                page=pg,
                has_more=has_more,
                base_prefix="list_movies",
                back_cb="home",
                message_id=message_id,
            )

        elif data.startswith("list_series_"):
            answer_callback(cb_id)
            pg = int(data.split("_")[2])
            items, has_more = fetch_latest_series(offset=pg * PAGE_SIZE, limit=PAGE_SIZE)
            show_paginated_list(
                chat_id=chat_id,
                header_title="أحدث المسلسلات",
                items=items,
                page=pg,
                has_more=has_more,
                base_prefix="list_series",
                back_cb="home",
                message_id=message_id,
            )

        elif data.startswith("srch_"):
            answer_callback(cb_id)
            parts = data.split("_", 3)
            mode = parts[1]
            pg = int(parts[2])
            query = parts[3] if len(parts) > 3 else ""
            run_search_view(chat_id, query, mode=mode, page=pg, message_id=message_id)

        elif data.startswith("movie_"):
            answer_callback(cb_id)
            parts = data.split("_", 2)
            mid = int(parts[1])
            back_cb = parts[2] if len(parts) > 2 and parts[2] else "home"
            send_movie_card(chat_id, mid, back_cb=back_cb)

        elif data.startswith("series_"):
            answer_callback(cb_id)
            parts = data.split("_", 2)
            sid = int(parts[1])
            back_cb = parts[2] if len(parts) > 2 and parts[2] else "home"
            send_series_card(chat_id, sid, back_cb=back_cb)

        elif data.startswith("season_"):
            answer_callback(cb_id)
            _, sid, sn, pg = data.split("_")
            send_season_episodes(chat_id, int(sid), int(sn), page=int(pg), message_id=message_id)

        elif data.startswith("ep_"):
            answer_callback(cb_id)
            _, epid, sn, pg = data.split("_")
            send_episode_links(chat_id, int(epid), season_num=int(sn), ep_page=int(pg))

        elif data == "rnd_start":
            answer_callback(cb_id)
            show_random_type_menu(chat_id, message_id=message_id)

        elif data.startswith("rnd_type_"):
            answer_callback(cb_id)
            media_kind = data.replace("rnd_type_", "", 1)
            show_random_genre_menu(chat_id, media_kind=media_kind, message_id=message_id)

        elif data.startswith("rnd_gen_"):
            answer_callback(cb_id)
            # الصيغة: rnd_gen_<kind>_<genre>
            rest = data.replace("rnd_gen_", "", 1)
            media_kind, genre_en = rest.split("_", 1)
            show_random_rating_menu(
                chat_id,
                media_kind=media_kind,
                genre_en=genre_en,
                message_id=message_id,
            )

        elif data.startswith("rnd_pick_"):
            answer_callback(cb_id)
            # الصيغة: rnd_pick_<kind>_<genre>_<rating_tier>
            rest = data.replace("rnd_pick_", "", 1)
            media_kind, genre_en, rating_tier = rest.rsplit("_", 2)
            pick_and_send_random_media(
                chat_id=chat_id,
                media_kind=media_kind,
                genre_en=genre_en,
                rating_tier=rating_tier,
                message_id=message_id,
            )

        elif data.startswith("franchises_"):
            answer_callback(cb_id)
            pg = int(data.split("_")[1])
            show_franchises_menu(chat_id, page=pg, message_id=message_id)

        elif data == "disclaimer":
            answer_callback(cb_id)
            send_message(
                chat_id,
                DISCLAIMER_TEXT,
                reply_markup={
                    "inline_keyboard": [
                        [{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]
                    ]
                },
                message_id=message_id,
            )

        elif data == "drm_hub":
            answer_callback(cb_id)
            show_drama_hub(chat_id, message_id=message_id)

        elif data.startswith("drm_sec_"):
            answer_callback(cb_id)
            section = data.replace("drm_sec_", "", 1)
            show_drama_section_menu(chat_id, section=section, message_id=message_id)

        elif data.startswith("drm_mode_"):
            answer_callback(cb_id)
            _, _, section, lang_code = data.split("_", 3)
            set_user_mode(chat_id, "drama")
            set_drama_state(chat_id, section=section, lang=lang_code)
            sec_lbl = dict(DRAMA_SECTIONS).get(section, "الكل")
            lang_lbl = _lang_code_to_ar(lang_code)
            send_message(
                chat_id,
                f"🔎 <b>وضع البحث في المسلسلات مفعّل</b>\n"
                f"القسم: <b>{esc(sec_lbl)}</b> | النسخة: <b>{esc(lang_lbl)}</b>\n\n"
                "اكتب اسم المسلسل الآن:",
                reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": "drm_hub"}]]},
                message_id=message_id,
            )

        elif data.startswith("drm_list_"):
            answer_callback(cb_id)
            _, _, section, lang_code, pg = data.split("_", 4)
            page = int(pg)
            items, has_more = fetch_drama_list(section, lang_code, page=page, limit=PAGE_SIZE)
            if not items and page == 0:
                send_message(
                    chat_id,
                    "😕 لا توجد مسلسلات متاحة في هذا الفلتر حالياً.",
                    reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": f"drm_sec_{section}"}]]},
                    message_id=message_id,
                )
                return

            buttons = []
            for en in items:
                r = en["series"]
                lv = en["lang"]
                title = pick_drama_title(r)
                yr = str(r.get("release_year") or "")[:4]
                tag = f" [{lv}]" if lv in ("مترجم", "مدبلج") else ""
                label = f"📺 {title}{tag}" + (f" ({yr})" if yr else "")
                if len(label) > 62:
                    label = label[:59] + "..."
                lang_param = "dub" if lv == "مدبلج" else ("sub" if lv == "مترجم" else "all")
                buttons.append([{"text": label, "callback_data": f"drm_card_{r['id']}_{lang_param}"}])

            nav = []
            if page > 0:
                nav.append({"text": "⬅️ السابق", "callback_data": f"drm_list_{section}_{lang_code}_{page - 1}"})
            if has_more:
                nav.append({"text": "التالي ➡️", "callback_data": f"drm_list_{section}_{lang_code}_{page + 1}"})
            if nav:
                buttons.append(nav)
            buttons.append([{"text": "🔙 رجوع", "callback_data": f"drm_sec_{section}"}])

            send_message(
                chat_id,
                f"📋 <b>المسلسلات</b> — صفحة <b>{page + 1}</b>:",
                reply_markup={"inline_keyboard": buttons},
                message_id=message_id,
            )

        elif data.startswith("drm_srch_"):
            answer_callback(cb_id)
            parts = data.split("_", 5)
            _, _, section, lang_code, pg, enc_q = parts
            run_drama_search(chat_id, enc_q, section=section, lang_code=lang_code, page=int(pg), message_id=message_id)

        elif data.startswith("drm_card_"):
            answer_callback(cb_id)
            _, _, sid, lang_code = data.split("_", 3)
            send_drama_series_card(chat_id, int(sid), lang_code=lang_code)

        elif data.startswith("drm_sea_"):
            answer_callback(cb_id)
            _, _, sid, sn, lang_code, pg = data.split("_", 5)
            page = int(pg)
            offset = page * PAGE_SIZE
            variant_ar = _lang_code_to_ar(lang_code)
            q = (
                f"/episodes?select=id,episode_number,title,language"
                f"&series_id=eq.{int(sid)}&season_number=eq.{int(sn)}"
            )
            if variant_ar in ("مترجم", "مدبلج"):
                q += f"&language=ilike.{quote(f'*{variant_ar}*')}"
            q += f"&order=episode_number.asc&offset={offset}&limit={PAGE_SIZE + 1}"
            eps = drama_get(q)
            has_more = len(eps) > PAGE_SIZE
            page_eps = eps[:PAGE_SIZE]

            if not page_eps and page == 0:
                send_message(
                    chat_id,
                    "❌ لا توجد حلقات لهذه النسخة في هذا الموسم.",
                    reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": f"drm_card_{sid}_{lang_code}"}]]},
                    message_id=message_id,
                )
                return

            buttons = []
            for ep in page_eps:
                ep_lang = normalize_ep_lang(ep.get("language"))
                label = f"الحلقة {ep['episode_number']} [{ep_lang}]"
                buttons.append([
                    {
                        "text": label,
                        "web_app": {"url": f"{WEBAPP_BASE_URL}/watch.html?type=drama_episode&id={ep['id']}"},
                    }
                ])

            nav = []
            if page > 0:
                nav.append({"text": "⬅️ السابق", "callback_data": f"drm_sea_{sid}_{sn}_{lang_code}_{page - 1}"})
            if has_more:
                nav.append({"text": "التالي ➡️", "callback_data": f"drm_sea_{sid}_{sn}_{lang_code}_{page + 1}"})
            if nav:
                buttons.append(nav)
            buttons.append([{"text": "🔙 رجوع للمسلسل", "callback_data": f"drm_card_{sid}_{lang_code}"}])

            send_message(
                chat_id,
                f"🎬 <b>حلقات الموسم {sn}</b> — صفحة <b>{page + 1}</b>:",
                reply_markup={"inline_keyboard": buttons},
                message_id=message_id,
            )

        elif data.startswith("drm_sub_"):
            _, _, sid, lang_code = data.split("_", 3)
            variant_ar = _lang_code_to_ar(lang_code)
            sub_key = variant_ar if variant_ar in ("مترجم", "مدبلج") else "الكل"
            eps = drama_get(
                f"/episodes?select=season_number,episode_number&series_id=eq.{int(sid)}"
                f"&order=season_number.desc,episode_number.desc&limit=1"
            )
            last_ep = f"S{eps[0]['season_number']}E{eps[0]['episode_number']}" if eps else ""
            now_sub = toggle_drama_subscription(chat_id, int(sid), sub_key, last_ep)
            clear_message_markup(chat_id, message_id)
            answer_callback(cb_id, f"تمت متابعة ({sub_key}) 🔔" if now_sub else f"تم إلغاء متابعة ({sub_key}) 🔕")

        elif data.startswith("drm_subs_"):
            answer_callback(cb_id)
            pg = int(data.split("_")[2])
            offset = max(0, pg) * PAGE_SIZE
            subs = drama_get(
                f"/drama_subscriptions?select=id,series_id,lang_variant,last_known_ep"
                f"&chat_id=eq.{int(chat_id)}&order=id.desc&offset={offset}&limit={PAGE_SIZE + 1}"
            )
            has_more = len(subs) > PAGE_SIZE
            chunk = subs[:PAGE_SIZE]
            if not chunk and pg == 0:
                send_message(
                    chat_id,
                    "🔔 لا توجد متابعات للمسلسلات حالياً.",
                    reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": "drm_hub"}]]},
                    message_id=message_id,
                )
                return

            buttons = []
            for s in chunk:
                sid = int(s["series_id"])
                lv = s.get("lang_variant") or "الكل"
                lang_param = "dub" if lv == "مدبلج" else ("sub" if lv == "مترجم" else "all")
                s_rows = drama_get(f"/series?select=title_en,parsed_title&id=eq.{sid}&limit=1")
                title = (s_rows[0].get("title_en") or s_rows[0].get("parsed_title") or f"#{sid}") if s_rows else f"#{sid}"
                buttons.append([
                    {"text": f"❌ إلغاء ({title[:20]} [{lv}])", "callback_data": f"drm_unsub_{s['id']}_{pg}"},
                    {"text": "📺 عرض", "callback_data": f"drm_card_{sid}_{lang_param}"},
                ])
            nav = []
            if pg > 0:
                nav.append({"text": "⬅️ السابق", "callback_data": f"drm_subs_{pg - 1}"})
            if has_more:
                nav.append({"text": "التالي ➡️", "callback_data": f"drm_subs_{pg + 1}"})
            if nav:
                buttons.append(nav)
            buttons.append([{"text": "🔙 رجوع", "callback_data": "drm_hub"}])

            send_message(
                chat_id,
                f"🔔 <b>متابعات المسلسلات</b> — صفحة <b>{pg + 1}</b>:",
                reply_markup={"inline_keyboard": buttons},
                message_id=message_id,
            )

        elif data.startswith("drm_unsub_"):
            _, _, sub_id, pg = data.split("_", 3)
            drama_delete(f"/drama_subscriptions?id=eq.{int(sub_id)}&chat_id=eq.{int(chat_id)}")
            clear_message_markup(chat_id, message_id)
            answer_callback(cb_id, "تم إلغاء المتابعة")
            send_message(
                chat_id,
                "تم إلغاء المتابعة. اضغط لفتح القائمة:",
                reply_markup={"inline_keyboard": [[{"text": "🔔 متابعات المسلسلات", "callback_data": f"drm_subs_{int(pg)}"}]]},
                message_id=message_id,
            )

        elif data.startswith("drm_fr_"):
            answer_callback(cb_id)
            pg = int(data.split("_")[2])
            offset = max(0, pg) * PAGE_SIZE
            frs = drama_get(
                f"/series_franchises?select=id,title&is_active=eq.true"
                f"&order=sort_order.asc,id.desc&offset={offset}&limit={PAGE_SIZE + 1}"
            )
            has_more = len(frs) > PAGE_SIZE
            chunk = frs[:PAGE_SIZE]
            if not chunk and pg == 0:
                send_message(
                    chat_id,
                    "🗂 لا توجد سلاسل مسلسلات مضافة حالياً.",
                    reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": "drm_hub"}]]},
                    message_id=message_id,
                )
                return
        
            sub_ids = get_user_franchise_sub_ids(chat_id, is_drama=True)
            buttons = []
            for f in chunk:
                fid = int(f["id"])
                title = (f.get("title") or "سلسلة").strip()
                is_sub = fid in sub_ids
                buttons.append([
                    {
                        "text": f"🎬 {title[:26]}",
                        "web_app": {"url": f"{WEBAPP_BASE_URL}/franchise.html?source=drama&id={fid}"},
                    },
                    {
                        "text": "🔕 إلغاء" if is_sub else "🔔 متابعة",
                        "callback_data": f"drm_frsub_{fid}_{pg}",
                    },
                ])
        
            nav = []
            if pg > 0:
                nav.append({"text": "⬅️ السابق", "callback_data": f"drm_fr_{pg - 1}"})
            if has_more:
                nav.append({"text": "التالي ➡️", "callback_data": f"drm_fr_{pg + 1}"})
            if nav:
                buttons.append(nav)
            buttons.append([{"text": "🔙 رجوع", "callback_data": "drm_hub"}])
        
            send_message(
                chat_id,
                f"🗂 <b>سلاسل المسلسلات</b> — صفحة <b>{pg + 1}</b>:",
                reply_markup={"inline_keyboard": buttons},
                message_id=message_id,
            )

        elif data.startswith("drm_frsub_"):
            parts = data.split("_")
            fid = int(parts[2])
            pg = int(parts[3]) if len(parts) > 3 else 0
            now_sub = toggle_franchise_sub(chat_id, fid, is_drama=True)
            answer_callback(cb_id, "تمت متابعة السلسلة 🔔" if now_sub else "تم إلغاء متابعة السلسلة 🔕")
        
            offset = max(0, pg) * PAGE_SIZE
            frs = drama_get(
                f"/series_franchises?select=id,title&is_active=eq.true"
                f"&order=sort_order.asc,id.desc&offset={offset}&limit={PAGE_SIZE + 1}"
            )
            has_more = len(frs) > PAGE_SIZE
            chunk = frs[:PAGE_SIZE]
            sub_ids = get_user_franchise_sub_ids(chat_id, is_drama=True)
            buttons = [
                [
                    {
                        "text": f"🎬 {(f.get('title') or 'سلسلة').strip()[:26]}",
                        "web_app": {"url": f"{WEBAPP_BASE_URL}/franchise.html?source=drama&id={int(f['id'])}"},
                    },
                    {
                        "text": "🔕 إلغاء" if int(f["id"]) in sub_ids else "🔔 متابعة",
                        "callback_data": f"drm_frsub_{int(f['id'])}_{pg}",
                    },
                ]
                for f in chunk
            ]
            nav = []
            if pg > 0:
                nav.append({"text": "⬅️ السابق", "callback_data": f"drm_fr_{pg - 1}"})
            if has_more:
                nav.append({"text": "التالي ➡️", "callback_data": f"drm_fr_{pg + 1}"})
            if nav:
                buttons.append(nav)
            buttons.append([{"text": "🔙 رجوع", "callback_data": "drm_hub"}])
            edit_message_reply_markup(chat_id, message_id, {"inline_keyboard": buttons})
        
        elif data.startswith("frsub_"):
            parts = data.split("_")
            fid = int(parts[1])
            pg = int(parts[2]) if len(parts) > 2 else 0
            now_sub = toggle_franchise_sub(chat_id, fid, is_drama=False)
            answer_callback(cb_id, "تمت متابعة السلسلة 🔔" if now_sub else "تم إلغاء متابعة السلسلة 🔕")
        
            offset = max(0, pg) * PAGE_SIZE
            rows = sb_get(
                f"/franchises?select=id,title&is_active=eq.true"
                f"&order=sort_order.asc,id.desc&offset={offset}&limit={PAGE_SIZE + 1}"
            )
            has_more = len(rows) > PAGE_SIZE
            chunk = rows[:PAGE_SIZE]
            sub_ids = get_user_franchise_sub_ids(chat_id, is_drama=False)
            buttons = [
                [
                    {
                        "text": f"🎬 {(f.get('title') or 'سلسلة').strip()[:26]}",
                        "web_app": {"url": f"{WEBAPP_BASE_URL}/franchise.html?id={int(f['id'])}"},
                    },
                    {
                        "text": "🔕 إلغاء" if int(f["id"]) in sub_ids else "🔔 متابعة",
                        "callback_data": f"frsub_{int(f['id'])}_{pg}",
                    },
                ]
                for f in chunk
            ]
            nav = []
            if pg > 0:
                nav.append({"text": "⬅️ السابق", "callback_data": f"franchises_{pg - 1}"})
            if has_more:
                nav.append({"text": "التالي ➡️", "callback_data": f"franchises_{pg + 1}"})
            if nav:
                buttons.append(nav)
            buttons.append([{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}])
            edit_message_reply_markup(chat_id, message_id, {"inline_keyboard": buttons})
        
        elif data == "drm_random":
            answer_callback(cb_id)
            rows = drama_get("/series?select=id&order=id.desc&limit=80")
            if not rows:
                send_message(chat_id, "😕 لا توجد مسلسلات متاحة حالياً.", message_id=message_id)
                return
            pick = random.choice(rows)
            send_drama_series_card(chat_id, int(pick["id"]), lang_code="all")
        
        elif data.startswith("pub_yes_") or data.startswith("pub_no_"):
            if not is_admin(chat_id):
                answer_callback(cb_id, "غير مصرح لك بهذا الإجراء")
                return

            post_id = int(data.split("_")[2])
            rows = sb_get(f"/pending_posts?id=eq.{post_id}&limit=1")
            if not rows:
                answer_callback(cb_id, "المنشور غير موجود")
                clear_message_markup(chat_id, message_id)
                return

            post = rows[0]
            if post.get("status") != "pending":
                answer_callback(cb_id, f"تمت مراجعة هذا المنشور مسبقاً ({post.get('status')})")
                clear_message_markup(chat_id, message_id)
                return

            if data.startswith("pub_no_"):
                http_json_request(
                    "PATCH",
                    f"{SUPABASE_REST}/pending_posts?id=eq.{post_id}",
                    payload={"status": "rejected", "reviewed_at": "now()"},
                    extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
                )
                clear_message_markup(chat_id, message_id)
                answer_callback(cb_id, "تم رفض المنشور ❌")
                send_message(chat_id, f"❌ تم رفض المنشور رقم <b>#{post_id}</b>.", delete_prev=False)
                return

            # الموافقة والنشر في القناة
            if not NEWS_CHANNEL_ID:
                answer_callback(cb_id, "لم يتم ضبط NEWS_CHANNEL_ID في Vercel")
                return

            text_to_send = post.get("content") or ""
            img_url = (post.get("image_url") or "").strip()

            if img_url.startswith(("http://", "https://")):
                pub_res = tg_post(
                    "sendPhoto",
                    {
                        "chat_id": NEWS_CHANNEL_ID,
                        "photo": img_url,
                        "caption": text_to_send[:1015],
                        "parse_mode": "HTML",
                    },
                )
            else:
                pub_res = tg_post(
                    "sendMessage",
                    {
                        "chat_id": NEWS_CHANNEL_ID,
                        "text": text_to_send[:4000],
                        "parse_mode": "HTML",
                        "disable_web_page_preview": False,
                    },
                )

            if pub_res and pub_res.get("ok"):
                http_json_request(
                    "PATCH",
                    f"{SUPABASE_REST}/pending_posts?id=eq.{post_id}",
                    payload={"status": "published", "reviewed_at": "now()"},
                    extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
                )
                clear_message_markup(chat_id, message_id)
                answer_callback(cb_id, "تم النشر في القناة بنجاح ✅")
                send_message(chat_id, f"✅ تم نشر المنشور رقم <b>#{post_id}</b> في القناة.", delete_prev=False)
            else:
                answer_callback(cb_id, "فشل النشر! تأكد إن البوت أدمن في القناة")

                

def record_and_get_views(table_name: str, row_id: int, current_val=0) -> int:
    res = http_json_request(
        "POST",
        f"{SUPABASE_REST}/rpc/increment_media_views",
        payload={"p_table": table_name, "p_id": int(row_id)},
        extra_headers=HEADERS_SB,
    )
    if isinstance(res, int):
        return res
    if isinstance(res, list) and res and isinstance(res[0], int):
        return res[0]
    try:
        return int(current_val or 0) + 1
    except Exception:
        return 1

# ==========================================
# نقطة الدخول لـ Vercel
# ==========================================
class handler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_length)
        try:
            update = json.loads(body.decode("utf-8")) if body else {}
            if isinstance(update, dict):
                handle_update(update)
        except Exception as e:
            print("Webhook Error:", e)

        self.send_response(200)
        self.send_header("Content-type", "application/json")
        self.end_headers()
        self.wfile.write(b'{"ok":true}')

    def do_GET(self):
        self.send_response(200)
        self.send_header("Content-type", "text/plain; charset=utf-8")
        self.end_headers()
        self.wfile.write("Fashar Bot Webhook is running!".encode("utf-8"))

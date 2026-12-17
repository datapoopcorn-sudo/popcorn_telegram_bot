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

TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}" if BOT_TOKEN else ""
SUPABASE_REST = (
    f"https://{SUPABASE_PROJECT_ID}.supabase.co/rest/v1"
    if SUPABASE_PROJECT_ID
    else ""
)

HEADERS_SB = {
    "apikey": SUPABASE_API_KEY,
    "Authorization": f"Bearer {SUPABASE_API_KEY}",
    "Content-Type": "application/json",
    "Prefer": "return=representation",
}

PAGE_SIZE = 6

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

# ذاكرة احتياطية سريعة داخل نفس الـ instance لو جدول الحالة غير متاح
MEMORY_MODES = {}


# ==========================================
# أدوات الشبكة وتليجرام
# ==========================================
def http_json_request(method: str, url: str, payload: dict = None, extra_headers: dict = None):
    if not url:
        return None
    headers = {"User-Agent": "FasharBot/2.0"}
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
        print("BOT_TOKEN is missing")
        return None
    return http_json_request("POST", f"{TG_API}/{method}", payload=payload)


def send_message(chat_id: int, text: str, reply_markup: dict = None, message_id: int = None):
    if len(text) > 4000:
        text = text[:3997] + "..."
    if message_id:
        payload = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = tg_post("editMessageText", payload)
        if res and res.get("ok"):
            return

    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    tg_post("sendMessage", payload)


def send_photo(chat_id: int, photo_url: str, caption: str, reply_markup: dict = None):
    if len(caption) > 1015:
        caption = caption[:1012] + "..."
    payload = {
        "chat_id": chat_id,
        "photo": photo_url,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    res = tg_post("sendPhoto", payload)
    if not res or not res.get("ok"):
        send_message(chat_id, caption, reply_markup=reply_markup)


def answer_callback(callback_id: str, text: str = ""):
    payload = {"callback_query_id": callback_id}
    if text:
        payload["text"] = text[:190]
    tg_post("answerCallbackQuery", payload)


# ==========================================
# أدوات النصوص والبحث الذكي
# ==========================================
def esc(val) -> str:
    if val is None:
        return ""
    return html.escape(str(val).strip())


def normalize_query(text: str) -> str:
    s = (text or "").strip().lower()
    s = re.sub(r"[إأآا]", "ا", s)
    s = re.sub(r"[ىي]", "ي", s)
    s = re.sub(r"ة", "ه", s)
    s = re.sub(r"[^\w\s\u0600-\u06FF-]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s


def build_ilike_tokens(query: str) -> list[str]:
    norm = normalize_query(query)
    raw = (query or "").strip()
    tokens = []
    for candidate in [raw, norm] + norm.split(" "):
        c = candidate.strip()
        if len(c) >= 2 and c not in tokens:
            tokens.append(c)
    return tokens[:4]


def pick_english_title(row: dict, kind: str = "movie") -> str:
    if kind == "movie":
        candidates = [
            row.get("title_en"),
            row.get("scraped_title"),
            row.get("title_ar"),
        ]
    else:
        candidates = [
            row.get("title_en"),
            row.get("parsed_title"),
            row.get("title_ar"),
        ]
    for c in candidates:
        if c and str(c).strip():
            return str(c).strip()
    return "Untitled"


def pick_arabic_story(row: dict) -> str:
    for c in [row.get("story_ar"), row.get("story"), row.get("story_en")]:
        if c and str(c).strip():
            return str(c).strip()
    return "لا يتوفر وصف حالياً."


def pick_arabic_category(row: dict) -> str:
    raw_genres = row.get("genres")
    raw_cat = row.get("category")

    parts = []
    if isinstance(raw_genres, list):
        parts.extend([str(x).strip() for x in raw_genres if str(x).strip()])
    elif isinstance(raw_genres, str) and raw_genres.strip():
        parts.extend([x.strip() for x in re.split(r"[,،/|+]+", raw_genres) if x.strip()])

    en_to_ar = {eng.lower(): ar for eng, ar in GENRE_CATEGORIES}
    en_to_ar.update({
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

    translated = []
    for p in parts:
        ar_name = en_to_ar.get(p.lower())
        if ar_name and ar_name not in translated:
            translated.append(ar_name)
        elif p not in translated:
            translated.append(p)

    if translated:
        return "، ".join(translated)
    if raw_cat and str(raw_cat).strip():
        return str(raw_cat).strip()
    return "غير محدد"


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


# ==========================================
# دوال قاعدة البيانات (Supabase)
# ==========================================
def sb_get(path: str) -> list:
    if not SUPABASE_REST or not SUPABASE_API_KEY:
        return []
    res = http_json_request("GET", f"{SUPABASE_REST}{path}", extra_headers=HEADERS_SB)
    return res if isinstance(res, list) else []


def get_user_mode(chat_id: int) -> str:
    rows = sb_get(f"/bot_user_states?select=search_mode&chat_id=eq.{chat_id}&limit=1")
    if rows and rows[0].get("search_mode"):
        mode = rows[0]["search_mode"]
        MEMORY_MODES[chat_id] = mode
        return mode
    return MEMORY_MODES.get(chat_id, "all")


def set_user_mode(chat_id: int, mode: str):
    MEMORY_MODES[chat_id] = mode
    payload = {"chat_id": chat_id, "search_mode": mode}
    http_json_request(
        "POST",
        f"{SUPABASE_REST}/bot_user_states?on_conflict=chat_id",
        payload=payload,
        extra_headers={**HEADERS_SB, "Prefer": "resolution=merge-duplicates,return=minimal"},
    )


def search_movies_smart(query: str, limit: int = 24) -> list:
    tokens = build_ilike_tokens(query)
    if not tokens:
        return []
    seen_ids = set()
    results = []
    for tok in tokens:
        q = quote(f"*{tok}*")
        rows = sb_get(
            f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,tmdb_rating,rate"
            f"&or=(title_en.ilike.{q},scraped_title.ilike.{q},title_ar.ilike.{q})"
            f"&order=id.desc&limit={limit}"
        )
        for r in rows:
            if r["id"] not in seen_ids:
                seen_ids.add(r["id"])
                results.append(r)
                if len(results) >= limit:
                    return results
    return results


def search_series_smart(query: str, limit: int = 24) -> list:
    tokens = build_ilike_tokens(query)
    if not tokens:
        return []
    seen_ids = set()
    results = []
    for tok in tokens:
        q = quote(f"*{tok}*")
        rows = sb_get(
            f"/series?select=id,parsed_title,title_ar,title_en,release_year,tmdb_rating,rate"
            f"&or=(title_en.ilike.{q},parsed_title.ilike.{q},title_ar.ilike.{q})"
            f"&order=id.desc&limit={limit}"
        )
        for r in rows:
            if r["id"] not in seen_ids:
                seen_ids.add(r["id"])
                results.append(r)
                if len(results) >= limit:
                    return results
    return results


def fetch_by_genre(genre_en: str, offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    q = quote(f"*{genre_en}*")
    movies = sb_get(
        f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,tmdb_rating,rate"
        f"&or=(genres.ilike.{q},category.ilike.{q})"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "movie", "row": m} for m in movies]
    has_more = len(items) > limit
    return items[:limit], has_more


def fetch_by_language(lang_name: str, offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    q = quote(f"*{lang_name}*")
    movies = sb_get(
        f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,tmdb_rating,rate"
        f"&language.ilike.{q}&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "movie", "row": m} for m in movies]
    has_more = len(items) > limit
    return items[:limit], has_more


def fetch_latest_movies(offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    rows = sb_get(
        f"/movies?select=id,scraped_title,title_ar,title_en,year,scraped_year,tmdb_rating,rate"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "movie", "row": r} for r in rows]
    return items[:limit], len(items) > limit


def fetch_latest_series(offset: int = 0, limit: int = PAGE_SIZE) -> tuple[list, bool]:
    rows = sb_get(
        f"/series?select=id,parsed_title,title_ar,title_en,release_year,tmdb_rating,rate"
        f"&order=id.desc&offset={offset}&limit={limit + 1}"
    )
    items = [{"kind": "series", "row": r} for r in rows]
    return items[:limit], len(items) > limit


# ==========================================
# بناء القوائم والـ Pagination
# ==========================================
def main_menu_markup() -> dict:
    return {
        "inline_keyboard": [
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
        ]
    }


def show_main_menu(chat_id: int, message_id: int = None):
    set_user_mode(chat_id, "all")
    text = (
        "🍿 <b>مرحباً بك في بوت فشار</b>\n\n"
        "اختر من القائمة بالأسفل للتصفح أو البحث، أو اكتب اسم الفيلم أو المسلسل مباشرة.\n"
        "• بيانات الأعمال معروضة بالإنجليزية ما عدا الوصف والتصنيف."
    )
    send_message(chat_id, text, reply_markup=main_menu_markup(), message_id=message_id)


def show_categories_menu(chat_id: int, page: int = 0, message_id: int = None):
    per_page = 6
    start = page * per_page
    chunk = GENRE_CATEGORIES[start : start + per_page]
    if not chunk and page > 0:
        page = 0
        chunk = GENRE_CATEGORIES[0:per_page]

    buttons = []
    for i in range(0, len(chunk), 2):
        row = []
        for eng, ar in chunk[i : i + 2]:
            row.append({"text": f"{ar} ({eng})", "callback_data": f"cat_go_{eng}_0"})
        buttons.append(row)

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"cat_menu_{page - 1}"})
    if start + per_page < len(GENRE_CATEGORIES):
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
    per_page = 6
    start = page * per_page
    chunk = LANGUAGE_OPTIONS[start : start + per_page]
    if not chunk and page > 0:
        page = 0
        chunk = LANGUAGE_OPTIONS[0:per_page]

    buttons = []
    for i in range(0, len(chunk), 2):
        row = []
        for eng, ar in chunk[i : i + 2]:
            row.append({"text": f"{ar} ({eng})", "callback_data": f"lang_go_{eng}_0"})
        buttons.append(row)

    nav = []
    if page > 0:
        nav.append({"text": "⬅️ السابق", "callback_data": f"lang_menu_{page - 1}"})
    if start + per_page < len(LANGUAGE_OPTIONS):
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


def build_paginated_results_markup(
    items: list,
    page: int,
    has_more: bool,
    prev_cb: str,
    next_cb: str,
    back_cb: str,
) -> dict:
    buttons = []
    for entry in items:
        kind = entry["kind"]
        row = entry["row"]
        title = pick_english_title(row, kind=kind)
        year = row.get("year") or row.get("scraped_year") or row.get("release_year") or ""
        rating = row.get("tmdb_rating") or row.get("rate") or ""
        icon = "🎬" if kind == "movie" else "📺"
        meta = f" ({year})" if year else ""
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
            f"😕 لا توجد نتائج متاحة حالياً في <b>{esc(header_title)}</b>.",
            reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع", "callback_data": back_cb}]]},
            message_id=message_id,
        )
        return

    markup = build_paginated_results_markup(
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


# ==========================================
# عرض كامل بيانات الفيلم والمسلسل
# ==========================================
def send_movie_card(chat_id: int, movie_id: int, back_cb: str = "home"):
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
    category_ar = pick_arabic_category(m)
    story_ar = pick_arabic_story(m)
    cast_str = format_cast(m.get("cast_members"))

    lines = [f"🎬 <b>{esc(title_en)}</b>"]

    year = m.get("year") or m.get("scraped_year")
    release_date = m.get("release_date")
    if year or release_date:
        lines.append(f"📅 Release: <b>{esc(year or '')}</b>" + (f" ({esc(release_date)})" if release_date else ""))

    rating = m.get("tmdb_rating") or m.get("rate")
    votes = m.get("votes")
    if rating:
        vote_txt = f" ({esc(votes)} votes)" if votes else ""
        lines.append(f"⭐ Rating: <b>{esc(rating)}</b>{vote_txt}")

    runtime = m.get("runtime") or m.get("duration")
    if runtime:
        unit = " min" if str(runtime).isdigit() else ""
        lines.append(f"⏱ Runtime: <b>{esc(runtime)}{unit}</b>")

    if m.get("quality"):
        lines.append(f"🎞 Quality: <b>{esc(m['quality'])}</b>")
    if m.get("language"):
        lines.append(f"🌐 Language: <b>{esc(m['language'])}</b>")
    if m.get("tmdb_id"):
        lines.append(f"🆔 TMDB ID: <code>{esc(m['tmdb_id'])}</code>")
    if m.get("imdb_id"):
        lines.append(f"🎟 IMDb: <code>{esc(m['imdb_id'])}</code>")
    if m.get("tagline_en"):
        lines.append(f"💬 Tagline: <i>{esc(m['tagline_en'])}</i>")

    lines.append(f"🏷 <b>التصنيف:</b> {esc(category_ar)}")
    if cast_str:
        lines.append(f"🎭 Cast: {esc(cast_str)}")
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

    extra_urls = []
    if m.get("trailer_url") and str(m["trailer_url"]).startswith("http"):
        extra_urls.append({"text": "▶️ Trailer", "url": m["trailer_url"]})
    if m.get("source_url") and str(m["source_url"]).startswith("http"):
        extra_urls.append({"text": "🔗 Source", "url": m["source_url"]})
    if extra_urls:
        buttons.append(extra_urls)

    buttons.append([
        {"text": "🔙 رجوع", "callback_data": back_cb},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])

    poster = m.get("mdb_cover_url") or m.get("backdrop_url") or m.get("cover_url")
    if poster and str(poster).startswith("http"):
        send_photo(chat_id, poster, caption, reply_markup={"inline_keyboard": buttons})
    else:
        send_message(chat_id, caption, reply_markup={"inline_keyboard": buttons})


def send_series_card(chat_id: int, series_id: int, back_cb: str = "home", message_id: int = None):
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
    category_ar = pick_arabic_category(s)
    story_ar = pick_arabic_story(s)
    cast_str = format_cast(s.get("cast_members"))

    lines = [f"📺 <b>{esc(title_en)}</b>"]

    year = s.get("release_year")
    release_date = s.get("release_date")
    last_air = s.get("last_air_date")
    if year or release_date:
        lines.append(f"📅 Release: <b>{esc(year or '')}</b>" + (f" ({esc(release_date)})" if release_date else ""))
    if last_air:
        lines.append(f"📡 Last Air Date: <b>{esc(last_air)}</b>")

    rating = s.get("tmdb_rating") or s.get("rate")
    votes = s.get("votes")
    if rating:
        vote_txt = f" ({esc(votes)} votes)" if votes else ""
        lines.append(f"⭐ Rating: <b>{esc(rating)}</b>{vote_txt}")

    if s.get("status"):
        lines.append(f"📌 Status: <b>{esc(s['status'])}</b>")
    if s.get("number_of_seasons") or s.get("number_of_episodes"):
        lines.append(
            f"📚 Seasons: <b>{esc(s.get('number_of_seasons') or '-')}</b> | "
            f"Episodes: <b>{esc(s.get('number_of_episodes') or '-')}</b>"
        )
    if s.get("episode_run_time"):
        lines.append(f"⏱ Runtime: <b>{esc(s['episode_run_time'])}</b>")
    if s.get("quality"):
        lines.append(f"🎞 Quality: <b>{esc(s['quality'])}</b>")
    if s.get("language"):
        lines.append(f"🌐 Language: <b>{esc(s['language'])}</b>")
    if s.get("country"):
        lines.append(f"🌍 Country: <b>{esc(s['country'])}</b>")
    if s.get("networks"):
        lines.append(f"📡 Networks: <b>{esc(s['networks'])}</b>")
    if s.get("tmdb_id"):
        lines.append(f"🆔 TMDB ID: <code>{esc(s['tmdb_id'])}</code>")
    if s.get("imdb_id"):
        lines.append(f"🎟 IMDb: <code>{esc(s['imdb_id'])}</code>")
    if s.get("tagline_en"):
        lines.append(f"💬 Tagline: <i>{esc(s['tagline_en'])}</i>")

    lines.append(f"🏷 <b>التصنيف:</b> {esc(category_ar)}")
    if cast_str:
        lines.append(f"🎭 Cast: {esc(cast_str)}")
    lines.append(f"\n📝 <b>الوصف:</b>\n{esc(story_ar)}")

    caption = "\n".join(lines)

    eps = sb_get(f"/episodes?select=season_number&series_id=eq.{series_id}")
    seasons = sorted(list({e["season_number"] for e in eps if e.get("season_number") is not None}))

    buttons = []
    row = []
    for sn in seasons:
        row.append({"text": f"📂 Season {sn}", "callback_data": f"season_{series_id}_{sn}_0"})
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    extra_urls = []
    if s.get("trailer_url") and str(s["trailer_url"]).startswith("http"):
        extra_urls.append({"text": "▶️ Trailer", "url": s["trailer_url"]})
    if s.get("source_url") and str(s["source_url"]).startswith("http"):
        extra_urls.append({"text": "🔗 Source", "url": s["source_url"]})
    if extra_urls:
        buttons.append(extra_urls)

    buttons.append([
        {"text": "🔙 رجوع", "callback_data": back_cb},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])

    poster = s.get("mdb_cover_url") or s.get("backdrop_url") or s.get("cover_url")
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
        last_tag = " [Final]" if ep.get("is_last_episode") else ""
        label = f"EP {ep_num}" + (f" - {ep_title}" if ep_title else "") + last_tag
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
        f"🎬 <b>Season {season_num} Episodes</b> (Page {page + 1}):",
        reply_markup={"inline_keyboard": buttons},
        message_id=message_id,
    )


def send_episode_links(chat_id: int, ep_id: int, season_num: int, ep_page: int):
    rows = sb_get(f"/episodes?id=eq.{ep_id}&limit=1")
    if not rows:
        send_message(chat_id, "❌ الحلقة غير موجودة.")
        return

    ep = rows[0]
    lines = [f"📺 <b>Season {ep['season_number']} — Episode {ep['episode_number']}</b>"]
    if ep.get("name"):
        lines.append(f"📌 Title: <b>{esc(ep['name'])}</b>")
    if ep.get("air_date"):
        lines.append(f"📅 Air Date: <b>{esc(ep['air_date'])}</b>")
    if ep.get("runtime"):
        lines.append(f"⏱ Runtime: <b>{esc(ep['runtime'])} min</b>")
    if ep.get("is_last_episode"):
        lines.append("🏁 Status: <b>Season Finale</b>")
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
        {"text": "🔙 رجوع للحلقات", "callback_data": f"season_{ep['series_id']}_{season_num}_{ep_page}"},
        {"text": "🏠 الرئيسية", "callback_data": "home"},
    ])
    send_message(chat_id, text, reply_markup={"inline_keyboard": buttons})


# ==========================================
# معالجة البحث والتحديثات
# ==========================================
def run_search_view(chat_id: int, query: str, mode: str, page: int = 0, message_id: int = None):
    combined = []
    if mode in ("all", "movie"):
        for m in search_movies_smart(query, limit=24):
            combined.append({"kind": "movie", "row": m})
    if mode in ("all", "series"):
        for s in search_series_smart(query, limit=24):
            combined.append({"kind": "series", "row": s})

    if not combined:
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

    markup = build_paginated_results_markup(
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


def handle_update(update: dict):
    if "message" in update:
        msg = update["message"]
        chat_id = msg["chat"]["id"]
        text = (msg.get("text") or "").strip()

        if text.startswith("/start") or text.startswith("/menu"):
            show_main_menu(chat_id)
            return

        if len(text) < 2:
            send_message(
                chat_id,
                "اكتب اسم الفيلم أو المسلسل (حرفين على الأقل) 🔍",
                reply_markup={"inline_keyboard": [[{"text": "🔙 القائمة الرئيسية", "callback_data": "home"}]]},
            )
            return

        mode = get_user_mode(chat_id)
        run_search_view(chat_id, text, mode=mode, page=0)

    elif "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb["id"]
        msg_obj = cb.get("message") or {}
        chat_id = (msg_obj.get("chat") or {}).get("id")
        message_id = msg_obj.get("message_id")
        data = cb.get("data", "")

        answer_callback(cb_id)
        if not chat_id:
            return

        if data == "home":
            show_main_menu(chat_id, message_id=message_id)

        elif data == "mode_movie":
            set_user_mode(chat_id, "movie")
            send_message(
                chat_id,
                "🎬 <b>وضع البحث عن فيلم مفعّل</b>\nاكتب اسم الفيلم الآن (بالإنجليزية أو العربية):",
                reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]]},
                message_id=message_id,
            )

        elif data == "mode_series":
            set_user_mode(chat_id, "series")
            send_message(
                chat_id,
                "📺 <b>وضع البحث عن مسلسل مفعّل</b>\nاكتب اسم المسلسل الآن (بالإنجليزية أو العربية):",
                reply_markup={"inline_keyboard": [[{"text": "🔙 رجوع للقائمة الرئيسية", "callback_data": "home"}]]},
                message_id=message_id,
            )

        elif data.startswith("cat_menu_"):
            pg = int(data.split("_")[2])
            show_categories_menu(chat_id, page=pg, message_id=message_id)

        elif data.startswith("lang_menu_"):
            pg = int(data.split("_")[2])
            show_languages_menu(chat_id, page=pg, message_id=message_id)

        elif data.startswith("cat_go_"):
            parts = data.split("_")
            genre_en = parts[2]
            pg = int(parts[3])
            items, has_more = fetch_by_genre(genre_en, offset=pg * PAGE_SIZE, limit=PAGE_SIZE)
            show_paginated_list(
                chat_id=chat_id,
                header_title=f"قسم {genre_en}",
                items=items,
                page=pg,
                has_more=has_more,
                base_prefix=f"cat_go_{genre_en}",
                back_cb="cat_menu_0",
                message_id=message_id,
            )

        elif data.startswith("lang_go_"):
            parts = data.split("_")
            lang_name = parts[2]
            pg = int(parts[3])
            items, has_more = fetch_by_language(lang_name, offset=pg * PAGE_SIZE, limit=PAGE_SIZE)
            show_paginated_list(
                chat_id=chat_id,
                header_title=f"لغة {lang_name}",
                items=items,
                page=pg,
                has_more=has_more,
                base_prefix=f"lang_go_{lang_name}",
                back_cb="lang_menu_0",
                message_id=message_id,
            )

        elif data.startswith("list_movies_"):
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
            parts = data.split("_", 3)
            mode = parts[1]
            pg = int(parts[2])
            query = parts[3] if len(parts) > 3 else ""
            run_search_view(chat_id, query, mode=mode, page=pg, message_id=message_id)

        elif data.startswith("movie_"):
            parts = data.split("_", 2)
            mid = int(parts[1])
            back_cb = parts[2] if len(parts) > 2 and parts[2] else "home"
            send_movie_card(chat_id, mid, back_cb=back_cb)

        elif data.startswith("series_"):
            parts = data.split("_", 2)
            sid = int(parts[1])
            back_cb = parts[2] if len(parts) > 2 and parts[2] else "home"
            send_series_card(chat_id, sid, back_cb=back_cb)

        elif data.startswith("season_"):
            _, sid, sn, pg = data.split("_")
            send_season_episodes(chat_id, int(sid), int(sn), page=int(pg), message_id=message_id)

        elif data.startswith("ep_"):
            _, epid, sn, pg = data.split("_")
            send_episode_links(chat_id, int(epid), season_num=int(sn), ep_page=int(pg))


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
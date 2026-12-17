import json
import os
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
}


def http_json_post(url: str, payload: dict, extra_headers: dict = None):
    if not url:
        return None
    headers = {"Content-Type": "application/json", "User-Agent": "FasharBot/1.0"}
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(payload).encode("utf-8")
    req = Request(url, data=data, headers=headers, method="POST")
    try:
        with urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except (HTTPError, URLError, Exception) as e:
        print(f"POST Error ({url}):", e)
        return None


def http_json_get(url: str, extra_headers: dict = None):
    if not url:
        return []
    headers = {"User-Agent": "FasharBot/1.0"}
    if extra_headers:
        headers.update(extra_headers)
    req = Request(url, headers=headers, method="GET")
    try:
        with urlopen(req, timeout=10) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else []
    except (HTTPError, URLError, Exception) as e:
        print(f"GET Error ({url}):", e)
        return []


def tg_post(method: str, payload: dict):
    if not TG_API:
        print("BOT_TOKEN is missing")
        return
    http_json_post(f"{TG_API}/{method}", payload)


def send_message(chat_id: int, text: str, reply_markup: dict = None):
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    tg_post("sendMessage", payload)


def send_photo(chat_id: int, photo_url: str, caption: str, reply_markup: dict = None):
    if len(caption) > 1000:
        caption = caption[:997] + "..."
    payload = {
        "chat_id": chat_id,
        "photo": photo_url,
        "caption": caption,
        "parse_mode": "HTML",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    tg_post("sendPhoto", payload)


def answer_callback(callback_id: str, text: str = ""):
    payload = {"callback_query_id": callback_id}
    if text:
        payload["text"] = text
    tg_post("answerCallbackQuery", payload)


def sb_get(path: str):
    if not SUPABASE_REST or not SUPABASE_API_KEY:
        print("Supabase env vars are missing")
        return []
    res = http_json_get(f"{SUPABASE_REST}{path}", extra_headers=HEADERS_SB)
    return res if isinstance(res, list) else []


def search_media(query: str):
    q = quote(f"*{query.strip()}*")
    movies = sb_get(
        f"/movies?select=id,scraped_title,title_ar,title_en,year,tmdb_rating"
        f"&or=(scraped_title.ilike.{q},title_ar.ilike.{q},title_en.ilike.{q})"
        f"&order=id.desc&limit=5"
    )
    series = sb_get(
        f"/series?select=id,parsed_title,title_ar,title_en,release_year,tmdb_rating"
        f"&or=(parsed_title.ilike.{q},title_ar.ilike.{q},title_en.ilike.{q})"
        f"&order=id.desc&limit=5"
    )
    return movies, series


def show_main_menu(chat_id: int):
    text = (
        "🍿 <b>أهلاً بيك في بوت فشار!</b>\n\n"
        "ابعتلي اسم أي <b>فيلم</b> أو <b>مسلسل</b> (عربي أو إنجليزي) وهجيبهولك فوراً بكل تفاصيله وجودات التحميل.\n\n"
        "أو اختار من الأزرار تحت 👇"
    )
    markup = {
        "inline_keyboard": [
            [
                {"text": "🎬 أحدث الأفلام", "callback_data": "latest_movies"},
                {"text": "📺 أحدث المسلسلات", "callback_data": "latest_series"},
            ]
        ]
    }
    send_message(chat_id, text, markup)


def send_movie_card(chat_id: int, movie_id: int):
    rows = sb_get(f"/movies?id=eq.{movie_id}&limit=1")
    if not rows:
        send_message(chat_id, "❌ الفيلم مش موجود حالياً.")
        return

    m = rows[0]
    title = m.get("title_ar") or m.get("title_en") or m.get("scraped_title") or "بدون عنوان"
    year = m.get("year") or m.get("scraped_year") or "غير معروف"
    rating = m.get("tmdb_rating") or m.get("rate") or "غير مقيم"
    genres = m.get("genres") or m.get("category") or ""
    story = m.get("story_ar") or m.get("story") or "لا توجد قصة متاحة."

    caption = (
        f"🎬 <b>{title}</b> ({year})\n"
        f"⭐ التقييم: <b>{rating}</b>\n"
    )
    if genres:
        caption += f"🏷 التصنيف: {genres}\n"
    caption += f"\n📝 <b>القصة:</b>\n{story}"

    buttons = []
    dl_row = []
    if m.get("download_720"):
        dl_row.append({"text": "📥 720p", "url": m["download_720"]})
    if m.get("download_480"):
        dl_row.append({"text": "📥 480p", "url": m["download_480"]})
    if m.get("download_240"):
        dl_row.append({"text": "📥 240p", "url": m["download_240"]})
    if dl_row:
        buttons.append(dl_row)

    if m.get("trailer_url"):
        buttons.append([{"text": "▶️ مشاهدة التريلر", "url": m["trailer_url"]}])

    markup = {"inline_keyboard": buttons} if buttons else None
    poster = m.get("mdb_cover_url") or m.get("cover_url")

    if poster and poster.startswith("http"):
        send_photo(chat_id, poster, caption, markup)
    else:
        send_message(chat_id, caption, markup)


def send_series_card(chat_id: int, series_id: int):
    rows = sb_get(f"/series?id=eq.{series_id}&limit=1")
    if not rows:
        send_message(chat_id, "❌ المسلسل مش موجود حالياً.")
        return

    s = rows[0]
    title = s.get("title_ar") or s.get("title_en") or s.get("parsed_title") or "بدون عنوان"
    year = s.get("release_year") or "غير معروف"
    rating = s.get("tmdb_rating") or s.get("rate") or "غير مقيم"
    story = s.get("story_ar") or s.get("story") or "لا توجد قصة متاحة."

    caption = (
        f"📺 <b>{title}</b> ({year})\n"
        f"⭐ التقييم: <b>{rating}</b>\n\n"
        f"📝 <b>القصة:</b>\n{story}"
    )

    eps = sb_get(f"/episodes?select=season_number&series_id=eq.{series_id}")
    seasons = sorted(list({e["season_number"] for e in eps if e.get("season_number") is not None}))

    buttons = []
    row = []
    for sn in seasons:
        row.append({"text": f"📂 الموسم {sn}", "callback_data": f"season_{series_id}_{sn}"})
        if len(row) == 3:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    if s.get("trailer_url"):
        buttons.append([{"text": "▶️ مشاهدة التريلر", "url": s["trailer_url"]}])

    markup = {"inline_keyboard": buttons} if buttons else None
    poster = s.get("mdb_cover_url") or s.get("cover_url")

    if poster and poster.startswith("http"):
        send_photo(chat_id, poster, caption, markup)
    else:
        send_message(chat_id, caption, markup)


def send_season_episodes(chat_id: int, series_id: int, season_num: int):
    eps = sb_get(
        f"/episodes?select=id,episode_number,name,is_last_episode"
        f"&series_id=eq.{series_id}&season_number=eq.{season_num}"
        f"&order=episode_number.asc"
    )
    if not eps:
        send_message(chat_id, "❌ مفيش حلقات مضافة للموسم ده حالياً.")
        return

    buttons = []
    row = []
    for ep in eps:
        ep_num = ep["episode_number"]
        label = f"ح {ep_num}" + (" 🏁" if ep.get("is_last_episode") else "")
        row.append({"text": label, "callback_data": f"ep_{ep['id']}"})
        if len(row) == 4:
            buttons.append(row)
            row = []
    if row:
        buttons.append(row)

    buttons.append([{"text": "🔙 رجوع للمسلسل", "callback_data": f"series_{series_id}"}])
    send_message(chat_id, f"🎬 حلقات <b>الموسم {season_num}</b>:", {"inline_keyboard": buttons})


def send_episode_links(chat_id: int, ep_id: int):
    rows = sb_get(f"/episodes?id=eq.{ep_id}&limit=1")
    if not rows:
        send_message(chat_id, "❌ الحلقة مش موجودة.")
        return

    ep = rows[0]
    text = f"📺 <b>الموسم {ep['season_number']} - الحلقة {ep['episode_number']}</b>\n"
    if ep.get("name"):
        text += f"📌 {ep['name']}\n"
    if ep.get("overview"):
        text += f"\n{ep['overview']}\n"

    dl_row = []
    if ep.get("download_720"):
        dl_row.append({"text": "📥 720p", "url": ep["download_720"]})
    if ep.get("download_480"):
        dl_row.append({"text": "📥 480p", "url": ep["download_480"]})
    if ep.get("download_240"):
        dl_row.append({"text": "📥 240p", "url": ep["download_240"]})

    buttons = [dl_row] if dl_row else []
    buttons.append([{
        "text": "🔙 رجوع لحلقات الموسم",
        "callback_data": f"season_{ep['series_id']}_{ep['season_number']}"
    }])
    send_message(chat_id, text, {"inline_keyboard": buttons})


def handle_update(update: dict):
    if "message" in update:
        msg = update["message"]
        chat_id = msg["chat"]["id"]
        text = (msg.get("text") or "").strip()

        if text.startswith("/start"):
            show_main_menu(chat_id)
            return

        if len(text) < 2:
            send_message(chat_id, "اكتب اسم الفيلم أو المسلسل (حرفين على الأقل) 🔍")
            return

        movies, series = search_media(text)
        if not movies and not series:
            send_message(
                chat_id,
                f"😕 للأسف ملقيتش حاجة باسم <b>{text}</b>.\nجرب تكتب الاسم بطريقة تانية أو بالإنجليزي.",
            )
            return

        buttons = []
        for m in movies:
            t = m.get("title_ar") or m.get("title_en") or m.get("scraped_title")
            y = m.get("year") or ""
            buttons.append([{"text": f"🎬 {t} ({y})", "callback_data": f"movie_{m['id']}"}])
        for s in series:
            t = s.get("title_ar") or s.get("title_en") or s.get("parsed_title")
            y = s.get("release_year") or ""
            buttons.append([{"text": f"📺 {t} ({y})", "callback_data": f"series_{s['id']}"}])

        send_message(chat_id, f"🔎 نتايج البحث عن <b>{text}</b>:", {"inline_keyboard": buttons})

    elif "callback_query" in update:
        cb = update["callback_query"]
        cb_id = cb["id"]
        chat_id = cb["message"]["chat"]["id"]
        data = cb.get("data", "")

        answer_callback(cb_id)

        if data == "latest_movies":
            rows = sb_get("/movies?select=id,scraped_title,title_ar,title_en,year&order=id.desc&limit=8")
            buttons = [
                [
                    {
                        "text": f"🎬 {r.get('title_ar') or r.get('title_en') or r.get('scraped_title')} ({r.get('year') or ''})",
                        "callback_data": f"movie_{r['id']}",
                    }
                ]
                for r in rows
            ]
            send_message(chat_id, "🎬 <b>أحدث الأفلام المضافة:</b>", {"inline_keyboard": buttons})

        elif data == "latest_series":
            rows = sb_get("/series?select=id,parsed_title,title_ar,title_en,release_year&order=id.desc&limit=8")
            buttons = [
                [
                    {
                        "text": f"📺 {r.get('title_ar') or r.get('title_en') or r.get('parsed_title')} ({r.get('release_year') or ''})",
                        "callback_data": f"series_{r['id']}",
                    }
                ]
                for r in rows
            ]
            send_message(chat_id, "📺 <b>أحدث المسلسلات المضافة:</b>", {"inline_keyboard": buttons})

        elif data.startswith("movie_"):
            send_movie_card(chat_id, int(data.split("_")[1]))

        elif data.startswith("series_"):
            send_series_card(chat_id, int(data.split("_")[1]))

        elif data.startswith("season_"):
            _, sid, sn = data.split("_")
            send_season_episodes(chat_id, int(sid), int(sn))

        elif data.startswith("ep_"):
            send_episode_links(chat_id, int(data.split("_")[1]))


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
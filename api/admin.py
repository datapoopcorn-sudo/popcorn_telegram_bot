import json
import os
from http.server import BaseHTTPRequestHandler
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, quote, urlparse
from urllib.request import Request, urlopen

BOT_TOKEN = os.environ.get("BOT_TOKEN", "").strip()
SUPABASE_PROJECT_ID = os.environ.get("SUPABASE_PROJECT_ID", "").strip()
SUPABASE_API_KEY = os.environ.get("SUPABASE_API_KEY", "").strip()
ADMIN_KEY = os.environ.get("ADMIN_KEY", "").strip()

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
TMDB_API_KEY = os.environ.get("TMDB_API_KEY", "").strip()

def tmdb_search_media(query: str, media_type: str = "movie") -> list:
    q = (query or "").strip()
    if not TMDB_API_KEY or not q:
        return []
    kind = "tv" if media_type == "tv" else "movie"
    url = f"https://api.themoviedb.org/3/search/{kind}?api_key={quote(TMDB_API_KEY)}&language=ar-SA&query={quote(q)}"
    data, status, _ = http_req("GET", url)
    if status != 200 or not isinstance(data, dict):
        return []
    results = data.get("results") or []
    out = []
    for r in results[:10]:
        poster = r.get("poster_path")
        backdrop = r.get("backdrop_path")
        out.append({
            "tmdb_id": r.get("id"),
            "title": r.get("title") or r.get("name") or "",
            "original_title": r.get("original_title") or r.get("original_name") or "",
            "release_date": r.get("release_date") or r.get("first_air_date") or "",
            "overview": r.get("overview") or "",
            "vote_average": r.get("vote_average"),
            "poster_url": f"https://image.tmdb.org/t/p/w500{poster}" if poster else "",
            "backdrop_url": f"https://image.tmdb.org/t/p/w1280{backdrop}" if backdrop else "",
        })
    return out

def drama_admin_get(path: str):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return []
    data, status, _ = http_req("GET", f"{DRAMA_REST}{path}", extra_headers=HEADERS_DRAMA)
    return data if status == 200 and isinstance(data, list) else []


def drama_admin_post(path: str, payload: dict):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return None, 500
    data, status, _ = http_req("POST", f"{DRAMA_REST}{path}", payload=payload, extra_headers=HEADERS_DRAMA)
    return data, status


def drama_admin_patch(path: str, payload: dict):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return None, 500
    data, status, _ = http_req(
        "PATCH",
        f"{DRAMA_REST}{path}",
        payload=payload,
        extra_headers={**HEADERS_DRAMA, "Prefer": "return=minimal"},
    )
    return data, status


def drama_admin_delete(path: str):
    if not DRAMA_REST or not DRAMA_API_KEY:
        return None, 500
    data, status, _ = http_req(
        "DELETE",
        f"{DRAMA_REST}{path}",
        extra_headers={**HEADERS_DRAMA, "Prefer": "return=minimal"},
    )
    return data, status

def http_req(method: str, url: str, payload=None, extra_headers: dict = None):
    if not url:
        return {"error": "Missing URL"}, 500, ""
    headers = {"User-Agent": "FasharAdmin/1.0"}
    if payload is not None:
        headers["Content-Type"] = "application/json"
    if extra_headers:
        headers.update(extra_headers)
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = Request(url, data=data, headers=headers, method=method)
    try:
        with urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            content_range = resp.headers.get("Content-Range", "")
            parsed = json.loads(raw) if raw else {}
            if isinstance(parsed, dict) and content_range:
                parsed["_content_range"] = content_range
            return (parsed, resp.status, content_range)
    except HTTPError as e:
        try:
            err_body = e.read().decode("utf-8")
        except Exception:
            err_body = str(e)
        print(f"HTTP {method} {e.code} ({url}):", err_body)
        return {"error": err_body}, e.code, ""
    except (URLError, Exception) as e:
        print(f"HTTP {method} Error ({url}):", e)
        return {"error": str(e)}, 500, ""


def sb_count(table: str, filter_qs: str = "") -> int:
    pk_col = "chat_id" if table == "bot_users" else "id"
    q = f"?select={pk_col}&limit=1"
    if filter_qs:
        q += f"&{filter_qs}"
    _, status, cr = http_req(
        "GET",
        f"{SUPABASE_REST}/{table}{q}",
        extra_headers={**HEADERS_SB, "Prefer": "count=exact"},
    )
    if status not in (200, 206):
        return 0
    if cr and "/" in cr:
        try:
            total_part = cr.split("/")[1]
            return 0 if total_part == "*" else int(total_part)
        except Exception:
            return 0
    return 0


def sb_get(path: str):
    data, status, _ = http_req("GET", f"{SUPABASE_REST}{path}", extra_headers=HEADERS_SB)
    return data if isinstance(data, list) else []


def check_auth(headers, qs) -> tuple[bool, str]:
    if not ADMIN_KEY:
        return False, "ADMIN_KEY is empty in Vercel env"
    tok = (headers.get("X-Admin-Key") or "").strip()
    if not tok:
        tok = (qs.get("key", [""])[0] or "").strip()
    if tok != ADMIN_KEY:
        return False, f"Mismatch (received len={len(tok)}, expected len={len(ADMIN_KEY)})"
    return True, "OK"


def get_dashboard_stats():
    total_movies = sb_count("movies")
    total_series = sb_count("series")
    total_episodes = sb_count("episodes")
    total_users = sb_count("bot_users")
    total_subs = sb_count("bot_subscriptions")

    # جودة البيانات (النواقص)
    movies_no_story = sb_count("movies", "or=(story.is.null,story.eq.)")
    movies_no_cover = sb_count("movies", "or=(cover_url.is.null,cover_url.eq.)")
    movies_no_dl = sb_count(
        "movies",
        "and=(download_720.is.null,download_480.is.null,download_240.is.null)",
    )
    series_no_story = sb_count("series", "or=(story.is.null,story.eq.)")
    series_no_cover = sb_count("series", "or=(cover_url.is.null,cover_url.eq.)")

    top_movies = sb_get(
        "/movies?select=id,title_en,scraped_title,year,rate,views,cover_url&order=views.desc.nullslast&limit=10"
    )
    top_episodes = sb_get(
        "/episodes?select=id,series_id,season_number,episode_number,name,views&order=views.desc.nullslast&limit=10"
    )
    recent_users = sb_get(
        "/bot_users?select=chat_id,username,first_name,last_seen,search_mode&order=last_seen.desc.nullslast&limit=12"
    )

    movies_no_tmdb = sb_count("movies", "tmdb_id.is.null")
    series_no_tmdb = sb_count("series", "tmdb_id.is.null")
    latest_movies = sb_get("/movies?select=id,title_en,scraped_title,year,created_at&order=id.desc&limit=5")
    latest_series = sb_get("/series?select=id,title_en,parsed_title,release_year,created_at&order=id.desc&limit=5")
    latest_eps = drama_admin_get(
            "/episodes?select=id,series_id,season_number,episode_number,language,created_at"
            "&order=id.desc&limit=120"
        )
        ordered_sids = []
        ep_meta_map = {}
        for ep in latest_eps:
            sid = ep.get("series_id")
            if sid is None:
                continue
            sid_int = int(sid)
            if sid_int not in ep_meta_map:
                ep_meta_map[sid_int] = ep
                ordered_sids.append(sid_int)
            if len(ordered_sids) >= 5:
                break
    
        latest_drama = []
        if ordered_sids:
            id_list = ",".join(str(x) for x in ordered_sids)
            d_rows = drama_admin_get(
                f"/series?select=id,parsed_title,title_ar,title_en,release_year,section_type,created_at"
                f"&id=in.({id_list})"
            )
            d_map = {int(r["id"]): r for r in d_rows if r.get("id") is not None}
            for sid_int in ordered_sids:
                if sid_int in d_map:
                    row = dict(d_map[sid_int])
                    ep = ep_meta_map[sid_int]
                    row["latest_ep"] = f"S{ep.get('season_number')}E{ep.get('episode_number')}"
                    latest_drama.append(row)    # أكثر الأعمال متابعة
    subs_all = sb_get("/bot_subscriptions?select=media_type,media_key,title_en&limit=500")
    sub_counts = {}
    for s in subs_all:
        k = (s.get("media_type"), s.get("title_en") or s.get("media_key") or "غير معروف")
        sub_counts[k] = sub_counts.get(k, 0) + 1
    top_subs = [
        {"media_type": k[0], "title": k[1], "count": v}
        for k, v in sorted(sub_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    ]

    return {
        "counts": {
            "movies": total_movies,
            "series": total_series,
            "episodes": total_episodes,
            "users": total_users,
            "subscriptions": total_subs,
        },
        "health": {
            "movies_no_story": movies_no_story,
            "movies_no_cover": movies_no_cover,
            "movies_no_dl": movies_no_dl,
            "series_no_story": series_no_story,
            "series_no_cover": series_no_cover,
            "movies_no_tmdb": movies_no_tmdb,
            "series_no_tmdb": series_no_tmdb,
        },
        "latest": {
            "movies": latest_movies,
            "series": latest_series,
            "drama": latest_drama,
        },
        "top_movies": top_movies,
        "top_episodes": top_episodes,
        "top_subs": top_subs,
        "recent_users": recent_users,
    }


def list_media(table: str, q: str = "", filter_mode: str = "", page: int = 0, limit: int = 20):
    offset = max(0, page) * limit
    
    if table == "movies":
        select = "id,tmdb_id,title_en,scraped_title,title_ar,year,scraped_year,rate,views,quality,language,category,cover_url,mdb_cover_url,backdrop_url,download_720,download_480,download_240,trailer_url,story,duration"
        search_fields = ["title_en", "scraped_title", "title_ar"]
    elif table == "series":
        select = "id,tmdb_id,title_en,parsed_title,title_ar,release_year,rate,quality,language,category,cover_url,mdb_cover_url,backdrop_url,trailer_url,story,status,number_of_seasons,number_of_episodes"
        search_fields = ["title_en", "parsed_title", "title_ar"]
    else:
        return [], 0
         
    filters = []
    if q:
        eq = quote(f"*{q}*")
        ors = ",".join([f"{f}.ilike.{eq}" for f in search_fields])
        filters.append(f"or=({ors})")
    
    if filter_mode == "no_story":
        filters.append("or=(story.is.null,story.eq.)")
    elif filter_mode == "no_cover":
        filters.append("or=(cover_url.is.null,cover_url.eq.)")
    elif filter_mode == "no_dl" and table == "movies":
        filters.append("and=(download_720.is.null,download_480.is.null,download_240.is.null)")
    elif filter_mode == "no_tmdb":
        filters.append("tmdb_id.is.null")

    qs = f"?select={select}&order=id.desc&offset={offset}&limit={limit}"
    if filters:
        qs += "&" + "&".join(filters)

    data, status, cr = http_req(
        "GET",
        f"{SUPABASE_REST}/{table}{qs}",
        extra_headers={**HEADERS_SB, "Prefer": "count=exact"},
    )
    total = 0
    if cr and "/" in cr:
        try:
            total = int(cr.split("/")[1])
        except Exception:
            total = 0
    return (data if isinstance(data, list) else []), total

def notify_drama_franchise_subscribers(franchise_id: int, added_series_id: int = None, version_tag: str = None) -> dict:
    fid = int(franchise_id)
    if not TG_API or not DRAMA_REST:
        return {"sent": 0, "failed": 0, "total": 0, "reason": "missing_config"}

    subs = drama_admin_get(
        f"/drama_franchise_subscriptions?select=id,chat_id,last_known_count&franchise_id=eq.{fid}&limit=1000"
    )
    items = drama_admin_get(f"/series_franchise_items?select=id,series_id&franchise_id=eq.{fid}")
    cur_count = len(items)

    frs_rows = drama_admin_get(f"/series_franchises?select=title&id=eq.{fid}&limit=1")
    franchise_title = (frs_rows[0].get("title") if frs_rows else None) or f"#{fid}"

    series_label = ""
    if added_series_id:
        s_rows = drama_admin_get(
            f"/series?select=parsed_title,title_ar,title_en&id=eq.{int(added_series_id)}&limit=1"
        )
        if s_rows:
            s = s_rows[0]
            series_label = s.get("parsed_title") or s.get("title_ar") or s.get("title_en") or f"#{added_series_id}"

    webapp_base = os.environ.get("WEBAPP_BASE_URL", "https://popcorn-telegram-bot.vercel.app").rstrip("/")
    franchise_url = f"{webapp_base}/franchise.html?source=drama&id={fid}"

    lines = [f"🗂 <b>تمت إضافة مسلسل جديد إلى السلسلة:</b>", f"<b>{franchise_title}</b>"]
    if series_label:
        lines.append(f"📺 المسلسل: <b>{series_label}</b>")
    if version_tag:
        lines.append(f"🎙 النسخة: <b>{version_tag}</b>")
    text = "\n".join(lines)

    chat_ids = []
    seen = set()
    for sub in subs:
        cid = sub.get("chat_id")
        if cid and int(cid) not in seen:
            seen.add(int(cid))
            chat_ids.append(int(cid))

    sent = 0
    failed = 0
    for cid in chat_ids:
        res, status, _ = http_req(
            "POST",
            f"{TG_API}/sendMessage",
            payload={
                "chat_id": cid,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": {
                    "inline_keyboard": [
                        [{"text": "🎬 فتح السلسلة", "web_app": {"url": franchise_url}}]
                    ]
                },
            },
        )
        if isinstance(res, dict) and res.get("ok"):
            sent += 1
        else:
            failed += 1

    # مزامنة عدّاد المتابعة حتى لا يرسل الفحص الدوري إشعاراً مكرراً لنفس الإضافة
    drama_admin_patch(
        f"/drama_franchise_subscriptions?franchise_id=eq.{fid}",
        {"last_known_count": cur_count},
    )

    return {"sent": sent, "failed": failed, "total": len(chat_ids), "count": cur_count}


def send_broadcast(text: str, target: str = "all", limit: int = 200, franchise_id: int = None, target_chat_id: int = None):
    if not TG_API or not text.strip():
        return {"sent": 0, "failed": 0, "total": 0}

    fid = int(franchise_id or 0)

    if target == "subscribers":
        rows = sb_get("/bot_subscriptions?select=chat_id&limit=1000")
        chat_ids = list({int(r["chat_id"]) for r in rows if r.get("chat_id")})[:limit]

    elif target == "user" and target_chat_id:
        chat_ids = [int(target_chat_id)]
        
    elif target == "franchise" and fid:
        rows = sb_get(
            f"/franchise_subscriptions?select=chat_id&franchise_id=eq.{fid}&limit=1000"
        )
        chat_ids = list({int(r["chat_id"]) for r in rows if r.get("chat_id")})[:limit]
    elif target == "drama_franchise" and fid:
        rows = drama_admin_get(
            f"/drama_franchise_subscriptions?select=chat_id&franchise_id=eq.{fid}&limit=1000"
        )
        chat_ids = list({int(r["chat_id"]) for r in rows if r.get("chat_id")})[:limit]
    else:
        rows = sb_get(f"/bot_users?select=chat_id&order=last_seen.desc.nullslast&limit={limit}")
        chat_ids = [int(r["chat_id"]) for r in rows if r.get("chat_id")]

    sent = 0
    failed = 0
    for cid in chat_ids:
        res, status, _ = http_req(
            "POST",
            f"{TG_API}/sendMessage",
            payload={
                "chat_id": cid,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            },
        )
        if isinstance(res, dict) and res.get("ok"):
            sent += 1
        else:
            failed += 1

    return {"sent": sent, "failed": failed, "total": len(chat_ids)}

class handler(BaseHTTPRequestHandler):
    def _send_json(self, code: int, obj: dict):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Admin-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self._send_json(200, {"ok": True})

    def do_GET(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        ok, reason = check_auth(self.headers, qs)
        if not ok:
            self._send_json(401, {"ok": False, "error": reason})
            return

        action = (qs.get("action", ["stats"])[0] or "stats").strip()

        if action == "stats":
            self._send_json(200, {"ok": True, "data": get_dashboard_stats()})

        elif action == "list":
            table = (qs.get("table", ["movies"])[0] or "movies").strip()
            q = (qs.get("q", [""])[0] or "").strip()
            fmode = (qs.get("filter", [""])[0] or "").strip()
            page = int((qs.get("page", ["0"])[0] or "0"))
            limit = min(50, max(5, int((qs.get("limit", ["20"])[0] or "20"))))
            rows, total = list_media(table, q=q, filter_mode=fmode, page=page, limit=limit)
            self._send_json(
                200,
                {"ok": True, "rows": rows, "total": total, "page": page, "limit": limit},
            )

        elif action == "episodes":
            sid = int(qs.get("series_id", ["0"])[0] or "0")
            rows = sb_get(
                f"/episodes?select=id,series_id,season_number,episode_number,name,air_date,runtime,views,download_720,download_480,download_240,is_last_episode,overview"
                f"&series_id=eq.{sid}&order=season_number.asc,episode_number.asc&limit=300"
            )
            self._send_json(200, {"ok": True, "rows": rows})

        elif action == "users":
            q = (qs.get("q", [""])[0] or "").strip()
            qs_url = "/bot_users?select=chat_id,username,first_name,last_seen,search_mode&order=last_seen.desc.nullslast&limit=100"
            if q:
                eq = quote(f"*{q}*")
                qs_url += f"&or=(username.ilike.{eq},first_name.ilike.{eq})"
            rows = sb_get(qs_url)
            self._send_json(200, {"ok": True, "rows": rows})

        elif action == "subs":
            rows = sb_get(
                "/bot_subscriptions?select=id,chat_id,media_type,media_key,title_en,last_known_state&order=id.desc&limit=150"
            )
            self._send_json(200, {"ok": True, "rows": rows})

        elif action == "tmdb_search":
            q = (qs.get("q", [""])[0] or "").strip()
            media_type = (qs.get("type", ["movie"])[0] or "movie").strip().lower()
            rows = tmdb_search_media(query=q, media_type=media_type)
            self._send_json(200, {"ok": True, "results": rows})
        
        elif action == "franchises":
            rows = sb_get("/franchises?select=*&order=sort_order.asc,id.desc&limit=200")
            self._send_json(200, {"ok": True, "rows": rows})

        elif action == "franchise_items":
            fid = int(qs.get("franchise_id", ["0"])[0] or "0")
            items = sb_get(
                f"/franchise_items?select=*&franchise_id=eq.{fid}&order=sort_order.asc,id.asc&limit=300"
            )
            enriched = []
            for it in items:
                mt = it.get("media_type")
                mid = it.get("media_id")
                title, yr = "", ""
                if mt == "movie" and mid:
                    m = sb_get(
                        f"/movies?select=title_en,scraped_title,year,scraped_year&id=eq.{mid}&limit=1"
                    )
                    if m:
                        title = m[0].get("title_en") or m[0].get("scraped_title") or f"Movie #{mid}"
                        yr = str(m[0].get("year") or m[0].get("scraped_year") or "")[:4]
                elif mt == "series" and mid:
                    s = sb_get(
                        f"/series?select=title_en,parsed_title,release_year&id=eq.{mid}&limit=1"
                    )
                    if s:
                        title = s[0].get("title_en") or s[0].get("parsed_title") or f"Series #{mid}"
                        yr = str(s[0].get("release_year") or "")[:4]
                enriched.append({**it, "title": title, "year": yr})
            self._send_json(200, {"ok": True, "rows": enriched})

        elif action == "drama_series_list":
            unassigned = (qs.get("unassigned", ["0"])[0] or "0") == "1"
            q = (qs.get("q", [""])[0] or "").strip()
            path = "/series?select=id,parsed_title,title_ar,title_en,release_year,section_type,country&order=id.desc&limit=100"
            if unassigned:
                path += "&or=(section_type.is.null,section_type.eq.)"
            if q:
                enc = quote(f"*{q}*")
                path += f"&or=(title_en.ilike.{enc},parsed_title.ilike.{enc},title_ar.ilike.{enc})"
            self._send_json(200, {"ok": True, "items": drama_admin_get(path)})

        elif action == "drama_franchises":
            frs = drama_admin_get("/series_franchises?select=*&order=sort_order.asc,id.desc")
            items = drama_admin_get("/series_franchise_items?select=*&order=sort_order.asc,id.asc")
            s_ids = sorted({int(it["series_id"]) for it in items if it.get("series_id")})
            series_map = {}
            if s_ids:
                id_list = ",".join(str(x) for x in s_ids[:200])
                s_rows = drama_admin_get(
                    f"/series?select=id,parsed_title,title_ar,title_en,release_year&id=in.({id_list})"
                )
                series_map = {int(r["id"]): r for r in s_rows if r.get("id") is not None}
                
            self._send_json(200,{"ok": True, "franchises": frs, "items": items, "series_map": series_map},)

        elif action == "drama_series_missing":
            fmode = (qs.get("filter", ["all"])[0] or "all").strip().lower()
            q = (qs.get("q", [""])[0] or "").strip()
            page = max(0, int((qs.get("page", ["0"])[0] or "0")))
            limit = min(50, max(5, int((qs.get("limit", ["20"])[0] or "20"))))
            offset = page * limit

            select_cols = (
                "id,parsed_title,title_ar,title_en,release_year,section_type,"
                "rate,tmdb_rating,story_ar,story_en,story,cover_url,mdb_cover_url,backdrop_url,logo_en_url"
            )

            # نجلب مجموعة كافية ثم نطبّق فلاتر النواقص بدقة في بايثون لضمان تطابق total مع rows
            # مع الحفاظ على البحث النصي والترقيم في PostgREST
            base_path = f"/series?select={select_cols}&order=id.desc&limit=1000"
            if q:
                enc = quote(f"*{q}*")
                base_path += f"&or=(parsed_title.ilike.{enc},title_ar.ilike.{enc},title_en.ilike.{enc})"

            all_rows = drama_admin_get(base_path)

            def _is_blank(val) -> bool:
                return val is None or str(val).strip() == ""

            def _matches_missing(s: dict) -> bool:
                has_any_story = not (
                    _is_blank(s.get("story_ar"))
                    and _is_blank(s.get("story"))
                    and _is_blank(s.get("story_en"))
                )
                has_ar_or_story = not (_is_blank(s.get("story_ar")) and _is_blank(s.get("story")))
                has_cover = not (_is_blank(s.get("cover_url")) and _is_blank(s.get("mdb_cover_url")))
                has_backdrop = not _is_blank(s.get("backdrop_url"))

                if fmode == "no_story":
                    return not has_any_story
                if fmode == "en_story":
                    return (not has_ar_or_story) and (not _is_blank(s.get("story_en")))
                if fmode == "no_cover":
                    return not has_cover
                if fmode == "no_backdrop":
                    return not has_backdrop
                return True

            filtered = [s for s in all_rows if _matches_missing(s)]
            total = len(filtered)
            rows = filtered[offset : offset + limit]

            self._send_json(
                200,
                {
                    "ok": True,
                    "rows": rows,
                    "total": total,
                    "page": page,
                    "limit": limit,
                    "filter": fmode,
                },
            )


        elif action == "drama_franchise_items":
            fid = int(qs.get("franchise_id", ["0"])[0] or "0")
            if not fid:
                self._send_json(400, {"ok": False, "error": "franchise_id required"})
                return
            items = drama_admin_get(
                f"/series_franchise_items?select=*&franchise_id=eq.{fid}&order=sort_order.asc,id.asc"
            )
            s_ids = sorted({int(it["series_id"]) for it in items if it.get("series_id")})
            series_map = {}
            if s_ids:
                id_list = ",".join(str(x) for x in s_ids[:200])
                s_rows = drama_admin_get(
                    f"/series?select=id,parsed_title,title_ar,title_en,release_year&id=in.({id_list})"
                )
                series_map = {int(r["id"]): r for r in s_rows if r.get("id") is not None}
            self._send_json(200, {"ok": True, "items": items, "series_map": series_map})
            
        else:
            self._send_json(400, {"ok": False, "error": "Unknown action"})

    def do_POST(self):
        parsed = urlparse(self.path)
        qs = parse_qs(parsed.query)
        ok, reason = check_auth(self.headers, qs)
        if not ok:
            self._send_json(401, {"ok": False, "error": reason})
            return

        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            body = json.loads(raw.decode("utf-8"))
        except Exception:
            self._send_json(400, {"ok": False, "error": "Invalid JSON"})
            return

        action = (body.get("action") or "").strip()

        def _normalize_fields(tbl: str, raw_fields: dict) -> dict:
            cleaned = {k: v for k, v in raw_fields.items() if k != "id"}
            int_cols = {
                "franchises": {"sort_order"},
                "franchise_items": {"franchise_id", "media_id", "sort_order"},
            }.get(tbl, set())
            for col in int_cols:
                if col in cleaned and cleaned[col] is not None and cleaned[col] != "":
                    try:
                        cleaned[col] = int(cleaned[col])
                    except (ValueError, TypeError):
                        pass
            return cleaned

        if action == "update":
            table = body.get("table")
            row_id = int(body.get("id") or 0)
            fields = body.get("fields") or {}
            if (
                table not in ("movies", "series", "episodes", "franchises", "franchise_items")
                or not row_id
                or not isinstance(fields, dict)
            ):
                self._send_json(400, {"ok": False, "error": "Invalid parameters"})
                return
            payload = _normalize_fields(table, fields)
            res, status, _ = http_req(
                "PATCH",
                f"{SUPABASE_REST}/{table}?id=eq.{row_id}",
                payload=payload,
                extra_headers=HEADERS_SB,
            )
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "create":
            table = body.get("table")
            fields = body.get("fields") or {}
            if (
                table not in ("movies", "series", "episodes", "franchises", "franchise_items")
                or not isinstance(fields, dict)
            ):
                self._send_json(400, {"ok": False, "error": "Invalid parameters"})
                return
            payload = _normalize_fields(table, fields)
            res, status, _ = http_req(
                "POST",
                f"{SUPABASE_REST}/{table}",
                payload=payload,
                extra_headers=HEADERS_SB,
            )
            ok_res = status in (200, 201)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "tmdb_apply":
            target_db = (body.get("target") or "movies").strip()
            row_id = int(body.get("id") or 0)
            item = body.get("item") or {}
            if not row_id or not isinstance(item, dict) or not item.get("tmdb_id"):
                self._send_json(400, {"ok": False, "error": "invalid tmdb_apply parameters"})
                return

            tmdb_id = int(item["tmdb_id"])
            release_date = (item.get("release_date") or "").strip() or None
            year_str = release_date[:4] if release_date and len(release_date) >= 4 else None
            overview = (item.get("overview") or "").strip() or None
            poster_url = (item.get("poster_url") or "").strip() or None
            backdrop_url = (item.get("backdrop_url") or "").strip() or None
            vote_avg = item.get("vote_average")

            if target_db == "drama_series":
                patch = {"tmdb_id": tmdb_id}
                if overview:
                    patch["story_ar"] = overview
                if poster_url:
                    patch["mdb_cover_url"] = poster_url
                if backdrop_url:
                    patch["backdrop_url"] = backdrop_url
                if vote_avg is not None:
                    patch["tmdb_rating"] = vote_avg
                res, status = drama_admin_patch(f"/series?id=eq.{row_id}", patch)
                ok_res = status in (200, 204)
                self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})
                return

            if target_db not in ("movies", "series"):
                self._send_json(400, {"ok": False, "error": "unsupported target"})
                return

            patch = {"tmdb_id": tmdb_id}
            if release_date:
                patch["release_date"] = release_date
            if overview:
                patch["story"] = overview
            if poster_url:
                patch["mdb_cover_url"] = poster_url
            if backdrop_url:
                patch["backdrop_url"] = backdrop_url
            if vote_avg is not None:
                patch["tmdb_rating"] = vote_avg
            if target_db == "movies" and year_str and year_str.isdigit():
                patch["year"] = int(year_str)
            elif target_db == "series" and year_str:
                patch["release_year"] = year_str

            res, status, _ = http_req(
                "PATCH",
                f"{SUPABASE_REST}/{target_db}?id=eq.{row_id}",
                payload=patch,
                extra_headers=HEADERS_SB,
            )
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})
        
        elif action == "delete":
            table = body.get("table")
            row_id = int(body.get("id") or 0)
            if (
                table
                not in (
                    "movies",
                    "series",
                    "episodes",
                    "bot_subscriptions",
                    "franchises",
                    "franchise_items",
                )
                or not row_id
            ):
                self._send_json(400, {"ok": False, "error": "Invalid parameters"})
                return
            res, status, _ = http_req(
                "DELETE",
                f"{SUPABASE_REST}/{table}?id=eq.{row_id}",
                extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
            )
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "broadcast":
            target_chat_id = body.get("target_chat_id")
            text = (body.get("text") or "").strip()
            target = (body.get("target") or "all").strip()
            franchise_id = body.get("franchise_id")
            limit = min(500, max(1, int(body.get("limit") or 200)))
            result = send_broadcast(
                text=text,
                target=target,
                limit=limit,
                franchise_id=franchise_id,
                target_chat_id=target_chat_id,
            )
            self._send_json(200, {"ok": True, "result": result})
            
        elif action == "drama_set_section":
            sid = int(body.get("series_id") or 0)
            sec = (body.get("section_type") or "").strip().lower()
            if not sid or sec not in ("ar", "hi", "tr", ""):
                self._send_json(400, {"ok": False, "error": "invalid parameters"})
                return
            res, status = drama_admin_patch(f"/series?id=eq.{sid}", {"section_type": sec or None})
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "drama_franchise_create":
            title = (body.get("title") or "").strip()
            if not title:
                self._send_json(400, {"ok": False, "error": "title required"})
                return
            res, status = drama_admin_post(
                "/series_franchises",
                {
                    "title": title,
                    "note": (body.get("note") or "").strip() or None,
                    "sort_order": int(body.get("sort_order") or 0),
                    "is_active": True,
                },
            )
            ok_res = status in (200, 201)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})


        elif action == "drama_franchise_add_item":
            fid = int(body.get("franchise_id") or 0)
            sid = int(body.get("series_id") or 0)
            if not fid or not sid:
                self._send_json(400, {"ok": False, "error": "franchise_id and series_id required"})
                return

            version_tag = (body.get("version_tag") or body.get("version_tag") or "all").strip() or "all"
            sort_order = int(body.get("sort_order") or 0)
            res, status = drama_admin_post(
                "/series_franchise_items",
                {
                    "franchise_id": fid,
                    "series_id": sid,
                    "version_tag": version_tag,
                    "sort_order": sort_order,
                },
            )
            ok_res = status in (200, 201)
            notify_res = None
            if ok_res:
                notify_res = notify_drama_franchise_subscribers(
                    franchise_id=fid,
                    added_series_id=sid,
                    version_tag=version_tag,
                )
            self._send_json(
                200 if ok_res else status,
                {"ok": ok_res, "status": status, "result": res, "notify": notify_res},
            )
        
        elif action == "drama_franchise_delete_item":
            item_id = int(body.get("id") or 0)
            if not item_id:
                self._send_json(400, {"ok": False, "error": "id required"})
                return
            res, status = drama_admin_delete(f"/series_franchise_items?id=eq.{item_id}")
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "drama_series_update":
            sid = int(body.get("id") or body.get("series_id") or 0)
            fields = body.get("fields") or {}
            if not sid or not isinstance(fields, dict):
                self._send_json(400, {"ok": False, "error": "invalid parameters"})
                return

            allowed = {
                "title_ar",
                "title_en",
                "parsed_title",
                "story_ar",
                "story_en",
                "story",
                "cover_url",
                "mdb_cover_url",
                "backdrop_url",
                "logo_en_url",
                "section_type",
                "release_year",
                "rate",
            }
            payload = {k: v for k, v in fields.items() if k in allowed and k != "id"}
            if not payload:
                self._send_json(400, {"ok": False, "error": "no valid fields"})
                return

            res, status = drama_admin_patch(f"/series?id=eq.{sid}", payload)
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "drama_series_delete":
            sid = int(body.get("id") or body.get("series_id") or 0)
            if not sid:
                self._send_json(400, {"ok": False, "error": "invalid series_id"})
                return
            drama_admin_delete(f"/episodes?series_id=eq.{sid}")
            res, status = drama_admin_delete(f"/series?id=eq.{sid}")
            ok_res = status in (200, 204)
            self._send_json(200 if ok_res else status, {"ok": ok_res, "status": status, "result": res})

        elif action == "franchise_notify":
            source = (body.get("source") or "drama").strip().lower()
            fid = int(body.get("franchise_id") or 0)
            sid = body.get("series_id")
            if not fid:
                self._send_json(400, {"ok": False, "error": "franchise_id required"})
                return

            if source == "drama":
                res = notify_drama_franchise_subscribers(
                    franchise_id=fid,
                    added_series_id=int(sid) if sid else None,
                )
                self._send_json(200, {"ok": True, "result": res})
                return

            subs = sb_get(
                f"/franchise_subscriptions?select=chat_id&franchise_id=eq.{fid}&limit=1000"
            )
            frs_rows = sb_get(f"/franchises?select=title&id=eq.{fid}&limit=1")
            title = (frs_rows[0].get("title") if frs_rows else None) or f"#{fid}"
            chat_ids = list({int(r["chat_id"]) for r in subs if r.get("chat_id")})
            text = f"🗂 <b>تحديث جديد في السلسلة:</b>\n<b>{title}</b>"

            sent = 0
            failed = 0
            for cid in chat_ids:
                r, status, _ = http_req(
                    "POST",
                    f"{TG_API}/sendMessage",
                    payload={
                        "chat_id": cid,
                        "text": text,
                        "parse_mode": "HTML",
                        "disable_web_page_preview": True,
                    },
                )
                if isinstance(r, dict) and r.get("ok"):
                    sent += 1
                else:
                    failed += 1

            items = sb_get(f"/franchise_items?select=id&franchise_id=eq.{fid}")
            http_req(
                "PATCH",
                f"{SUPABASE_REST}/franchise_subscriptions?franchise_id=eq.{fid}",
                payload={"last_known_count": len(items)},
                extra_headers={**HEADERS_SB, "Prefer": "return=minimal"},
            )
            self._send_json(200, {"ok": True, "result": {"sent": sent, "failed": failed, "total": len(chat_ids)}})
        
        else:
            self._send_json(400, {"ok": False, "error": "Unknown action"})

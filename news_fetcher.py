import hashlib
import html
import os
import re
import xml.etree.ElementTree as ET
from typing import Any

import requests

SUPABASE_PROJECT_ID = os.environ["SUPABASE_PROJECT_ID"].strip()
SUPABASE_API_KEY = os.environ["SUPABASE_API_KEY"].strip()
BOT_TOKEN = os.environ["BOT_TOKEN"].strip()
ADMIN_CHAT_ID = os.environ["ADMIN_CHAT_ID"].strip()

SUPABASE_REST = f"https://{SUPABASE_PROJECT_ID}.supabase.co/rest/v1"
TG_API = f"https://api.telegram.org/bot{BOT_TOKEN}"

HEADERS_SB = {
    "apikey": SUPABASE_API_KEY,
    "Authorization": f"Bearer {SUPABASE_API_KEY}",
    "Content-Type": "application/json",
}

# ضيف مصادرك هنا
RSS_SOURCES = [
    # مثال: {"name": "اسم الصفحة", "url": "https://rss.app/feeds/xxxx.xml"},
]

FB_PAGES = [
    مثال: {"name": "Multiverse Of Fiction", "url": "https://www.facebook.com/fictionplus1/"},
]

HTTP_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}


def make_hash(text: str, source_name: str) -> str:
    clean = re.sub(r"\s+", " ", f"{source_name}:{text}".strip().lower())
    return hashlib.sha256(clean.encode("utf-8")).hexdigest()


def strip_html(text: str) -> str:
    text = html.unescape(text or "")
    text = re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()


def format_post(text: str, source_name: str, source_url: str = "") -> str:
    body = html.escape(text.strip())
    if source_url:
        footer = f'\n\n📌 <b>المصدر:</b> <a href="{html.escape(source_url)}">{html.escape(source_name)}</a>'
    else:
        footer = f"\n\n📌 <b>المصدر:</b> {html.escape(source_name)}"
    return f"{body}{footer}"


def post_exists(post_hash: str) -> bool:
    r = requests.get(
        f"{SUPABASE_REST}/pending_posts?select=id&post_hash=eq.{post_hash}&limit=1",
        headers=HEADERS_SB,
        timeout=15,
    )
    return r.status_code == 200 and len(r.json()) > 0


def save_pending_post(source_name: str, source_url: str, post_hash: str, content: str, image_url: str = "") -> int | None:
    payload = {
        "source_name": source_name,
        "source_url": source_url,
        "post_hash": post_hash,
        "content": content,
        "image_url": image_url,
        "status": "pending",
    }
    r = requests.post(
        f"{SUPABASE_REST}/pending_posts",
        headers={**HEADERS_SB, "Prefer": "return=representation"},
        json=payload,
        timeout=15,
    )
    if r.status_code in (200, 201) and r.json():
        return int(r.json()[0]["id"])
    print(f"[SB ERROR] {r.status_code}: {r.text}")
    return None


def send_admin_review(post_id: int, content: str, image_url: str = "") -> None:
    markup = {
        "inline_keyboard": [
            [
                {"text": "✅ نشر في القناة", "callback_data": f"pub_yes_{post_id}"},
                {"text": "❌ لا", "callback_data": f"pub_no_{post_id}"},
            ]
        ]
    }
    admin_ids = [x.strip() for x in ADMIN_CHAT_ID.split(",") if x.strip()]
    for cid in admin_ids:
        if image_url.startswith(("http://", "https://")):
            requests.post(
                f"{TG_API}/sendPhoto",
                json={
                    "chat_id": int(cid),
                    "photo": image_url,
                    "caption": f"📝 <b>منشور جديد للمراجعة (#{post_id})</b>\n\n{content}"[:1015],
                    "parse_mode": "HTML",
                    "reply_markup": markup,
                },
                timeout=15,
            )
        else:
            requests.post(
                f"{TG_API}/sendMessage",
                json={
                    "chat_id": int(cid),
                    "text": f"📝 <b>منشور جديد للمراجعة (#{post_id})</b>\n\n{content}"[:4000],
                    "parse_mode": "HTML",
                    "disable_web_page_preview": False,
                    "reply_markup": markup,
                },
                timeout=15,
            )


def fetch_rss(source: dict[str, str], max_items: int = 3) -> list[dict[str, Any]]:
    items = []
    try:
        r = requests.get(source["url"], headers=HTTP_HEADERS, timeout=20)
        if r.status_code != 200:
            return []
        root = ET.fromstring(r.content)
        for item in root.findall(".//item")[:max_items]:
            title = strip_html(item.findtext("title") or "")
            desc = strip_html(item.findtext("description") or "")
            link = (item.findtext("link") or "").strip()
            text = desc if len(desc) >= 40 else f"{title}\n{desc}".strip()
            if text:
                items.append({
                    "source_name": source["name"],
                    "source_url": link,
                    "text": text,
                    "image_url": "",
                })
    except Exception as e:
        print(f"[RSS ERROR] {source['name']}: {e}")
    return items


def fetch_facebook_page_mbasic(source: dict[str, str], max_items: int = 2) -> list[dict[str, Any]]:
    items = []
    try:
        r = requests.get(source["url"], headers=HTTP_HEADERS, timeout=20)
        if r.status_code != 200 or "login" in r.url.lower():
            print(f"[FB SKIP] {source['name']} blocked/login required")
            return []
        blocks = re.findall(r"<p[^>]*>(.*?)</p>", r.text, flags=re.DOTALL | re.IGNORECASE)
        for b in blocks:
            txt = strip_html(b)
            if len(txt) < 35:
                continue
            items.append({
                "source_name": source["name"],
                "source_url": source["url"],
                "text": txt,
                "image_url": "",
            })
            if len(items) >= max_items:
                break
    except Exception as e:
        print(f"[FB ERROR] {source['name']}: {e}")
    return items


def main():
    all_posts = []
    for src in RSS_SOURCES:
        all_posts.extend(fetch_rss(src))
    for src in FB_PAGES:
        all_posts.extend(fetch_facebook_page_mbasic(src))

    for p in all_posts:
        h = make_hash(p["text"], p["source_name"])
        if post_exists(h):
            continue
        formatted = format_post(p["text"], p["source_name"], p["source_url"])
        pid = save_pending_post(
            source_name=p["source_name"],
            source_url=p["source_url"],
            post_hash=h,
            content=formatted,
            image_url=p.get("image_url", ""),
        )
        if pid:
            send_admin_review(pid, formatted, p.get("image_url", ""))
            print(f"[SENT FOR REVIEW] #{pid} from {p['source_name']}")


if __name__ == "__main__":
    main()
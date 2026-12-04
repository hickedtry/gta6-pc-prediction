
#!/usr/bin/env python3
import os, json, html, re, urllib.request, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree

SITE = "https://gta6pc.tech"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "news"
OUT.mkdir(exist_ok=True)
SUPABASE_URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.environ.get("SUPABASE_ANON_KEY", "")
if not SUPABASE_URL or not SUPABASE_KEY:
    raise SystemExit("Set SUPABASE_URL and SUPABASE_ANON_KEY environment variables.")

params = urllib.parse.urlencode({
    "select": "slug,title,excerpt,body,source_url,published_at,updated_at",
    "is_published": "eq.true", "order": "published_at.desc", "limit": "500"
})
req = urllib.request.Request(
    f"{SUPABASE_URL}/rest/v1/news?{params}",
    headers={"apikey": SUPABASE_KEY, "Authorization": f"Bearer {SUPABASE_KEY}", "Accept": "application/json"}
)
with urllib.request.urlopen(req, timeout=30) as response:
    articles = json.loads(response.read().decode("utf-8"))

def iso_date(value):
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat() if value else datetime.now(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()

def human_date(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        months = ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"]
        return f"{dt.day} {months[dt.month-1]} {dt.year}"
    except Exception:
        return ""

def safe_slug(value):
    # Keep Cyrillic slugs created by the current admin panel; GitHub Pages serves UTF-8 paths.
    value = re.sub(r"[^\\w-]+", "-", str(value or "").strip(), flags=re.UNICODE).strip("-").lower()
    if not value:
        raise ValueError("News article has empty/invalid slug")
    return value

def paragraphs(value):
    chunks = [p.strip() for p in re.split(r"\n\s*\n", str(value or "").strip()) if p.strip()]
    return "\n".join("<p>" + html.escape(p).replace("\n", "<br>") + "</p>" for p in chunks)

def make_page(a):
    slug = safe_slug(a["slug"])
    title = html.escape(str(a.get("title") or "Новости GTA 6"))
    excerpt = html.escape(str(a.get("excerpt") or "")[:300])
    canonical = f"{SITE}/news/{urllib.parse.quote(slug)}/"
    published = iso_date(a.get("published_at"))
    modified = iso_date(a.get("updated_at") or a.get("published_at"))
    source = a.get("source_url")
    source_html = ""
    if source and str(source).startswith(("https://", "http://")):
        source_html = '<p class="source">Первоисточник: <a href="' + html.escape(source, quote=True) + '" rel="nofollow noopener noreferrer" target="_blank">открыть источник ↗</a></p>'
    schema = {
        "@context":"https://schema.org", "@type":"NewsArticle",
        "headline":str(a.get("title") or "Новости GTA 6"),
        "description":str(a.get("excerpt") or ""),
        "datePublished":published, "dateModified":modified, "inLanguage":"ru",
        "mainEntityOfPage":{"@type":"WebPage","@id":canonical},
        "author":{"@type":"Organization","name":"Редакция GTA6PC"},
        "publisher":{"@type":"Organization","name":"GTA6PC — независимый фан-проект","url":SITE+"/"},
        "isAccessibleForFree":True
    }
    crumb = {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Главная","item":SITE+"/"},
        {"@type":"ListItem","position":2,"name":"Новости GTA 6","item":SITE+"/news.html"},
        {"@type":"ListItem","position":3,"name":str(a.get("title") or "Новость"),"item":canonical}
    ]}
    schema_json = json.dumps(schema, ensure_ascii=False).replace("</", "<\\/")
    crumb_json = json.dumps(crumb, ensure_ascii=False).replace("</", "<\\/")
    doc = f'''<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#090909"><link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="/assets/apple-touch-icon.png"><title>{title} | Новости GTA 6 — GTA6PC</title>
<meta name="description" content="{excerpt}"><meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{html.escape(canonical, quote=True)}">
<meta property="og:type" content="article"><meta property="og:locale" content="ru_RU">
<meta property="og:site_name" content="GTA6PC — независимый фан-проект">
<meta property="og:title" content="{title}"><meta property="og:description" content="{excerpt}">
<meta property="og:url" content="{html.escape(canonical, quote=True)}">
<meta property="article:published_time" content="{html.escape(published, quote=True)}">
<meta property="article:modified_time" content="{html.escape(modified, quote=True)}">
<meta name="twitter:card" content="summary"><meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{excerpt}">
<script type="application/ld+json">{schema_json}</script><script type="application/ld+json">{crumb_json}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800;900&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#090909;color:#fff;font-family:Manrope,Arial,sans-serif;line-height:1.8}}
.wrap{{width:min(820px,calc(100% - 32px));margin:auto}}header{{border-bottom:1px solid #ffffff20;padding:18px 0}}
a{{color:#f5c451;text-decoration:none}}.logo{{font-weight:900;letter-spacing:1px}}nav{{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;font-weight:800}}
.brand-lockup{{display:flex;align-items:center;gap:11px;color:#fff;text-decoration:none;flex-shrink:0}}.brand-lockup img{{width:42px;height:42px;object-fit:cover;border-radius:50%;border:1px solid rgba(245,196,81,.55)}}.brand-copy{{display:flex;flex-direction:column;gap:3px;line-height:1.05}}.brand-copy strong{{font-size:14px;letter-spacing:1px}}.brand-copy small{{font-size:8px;letter-spacing:1.5px;color:#d9b85f;font-weight:900}}
main{{padding:52px 0 70px}}.crumbs{{font-size:12px;color:#999}}.date{{color:#f5c451;font-size:12px;font-weight:800;margin-top:28px}}
h1{{font-size:clamp(30px,6vw,52px);line-height:1.15;margin:12px 0 18px}}.excerpt{{font-size:17px;color:#c7c7c7;border-left:3px solid #f5c451;padding:12px 18px;margin:22px 0}}
.content p{{font-size:15px;color:#ddd;margin:0 0 18px}}.source{{border-top:1px solid #ffffff22;padding-top:20px;margin-top:30px}}
.back{{display:inline-block;margin-top:34px;font-size:12px;font-weight:900}}footer{{border-top:1px solid #ffffff20;color:#888;text-align:center;padding:30px 0;font-size:11px}}
</style></head><body><header><div class="wrap"><a class="brand-lockup" href="/" aria-label="GTA6PC Community Project — главная"><img src="/assets/gta6pc-logo-192.png" alt="Логотип GTA6PC" width="42" height="42"><span class="brand-copy"><strong>GTA6PC</strong><small>COMMUNITY PROJECT</small></span></a><nav><a href="/">Главная</a><a href="/release-pc.html">Выход GTA 6 на ПК</a><a href="/news.html">Все новости</a><a href="/#vote">Голосование</a></nav></div></header>
<main class="wrap"><div class="crumbs"><a href="/">Главная</a> / <a href="/news.html">Новости GTA 6</a> / {title}</div>
<div class="date">{html.escape(human_date(a.get("published_at")))} · Редакция GTA6PC</div><h1>{title}</h1>
<div class="excerpt">{excerpt}</div><article class="content">{paragraphs(a.get("body"))}</article>{source_html}
<a class="back" href="/news.html">← КО ВСЕМ НОВОСТЯМ</a></main>
<footer><div class="wrap">GTA6PC — независимый фан-проект. Не связан с Rockstar Games или Take-Two Interactive.</div></footer></body></html>'''
    target = OUT / slug / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
    return canonical, modified[:10]

# Remove old generated pages so unpublished/deleted articles are not left behind.
for p in OUT.glob("*/index.html"):
    p.unlink()
for d in list(OUT.iterdir()):
    if d.is_dir():
        try: d.rmdir()
        except OSError: pass

urls = [
    (SITE + "/", "weekly", "1.0", "2026-12-04"),
    (SITE + "/release-pc.html", "weekly", "0.9", "2026-12-04"),
    (SITE + "/news.html", "daily", "0.8", "2026-12-04")
]
for article in articles:
    loc, lastmod = make_page(article)
    urls.append((loc, "monthly", "0.7", lastmod))
urlset = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
for loc, freq, priority, lastmod in urls:
    node = SubElement(urlset, "url")
    SubElement(node, "loc").text = loc
    SubElement(node, "lastmod").text = lastmod
    SubElement(node, "changefreq").text = freq
    SubElement(node, "priority").text = priority
ElementTree(urlset).write(ROOT / "sitemap.xml", encoding="utf-8", xml_declaration=True)
print(f"Generated {len(articles)} static news pages and sitemap with {len(urls)} URLs.")

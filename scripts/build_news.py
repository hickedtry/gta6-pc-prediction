#!/usr/bin/env python3
import os, json, html, re, urllib.request, urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, ElementTree

SITE = "https://gta6pc.tech"
IMAGE_URL = SITE + "/assets/news-hero.png"
LOGO_URL = SITE + "/assets/gta6pc-logo-192.png"
YANDEX_METRIKA_ID = "114884630"

# Yandex.Metrica counter for every generated news article.
METRIKA_HEAD = """
<script type="text/javascript">
(function(m,e,t,r,i,k,a){
    m[i]=m[i]||function(){(m[i].a=m[i].a||[]).push(arguments)};
    m[i].l=1*new Date();
    for (var j=0; j<document.scripts.length; j++){if(document.scripts[j].src===r){return;}}
    k=e.createElement(t),a=e.getElementsByTagName(t)[0],k.async=1,k.src=r,a.parentNode.insertBefore(k,a)
})(window, document, "script", "https://mc.yandex.ru/metrika/tag.js", "ym");
ym(114884630, "init", {
    clickmap:true,
    trackLinks:true,
    accurateTrackBounce:true,
    webvisor:true
});
</script>
"""
METRIKA_NOSCRIPT = '<noscript><div><img src="https://mc.yandex.ru/watch/114884630" style="position:absolute; left:-9999px;" alt=""></div></noscript>'
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "news"
OUT.mkdir(exist_ok=True)
URL = os.environ.get("SUPABASE_URL", "").rstrip("/")
KEY = os.environ.get("SUPABASE_ANON_KEY", "")
if not URL or not KEY:
    raise SystemExit("Set SUPABASE_URL and SUPABASE_ANON_KEY environment variables.")

params = urllib.parse.urlencode({
    "select": "slug,title,excerpt,body,source_url,published_at,updated_at",
    "is_published": "eq.true", "order": "published_at.desc", "limit": "500"
})
req = urllib.request.Request(URL + "/rest/v1/news?" + params, headers={
    "apikey": KEY, "Authorization": "Bearer " + KEY, "Accept": "application/json"
})
with urllib.request.urlopen(req, timeout=30) as response:
    articles = json.loads(response.read().decode("utf-8"))

def iso_date(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None: dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()
    except (TypeError, ValueError, AttributeError):
        return datetime.now(timezone.utc).isoformat()

def human_date(value):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        months = ["января","февраля","марта","апреля","мая","июня","июля","августа","сентября","октября","ноября","декабря"]
        return f"{dt.day} {months[dt.month-1]} {dt.year}"
    except (TypeError, ValueError, AttributeError):
        return ""

def safe_slug(value):
    value = re.sub(r"[^\w-]+", "-", str(value or "").strip().lower(), flags=re.UNICODE)
    value = re.sub(r"-+", "-", value).strip("-")
    if not value: raise ValueError("News article has empty/invalid slug.")
    return value

def anchor_id(value):
    value = str(value or "").strip().lower()
    value = re.sub(r"[^\w\s-]", "", value, flags=re.UNICODE)
    value = re.sub(r"[\s_]+", "-", value)
    value = re.sub(r"-+", "-", value).strip("-")
    return value or "section"

def render_body(value):
    # Safe Markdown subset; raw HTML from the database is never rendered.
    out, paragraph, bullets, toc = [], [], [], []
    used_ids = set()

    def flush_p():
        if paragraph:
            out.append("<p>" + "<br>".join(html.escape(x) for x in paragraph) + "</p>")
            paragraph.clear()

    def flush_ul():
        if bullets:
            out.append("<ul>" + "".join("<li>"+html.escape(x)+"</li>" for x in bullets) + "</ul>")
            bullets.clear()

    def heading(level, text):
        flush_p()
        flush_ul()
        base = anchor_id(text)
        ident = base
        suffix = 2
        while ident in used_ids:
            ident = f"{base}-{suffix}"
            suffix += 1
        used_ids.add(ident)
        safe_text = html.escape(text)
        out.append(f'<h{level} id="{ident}">{safe_text}</h{level}>')
        if level == 2:
            toc.append((ident, text))

    for line in str(value or "").replace("\r", "").split("\n"):
        s = line.strip()
        if not s:
            flush_p()
            flush_ul()
        elif s.startswith("### "):
            heading(3, s[4:])
        elif s.startswith("## "):
            heading(2, s[3:])
        elif re.match(r"^[-*]\s+", s):
            flush_p()
            bullets.append(re.sub(r"^[-*]\s+", "", s))
        else:
            flush_ul()
            paragraph.append(s)

    flush_p()
    flush_ul()

    toc_html = ""
    if len(toc) >= 2:
        toc_html = (
            '<nav class="toc" aria-label="Содержание статьи">'
            '<div class="toc-title">Содержание</div><ol>'
            + "".join(f'<li><a href="#{html.escape(i, quote=True)}">{html.escape(t)}</a></li>' for i, t in toc)
            + '</ol></nav>'
        )
    return toc_html, "\n".join(out)

def make_page(a):
    slug = safe_slug(a.get("slug"))
    raw_title = str(a.get("title") or "Новости GTA 6")
    raw_excerpt = str(a.get("excerpt") or "")[:300]
    title, excerpt = html.escape(raw_title), html.escape(raw_excerpt)
    canonical = SITE + "/news/" + urllib.parse.quote(slug, safe="-_") + "/"
    published = iso_date(a.get("published_at"))
    modified = iso_date(a.get("updated_at") or a.get("published_at"))
    source_html = ""
    source = a.get("source_url")
    if source and str(source).startswith(("https://", "http://")):
        source_html = (
            '<section class="sources"><h2>Официальный источник и дополнительные материалы</h2>'
            '<p>Факты в материале сверяйте с первоисточником:</p>'
            '<a class="source-link" href="' + html.escape(str(source), quote=True) +
            '" rel="nofollow noopener noreferrer" target="_blank">Открыть первоисточник ↗</a></section>'
        )

    toc_html, body_html = render_body(a.get("body"))
    updated_label = human_date(a.get("updated_at") or a.get("published_at"))
    related = []
    for other in articles:
        if safe_slug(other.get("slug")) != slug and len(related) < 3:
            other_slug = safe_slug(other.get("slug"))
            other_title = html.escape(str(other.get("title") or "Новости GTA 6"))
            other_excerpt = html.escape(str(other.get("excerpt") or "")[:130])
            related.append(
                f'<a class="related-card" href="/news/{urllib.parse.quote(other_slug, safe="-_")}/">'
                f'<strong>{other_title}</strong><span>{other_excerpt}</span></a>'
            )
    related_html = (
        '<section class="related"><h2>Читайте также</h2><div class="related-grid">'
        + "".join(related) + '</div></section>'
        if related else ""
    )
    schema = {
        "@context":"https://schema.org", "@type":"NewsArticle",
        "headline":raw_title, "description":raw_excerpt,
        "image":[{"@type":"ImageObject","url":IMAGE_URL,"width":1712,"height":1024}],
        "datePublished":published, "dateModified":modified, "inLanguage":"ru",
        "mainEntityOfPage":{"@type":"WebPage","@id":canonical},
        "author":{"@type":"Organization","name":"Редакция GTA6PC COMMUNITY","url":SITE+"/"},
        "publisher":{"@type":"Organization","name":"GTA6PC COMMUNITY","url":SITE+"/",
            "logo":{"@type":"ImageObject","url":LOGO_URL,"width":192,"height":192}},
        "isAccessibleForFree":True
    }
    crumb = {"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[
        {"@type":"ListItem","position":1,"name":"Главная","item":SITE+"/"},
        {"@type":"ListItem","position":2,"name":"Новости GTA 6","item":SITE+"/news.html"},
        {"@type":"ListItem","position":3,"name":raw_title,"item":canonical}]}
    sj = json.dumps(schema, ensure_ascii=False).replace("</", "<\\/")
    cj = json.dumps(crumb, ensure_ascii=False).replace("</", "<\\/")
    c, img = html.escape(canonical, quote=True), html.escape(IMAGE_URL, quote=True)
    logo = html.escape(LOGO_URL, quote=True)
    doc = f"""<!doctype html>
<html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#090909"><title>{title} | Новости GTA 6 — GTA6PC COMMUNITY</title>
<meta name="description" content="{excerpt}"><meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{c}"><link rel="icon" href="/favicon.ico"><link rel="apple-touch-icon" href="{logo}">
<meta property="og:type" content="article"><meta property="og:locale" content="ru_RU"><meta property="og:site_name" content="GTA6PC COMMUNITY">
<meta property="og:title" content="{title}"><meta property="og:description" content="{excerpt}"><meta property="og:url" content="{c}">
<meta property="og:image" content="{img}"><meta property="og:image:secure_url" content="{img}"><meta property="og:image:type" content="image/png">
<meta property="og:image:width" content="1712"><meta property="og:image:height" content="1024"><meta property="og:image:alt" content="GTA6PC COMMUNITY — новости GTA 6">
<meta property="article:published_time" content="{html.escape(published, quote=True)}"><meta property="article:modified_time" content="{html.escape(modified, quote=True)}">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:title" content="{title}"><meta name="twitter:description" content="{excerpt}"><meta name="twitter:image" content="{img}">
<script type="application/ld+json">{sj}</script><script type="application/ld+json">{cj}</script>
<link rel="preconnect" href="https://fonts.googleapis.com"><link href="https://fonts.googleapis.com/css2?family=Manrope:wght@400;600;700;800;900&display=swap" rel="stylesheet">
<style>
*{{box-sizing:border-box}}body{{margin:0;background:#090909;color:#fff;font-family:Manrope,Arial,sans-serif;line-height:1.8}}
.wrap{{width:min(820px,calc(100% - 32px));margin:auto}}header{{border-bottom:1px solid #ffffff20;padding:18px 0}}
a{{color:#f5c451;text-decoration:none}}nav{{display:flex;gap:18px;flex-wrap:wrap;font-size:12px;font-weight:800;align-items:center}}
.logo{{font-weight:900;letter-spacing:1px}}main{{padding:42px 0 70px}}.crumbs{{font-size:12px;color:#999;overflow-wrap:anywhere}}
.date{{color:#f5c451;font-size:12px;font-weight:800;margin-top:28px}}h1{{font-size:clamp(30px,6vw,52px);line-height:1.15;margin:12px 0 18px}}
.hero-image{{display:block;width:100%;max-height:420px;aspect-ratio:16/9;object-fit:cover;border:1px solid #ffffff20;border-radius:16px;margin:26px auto}}
.excerpt{{font-size:17px;color:#c7c7c7;border-left:3px solid #f5c451;padding:12px 18px;margin:22px 0}}
.content p,.content li{{font-size:15px;color:#ddd;margin:0 0 18px}}.content h2{{font-size:25px;line-height:1.25;margin:34px 0 14px}}
.content h3{{font-size:19px;margin:26px 0 10px}}.content ul{{padding-left:22px;margin:0 0 22px}}
.toc{{background:#15131d;border:1px solid #ffffff20;border-radius:14px;padding:18px 22px;margin:26px 0 32px}}.toc-title{{font-weight:900;color:#f5c451;margin-bottom:8px}}.toc ol{{margin:0;padding-left:22px}}.toc li{{margin:5px 0;color:#ddd;font-size:14px}}.toc a{{color:#ddd}}.toc a:hover{{color:#f5c451}}
.meta-row{{display:flex;gap:12px;flex-wrap:wrap;color:#999;font-size:12px;margin:12px 0 22px}}.meta-row strong{{color:#ddd}}
.sources{{border:1px solid #ffffff22;background:#12111a;border-radius:14px;padding:20px;margin-top:36px}}.sources h2,.related h2{{font-size:21px;margin:0 0 10px}}.sources p{{color:#bbb;margin:0 0 10px}}.source-link{{display:inline-block;font-weight:800}}
.related{{margin-top:42px}}.related-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:12px}}.related-card{{display:flex;flex-direction:column;gap:8px;padding:16px;border:1px solid #ffffff20;border-radius:12px;background:#15131d;color:#fff}}.related-card strong{{line-height:1.4}}.related-card span{{font-size:12px;color:#aaa;line-height:1.5}}
.back{{display:inline-block;margin-top:34px;font-size:12px;font-weight:900}}
footer{{border-top:1px solid #ffffff20;color:#888;text-align:center;padding:30px 0;font-size:11px}}
@media(max-width:600px){{nav{{gap:12px}}main{{padding-top:24px}}.hero-image{{width:100%;height:180px;max-height:180px;aspect-ratio:16/9;object-fit:cover;border-radius:10px;margin:16px auto 20px}}}}
</style>{METRIKA_HEAD}</head><body>{METRIKA_NOSCRIPT}<header><div class="wrap"><nav>
<a class="logo" href="/" style="display:flex;align-items:center;gap:8px"><img src="/assets/gta6pc-logo-192.png" alt="Логотип GTA6PC" width="34" height="34" style="border-radius:50%">GTA6PC COMMUNITY</a>
<a href="/">Главная</a><a href="/release-pc.html">Выход GTA 6 на ПК</a><a href="/news.html">Все новости</a><a href="/#vote">Голосование</a>
</nav></div></header><main class="wrap">
<div class="crumbs"><a href="/">Главная</a> / <a href="/news.html">Новости GTA 6</a> / {title}</div>
<div class="date">{html.escape(human_date(a.get("published_at")))}</div>
<h1>{title}</h1>
<div class="meta-row"><span>Автор: <strong>Редакция GTA6PC COMMUNITY</strong></span><span>Обновлено: <strong>{html.escape(updated_label)}</strong></span></div>
<img class="hero-image" src="{img}" alt="GTA6PC COMMUNITY — новости и материалы о Grand Theft Auto VI" width="1712" height="1024" fetchpriority="high">
<div class="excerpt">{excerpt}</div>{toc_html}<article class="content">{body_html}</article>{source_html}{related_html}
<a class="back" href="/news.html">← КО ВСЕМ НОВОСТЯМ</a></main>
<footer><div class="wrap">GTA6PC COMMUNITY — независимый фан-проект. Не связан с Rockstar Games или Take-Two Interactive.</div></footer></body></html>"""
    target = OUT / slug / "index.html"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(doc, encoding="utf-8")
    return canonical, modified[:10]

for f in OUT.glob("*/index.html"): f.unlink()
for d in list(OUT.iterdir()):
    if d.is_dir():
        try: d.rmdir()
        except OSError: pass

today = datetime.now(timezone.utc).date().isoformat()
# Основные страницы сайта. Опубликованные новости добавляются ниже из Supabase.
urls = [
    (SITE + "/", "weekly", "1.0", today),
    (SITE + "/release-pc.html", "weekly", "0.9", today),
    (SITE + "/news.html", "daily", "0.8", today),
    (SITE + "/about.html", "monthly", "0.6", today),
    (SITE + "/giveaway-gta-6.html", "weekly", "0.8", today),
    (SITE + "/1win-gta-6.html", "monthly", "0.5", today),
]
for a in articles:
    loc, lastmod = make_page(a)
    urls.append((loc,"monthly","0.7",lastmod))
urlset = Element("urlset", xmlns="http://www.sitemaps.org/schemas/sitemap/0.9")
for loc,freq,priority,lastmod in urls:
    node=SubElement(urlset,"url"); SubElement(node,"loc").text=loc
    SubElement(node,"lastmod").text=lastmod; SubElement(node,"changefreq").text=freq
    SubElement(node,"priority").text=priority
ElementTree(urlset).write(ROOT/"sitemap.xml",encoding="utf-8",xml_declaration=True)
print(f"Generated {len(articles)} static news pages and sitemap with {len(urls)} URLs.")

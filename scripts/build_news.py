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
<link rel="stylesheet" href="/assets/navigation.css">
<style>
*{{box-sizing:border-box}}
:root{{--bg:#080b16;--panel:#11182a;--pink:#ff5ca8;--cyan:#54e5ef;--text:#f7f7fb;--muted:#a9afc2;--line:rgba(255,255,255,.10)}}
html{{scroll-behavior:smooth;scroll-padding-top:100px}}
body{{margin:0;background:radial-gradient(ellipse at 12% 0%,rgba(255,92,168,.10),transparent 34%),radial-gradient(ellipse at 90% 12%,rgba(84,229,239,.08),transparent 30%),var(--bg);color:var(--text);font-family:Manrope,Arial,sans-serif;line-height:1.8}}
.wrap{{width:min(920px,calc(100% - 36px));margin:auto}}
a{{color:var(--cyan);text-decoration:none}}a:hover{{color:var(--pink)}}
.news-site-header{{position:sticky;top:0;z-index:999;background:rgba(8,11,22,.90);backdrop-filter:blur(18px);-webkit-backdrop-filter:blur(18px);border-bottom:1px solid rgba(255,92,168,.22)}}
.news-topbar{{min-height:76px;display:flex;align-items:center;justify-content:space-between;gap:18px}}
.news-brand{{display:flex;align-items:center;gap:11px;color:#fff;text-decoration:none;min-width:0}}
.news-brand img{{width:42px;height:42px;border-radius:50%;object-fit:cover;border:1px solid rgba(255,92,168,.65);box-shadow:0 0 22px rgba(255,92,168,.16)}}
.news-brand span{{display:flex;flex-direction:column;gap:3px;line-height:1}}
.news-brand strong{{font-size:15px;letter-spacing:1.2px;font-weight:1000}}
.news-brand small{{font-size:8px;letter-spacing:1.7px;font-weight:900;color:#ff83bd}}
.news-topbar-copy{{margin-left:auto;color:#8f91a4;font-size:9px;font-weight:900;letter-spacing:1.7px}}
.news-site-header .g6-menu-toggle{{margin-left:0}}
main{{padding:38px 0 76px}}
.crumbs{{font-size:12px;color:var(--muted);overflow-wrap:anywhere;margin:0 0 22px}}
.date{{display:inline-flex;color:var(--pink);font-size:11px;font-weight:900;letter-spacing:1.3px;margin-top:8px}}
h1{{font-size:clamp(30px,5.5vw,54px);line-height:1.12;letter-spacing:-1.5px;margin:12px 0 18px;max-width:850px}}
.hero-image{{display:block;width:100%;max-height:460px;aspect-ratio:16/9;object-fit:cover;border:1px solid rgba(84,229,239,.25);border-radius:20px;margin:26px auto;box-shadow:0 22px 65px rgba(0,0,0,.32)}}
.excerpt{{font-size:17px;line-height:1.75;color:#e0e4f0;background:linear-gradient(110deg,rgba(255,92,168,.10),rgba(84,229,239,.07));border:1px solid rgba(255,92,168,.22);border-left:3px solid var(--pink);border-radius:0 14px 14px 0;padding:17px 20px;margin:24px 0}}
.content{{max-width:790px;margin:0 auto}}
.content p,.content li{{font-size:16px;color:#d7dbea;margin:0 0 20px;line-height:1.9}}
.content h2{{font-size:clamp(23px,3.5vw,30px);line-height:1.25;margin:42px 0 16px;color:#fff;scroll-margin-top:100px}}
.content h2:after{{content:"";display:block;width:54px;height:3px;margin-top:12px;border-radius:4px;background:linear-gradient(90deg,var(--pink),var(--cyan))}}
.content h3{{font-size:20px;line-height:1.35;margin:30px 0 12px;color:#fff}}
.content ul{{padding-left:24px;margin:0 0 24px}}.content li::marker{{color:var(--pink)}}
.toc{{background:linear-gradient(145deg,rgba(21,29,50,.96),rgba(13,18,33,.96));border:1px solid rgba(84,229,239,.18);border-radius:18px;padding:20px 24px;margin:28px 0 38px}}
.toc-title{{font-weight:1000;color:var(--cyan);letter-spacing:1px;text-transform:uppercase;font-size:12px;margin-bottom:10px}}
.toc ol{{margin:0;padding-left:22px}}.toc li{{margin:7px 0;color:#dce1ef;font-size:14px}}.toc a{{color:#dce1ef}}.toc a:hover{{color:var(--pink)}}
.meta-row{{display:flex;gap:10px 18px;flex-wrap:wrap;color:var(--muted);font-size:11px;margin:14px 0 22px}}.meta-row strong{{color:#e8eaf2}}
.sources{{border:1px solid rgba(84,229,239,.20);background:linear-gradient(145deg,#121a2d,#0d1323);border-radius:18px;padding:22px;margin:40px 0 0}}
.sources h2,.related h2{{font-size:21px;line-height:1.3;margin:0 0 10px;color:#fff}}.sources p{{color:var(--muted);margin:0 0 12px}}
.source-link{{display:inline-flex;align-items:center;padding:10px 15px;border-radius:10px;background:rgba(84,229,239,.10);border:1px solid rgba(84,229,239,.28);font-weight:900}}
.related{{margin-top:46px}}.related-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px}}
.related-card{{display:flex;flex-direction:column;gap:9px;padding:18px;border:1px solid var(--line);border-radius:15px;background:linear-gradient(145deg,#151d32,#0f1526);color:#fff;transition:transform .18s,border-color .18s}}
.related-card:hover{{transform:translateY(-3px);border-color:rgba(255,92,168,.48);color:#fff}}
.related-card strong{{line-height:1.45;font-size:14px}}.related-card span{{font-size:12px;color:var(--muted);line-height:1.6}}
.back{{display:inline-flex;margin-top:36px;font-size:11px;font-weight:1000;letter-spacing:1px;color:var(--cyan)}}
footer{{border-top:1px solid var(--line);color:#858da4;text-align:center;padding:30px 0;font-size:11px;margin-top:12px}}
@media(max-width:600px){{.wrap{{width:min(100% - 28px,920px)}}.news-topbar{{min-height:66px}}.news-topbar-copy{{display:none}}.news-brand img{{width:36px;height:36px}}main{{padding:24px 0 56px}}h1{{letter-spacing:-.8px}}.hero-image{{border-radius:13px;margin:18px auto 20px}}.excerpt{{font-size:15px;padding:14px 16px}}.content p,.content li{{font-size:15px;line-height:1.82}}.toc{{padding:17px 18px}}.sources{{padding:18px}}}}
@media(prefers-reduced-motion:reduce){{html{{scroll-behavior:auto}}.related-card{{transition:none}}}}
</style>{METRIKA_HEAD}</head><body>{METRIKA_NOSCRIPT}<header class="news-site-header"><div class="wrap news-topbar">
<a class="news-brand" href="/" aria-label="GTA6PC COMMUNITY — главная"><img src="/assets/gta6pc-logo-192.png" alt="" width="42" height="42"><span><strong>GTA6PC</strong><small>COMMUNITY PROJECT</small></span></a>
<div class="news-topbar-copy">НОВОСТИ И АНАЛИТИКА GTA 6</div>
<button class="g6-menu-toggle" type="button" aria-label="Открыть меню" aria-expanded="false" aria-controls="g6-menu-panel"><span></span><span></span><span></span></button>
</div></header><div id="g6-navigation-root"></div><main class="wrap">
<div class="crumbs"><a href="/">Главная</a> / <a href="/news.html">Новости GTA 6</a> / {title}</div>
<div class="date">{html.escape(human_date(a.get("published_at")))}</div>
<h1>{title}</h1>
<div class="meta-row"><span>Автор: <strong>Редакция GTA6PC COMMUNITY</strong></span><span>Обновлено: <strong>{html.escape(updated_label)}</strong></span></div>
<img class="hero-image" src="{img}" alt="GTA6PC COMMUNITY — новости и материалы о Grand Theft Auto VI" width="1712" height="1024" fetchpriority="high">
<div class="excerpt">{excerpt}</div>{toc_html}<article class="content">{body_html}</article>{source_html}{related_html}
<a class="back" href="/news.html">← КО ВСЕМ НОВОСТЯМ</a></main>
<footer><div class="wrap">GTA6PC COMMUNITY — независимый фан-проект. Не связан с Rockstar Games или Take-Two Interactive.</div></footer><script src="/assets/navigation.js" defer></script></body></html>"""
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

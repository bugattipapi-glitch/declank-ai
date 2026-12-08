#!/usr/bin/env python3
"""Build declank.ai's extra pages, sitemap and AI-assistant files.

Edit the markdown in site-src/pages/ (and site-src/llms-intro.md), then run:

    python3 site-src/build.py

It writes, inside public/:
  - one HTML page per markdown file (served at a clean URL, e.g. /slop-check)
  - a .md copy of each page for AI agents (e.g. /slop-check.md)
  - sitemap.xml, llms.txt, llms-full.txt and 404.html

The homepage (public/index.html) is hand-written and is not touched.
Commit the generated files: Vercel serves public/ as-is with no build step.
"""
import datetime
import html
import json
import pathlib
import re
import subprocess

import markdown
import yaml

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "site-src"
PUBLIC = ROOT / "public"
SITE = "https://www.declank.ai"  # declank.ai redirects here (Vercel domain setting)
BUSINESS_ID = SITE + "/#business"
TODAY = datetime.date.today().isoformat()
AREA = "Tucson, Oro Valley, Marana, Sahuarita, Vail and the Catalina Foothills"

# Shared <head> tags for icons and social cards (the homepage carries its own copy).
HEAD_EXTRA = f"""<meta property="og:image" content="{SITE}/assets/share.jpg">
<meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Replicant Repair: practical AI help for Tucson small businesses">
<meta name="twitter:card" content="summary_large_image">
<meta name="theme-color" content="#0a0d16">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon.ico" sizes="48x48">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">"""

# Keep the menu in step with the homepage's hand-written menu in public/index.html.
HEADER = """<a class="skip" href="#main">Skip to content</a>
<header><nav class="wrap nav" aria-label="Main navigation"><a class="wordmark" href="/" aria-label="Replicant Repair home"><img src="/assets/logo.svg" alt="Replicant Repair" class="wordmark-svg" width="213" height="44"></a><div class="nav-links" id="nav-links"><a href="/#bench">Diagnose</a><a href="/#week">A normal week</a><a href="/#repairs">Shop rates</a><a href="/#about">The human</a><a href="/faq">FAQ</a><a href="/library">Library</a><a href="https://replicant-repair-shop.fourthwall.com/">Merch</a><a href="/#slop-check" class="mobile-nav-cta">Free AI Checkup ↗</a></div><a class="btn small" href="/#slop-check">Free AI Checkup <span aria-hidden="true">↗</span></a><button class="menu" id="menu" aria-expanded="false" aria-controls="nav-links" aria-label="Toggle navigation">MENU +</button></nav></header>"""

FOOTER = f"""<footer><div class="wrap footer-grid"><div><strong>Human-finished in Tucson.</strong><span>© 2026 Replicant Repair · declank.ai</span></div><div class="footer-controls"><span>BASED IN TUCSON, ARIZONA</span></div></div>
<div class="wrap footer-more"><nav class="footer-links" aria-label="Site pages"><a href="/slop-check">Slop Check</a><a href="/ai-checkup">AI Checkup</a><a href="/quick-repair">Quick Repair</a><a href="/content-repair">Content repair</a><a href="/workflow-repair">Automations</a><a href="/ai-training">AI training</a><a href="/answers">Answers</a><a href="/faq">FAQ</a><a href="/library">Customer library</a><a href="/llms.txt">For AI assistants</a></nav><p class="footer-area">Serving {AREA}, and businesses anywhere remotely. Email <a href="mailto:jason@declank.ai">jason@declank.ai</a>.</p></div></footer>"""

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>{robots}
<meta name="description" content="{description}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="text/markdown" href="/{slug}.md" title="This page as markdown">
<meta property="og:type" content="{og_type}">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="Replicant Repair">
{head_extra}
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans:wght@400;500;600&family=Pixelify+Sans:wght@400;500;600;700&family=VT323&display=swap" rel="stylesheet">
<link rel="stylesheet" href="/styles.css">
<link rel="stylesheet" href="/pages.css">
<link rel="stylesheet" href="/radical-fork.css">
<script type="application/ld+json">
{jsonld}
</script>
</head>
<body class="scanlines">
{header}
<main id="main" class="page">
<div class="wrap page-wrap">
<nav class="crumbs" aria-label="Breadcrumb">{crumbs}</nav>
<span class="eyebrow">{eyebrow}</span>
<h1>{h1}</h1>
<p class="page-lead">{lead}</p>
{glance}
<div class="prose">
{body}
</div>
{cta_block}
{related}
</div>
</main>
{footer}
<script src="/pages.js" defer></script>
<script defer src="/_vercel/insights/script.js"></script>
</body>
</html>
"""


def last_changed(path):
    """Date a file last changed: today if it has uncommitted edits, else its last commit date."""
    rel = str(pathlib.Path(path).relative_to(ROOT))
    try:
        dirty = subprocess.run(["git", "status", "--porcelain", "--", rel], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        if dirty:
            return TODAY
        date = subprocess.run(["git", "log", "-1", "--format=%cs", "--", rel], cwd=ROOT, capture_output=True, text=True).stdout.strip()
        return date or TODAY
    except OSError:
        return TODAY


def load_pages():
    pages = []
    for path in sorted((SRC / "pages").rglob("*.md")):
        raw = path.read_text()
        _, front, body = raw.split("---", 2)
        meta = yaml.safe_load(front)
        meta["body_md"] = body.strip()
        meta.setdefault("slug", str(path.relative_to(SRC / "pages").with_suffix("")))
        meta["url"] = f"{SITE}/{meta['slug']}"
        meta["changed"] = str(meta.get("updated", last_changed(path)))
        pages.append(meta)
    return sorted(pages, key=lambda m: (m.get("order", 99), m["slug"]))


def md_to_html(text):
    out = markdown.markdown(text, extensions=["tables", "sane_lists", "attr_list"])
    # Open outside links in a new tab; keep internal links as they are.
    return re.sub(r'<a href="(https?://(?!(?:www\.)?declank\.ai)[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', out)


def faq_pairs(body_md):
    """Pull '### Question' + following paragraphs out of a page body."""
    pairs = []
    for block in re.split(r"^### ", body_md, flags=re.M)[1:]:
        q, _, a = block.partition("\n")
        a = re.split(r"^##", a, flags=re.M)[0].strip()
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", a)
        plain = re.sub(r"[*_`]", "", plain)
        pairs.append((q.strip(), " ".join(plain.split())))
    return pairs


def build_jsonld(p, by_slug):
    crumbs = [{"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"}]
    parent = p.get("parent")
    if parent:
        crumbs.append({"@type": "ListItem", "position": 2, "name": parent["name"], "item": SITE + parent["href"]})
    crumbs.append({"@type": "ListItem", "position": len(crumbs) + 1, "name": p["short"], "item": p["url"]})
    graph = [{"@type": "BreadcrumbList", "itemListElement": crumbs}]

    kind = p["type"]
    if kind == "service":
        for svc in p["services"]:
            item = {
                "@type": "Service",
                "name": svc["name"],
                "description": svc["description"],
                "serviceType": svc.get("serviceType", svc["name"]),
                "provider": {"@id": BUSINESS_ID},
                "areaServed": [{"@type": "City", "name": c + ", Arizona"} for c in ["Tucson", "Oro Valley", "Marana", "Sahuarita", "Vail"]],
                "url": p["url"],
            }
            price = svc.get("price")
            if price is not None:
                spec = {"@type": "PriceSpecification", "priceCurrency": "USD"}
                if isinstance(price, dict):
                    spec.update({k: str(v) for k, v in price.items()})
                else:
                    spec["price"] = str(price)
                item["offers"] = {"@type": "Offer", "priceSpecification": spec, "url": p["url"]}
            graph.append(item)
    elif kind == "answer":
        graph.append({
            "@type": "Article",
            "headline": p["h1"],
            "description": p["description"],
            "url": p["url"],
            "datePublished": str(p.get("published", TODAY)),
            "dateModified": p["changed"],
            "author": {"@type": "Person", "name": "Jason", "worksFor": {"@id": BUSINESS_ID}},
            "publisher": {"@id": BUSINESS_ID},
            "about": p.get("about", []),
        })
    elif kind == "faq":
        graph.append({
            "@type": "FAQPage",
            "url": p["url"],
            "mainEntity": [
                {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                for q, a in faq_pairs(p["body_md"])
            ],
        })
    elif kind == "hub":
        graph.append({
            "@type": "CollectionPage",
            "name": p["h1"],
            "url": p["url"],
            "hasPart": [{"@type": "Article", "headline": by_slug[s]["h1"], "url": by_slug[s]["url"]} for s in p["lists"]],
        })
    # A small copy of the business so each page stands on its own; the full record is on the homepage.
    graph.append({
        "@type": "ProfessionalService", "@id": BUSINESS_ID, "name": "Replicant Repair",
        "url": SITE + "/", "email": "jason@declank.ai",
        "address": {"@type": "PostalAddress", "addressLocality": "Tucson", "addressRegion": "AZ", "addressCountry": "US"},
    })
    return json.dumps({"@context": "https://schema.org", "@graph": graph}, indent=2, ensure_ascii=False)


def render(p, by_slug):
    e = html.escape
    parts = ['<a href="/">Home</a>']
    if p.get("parent"):
        parts.append(f'<a href="{p["parent"]["href"]}">{e(p["parent"]["name"])}</a>')
    parts.append(f'<span aria-current="page">{e(p["short"])}</span>')
    crumbs = ' <span aria-hidden="true">/</span> '.join(parts)

    glance = ""
    if p.get("glance"):
        rows = "".join(f"<div><dt>{e(k)}</dt><dd>{e(str(v))}</dd></div>" for item in p["glance"] for k, v in item.items())
        glance = f'<dl class="glance" aria-label="At a glance">{rows}</dl>'

    body = md_to_html(p["body_md"])
    if p.get("lists"):
        cards = "".join(
            f'<li><a href="/{s}"><strong>{e(by_slug[s]["h1"])}</strong><span>{e(by_slug[s]["description"])}</span></a></li>'
            for s in p["lists"])
        if p["type"] != "hub":
            body += f'\n<h2 id="longer-answers">{e(p.get("lists_heading", "More answers"))}</h2>'
        body += f'<ul class="answer-list">{cards}</ul>'

    related = ""
    if p.get("related"):
        links = "".join(f'<li><a href="/{s}">{e(by_slug[s]["short"])} <span aria-hidden="true">→</span></a></li>' for s in p["related"])
        related = f'<nav class="related" aria-label="Related pages"><span class="mono">KEEP READING</span><ul>{links}</ul></nav>'

    cta_title = e(p.get("cta_title", "What would you like off your desk?"))
    cta_text = e(p.get("cta_text", "Send a link or describe one recurring task. We reply within two business days with one observation, a suggested fix and a price."))
    if p["type"] == "service":
        cta_block = f"""<aside class="page-cta" id="quick-intake" aria-label="Request a free check">
<div class="page-cta-grid">
<div>
<span class="mono">FREE CHECK · NO OBLIGATION</span>
<h2>{cta_title}</h2>
<p>{cta_text}</p>
<p class="preview-note" style="text-align:left;margin-top:0;">Prefer email? <a class="text-link" href="mailto:jason@declank.ai">jason@declank.ai</a></p>
</div>
<form class="inline-ad-form" action="https://formsubmit.co/jason@declank.ai" method="post">
<input type="hidden" name="_subject" value="Inquiry from declank.ai/{e(p['slug'])}">
<input type="hidden" name="_template" value="table">
<input type="hidden" name="page" value="{e(p.get('form_label', p['short']))}">
<div class="field"><label for="pf-name">Your name</label><input id="pf-name" name="name" required autocomplete="name" placeholder="First and last"></div>
<div class="field"><label for="pf-email">Work email</label><input id="pf-email" name="email" type="email" required autocomplete="email" placeholder="you@yourbusiness.com"></div>
<div class="field"><label for="pf-note">What task or team question should we look at?</label><textarea id="pf-note" name="note" rows="3" required placeholder="A couple sentences or a link is plenty."></textarea></div>
<button class="btn" type="submit">Request Free Check <span aria-hidden="true">↗</span></button>
</form>
</div>
</aside>"""
    else:
        cta_block = f"""<aside class="page-cta" aria-label="Free check">
<span class="mono">FREE CHECK · NO OBLIGATION</span>
<h2>{cta_title}</h2>
<p>{cta_text}</p>
<a class="btn" href="/#slop-check">Free AI Checkup <span aria-hidden="true">↗</span></a>
</aside>"""

    return TEMPLATE.format(
        title=e(p["title"]), description=e(p["description"]), url=p["url"], slug=p["slug"],
        robots="", head_extra=HEAD_EXTRA,
        og_type="article" if p["type"] == "answer" else "website",
        jsonld=build_jsonld(p, by_slug), header=HEADER, footer=FOOTER, crumbs=crumbs,
        eyebrow=e(p["eyebrow"]), h1=e(p["h1"]), lead=e(p["lead"]), glance=glance, body=body,
        cta_block=cta_block,
        related=related,
    )


def render_404():
    links = "".join(f'<li><a href="{h}">{t} <span aria-hidden="true">→</span></a></li>' for h, t in [
        ("/", "Homepage"), ("/#slop-check", "Free AI Checkup"), ("/quick-repair", "Quick Repair"),
        ("/ai-training", "AI training"), ("/answers", "Answers"), ("/faq", "FAQ")])
    body = ('<p>That page isn\'t on the bench. The link may be old, or the address may have a typo. '
            'Try one of these instead, or email <a href="mailto:jason@declank.ai">jason@declank.ai</a>.</p>'
            f'<nav class="related" aria-label="Popular pages"><span class="mono">TRY THESE</span><ul>{links}</ul></nav>')
    html_out = TEMPLATE.format(
        title="Page not found | Replicant Repair", description="This page doesn't exist on declank.ai.",
        url=SITE + "/404", slug="llms", og_type="website", robots='\n<meta name="robots" content="noindex">',
        head_extra=HEAD_EXTRA, jsonld='{"@context": "https://schema.org", "@type": "WebPage", "name": "Page not found"}',
        header=HEADER, footer=FOOTER, crumbs='<a href="/">Home</a>', eyebrow="ERROR 404 · NO SUCH BAY",
        h1="We couldn't find that page.", lead="Nothing to repair here.", glance="", body=body, cta_block="", related="")
    # No canonical or markdown twin for the error page.
    html_out = re.sub(r'<link rel="canonical"[^>]*>\n', "", html_out)
    return re.sub(r'<link rel="alternate" type="text/markdown"[^>]*>\n', "", html_out)


def page_markdown(p):
    lines = [f"# {p['h1']}", "", f"Source: {p['url']}", "", f"> {p['lead']}", ""]
    for item in p.get("glance", []):
        for k, v in item.items():
            lines.append(f"- **{k}:** {v}")
    if p.get("glance"):
        lines.append("")
    lines.append(p["body_md"])
    if p.get("_lists"):
        lines.append("")
        if p["type"] != "hub":
            lines += [f"## {p.get('lists_heading', 'More answers')}", ""]
        lines += [f"- [{q['h1']}]({q['url']}): {q['description']}" for q in p["_lists"]]
    lines += ["", "---", f"Free check: {SITE}/#slop-check · jason@declank.ai · Replicant Repair, Tucson, Arizona"]
    return "\n".join(lines) + "\n"


def main():
    pages = load_pages()
    by_slug = {p["slug"]: p for p in pages}
    for p in pages:
        p["_lists"] = [by_slug[s] for s in p.get("lists", [])]
        for s in p.get("related", []) + p.get("lists", []):
            assert s in by_slug, f"{p['slug']}: unknown page '{s}'"

    for p in pages:
        out = PUBLIC / f"{p['slug']}.html"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render(p, by_slug))
        (PUBLIC / f"{p['slug']}.md").write_text(page_markdown(p))

    # sitemap.xml
    urls = [(SITE + "/", last_changed(PUBLIC / "index.html"))] + [(p["url"], p["changed"]) for p in pages]
    library = PUBLIC / "library.html"  # built separately by site-src/library.py
    if library.exists():
        urls.append((SITE + "/library", last_changed(library)))
    sm = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    sm += [f"  <url>\n    <loc>{u}</loc>\n    <lastmod>{d}</lastmod>\n  </url>" for u, d in urls]
    sm.append("</urlset>")
    (PUBLIC / "sitemap.xml").write_text("\n".join(sm) + "\n")

    # llms.txt (short map) and llms-full.txt (everything)
    intro = (SRC / "llms-intro.md").read_text().strip()
    groups = {"service": "Services", "answer": "Answers to common questions", "faq": "FAQ", "hub": None}
    lt = [intro, ""]
    for kind, heading in groups.items():
        if not heading:
            continue
        lt += [f"## {heading}", ""]
        lt += [f"- [{p['short']}]({p['url']}.md): {p['description']}" for p in pages if p["type"] == kind]
        lt.append("")
    lt += ["## Optional", "", f"- [Everything on this site in one file]({SITE}/llms-full.txt)", f"- [Homepage]({SITE}/)"]
    if library.exists():
        lt.append(f"- [Customer library]({SITE}/library.md): titles of the templates and guides that come with every job; opening the files takes the customer password")
    lt.append("")
    (PUBLIC / "llms.txt").write_text("\n".join(lt))

    order = [p for k in ("service", "answer", "faq") for p in pages if p["type"] == k]
    full = [intro, ""] + [page_markdown(p) for p in order]
    (PUBLIC / "llms-full.txt").write_text("\n\n".join(full))
    (PUBLIC / "404.html").write_text(render_404())

    # The library page is built by site-src/library.py (it needs the password); keep its menu and footer current here.
    if library.exists():
        page = library.read_text()
        page = re.sub(r'<a class="skip".*?</header>', lambda _: HEADER, page, count=1, flags=re.S)
        page = re.sub(r"<footer>.*?</footer>", lambda _: FOOTER, page, count=1, flags=re.S)
        library.write_text(page)
    print(f"Built {len(pages)} pages, sitemap ({len(urls)} URLs), llms.txt and llms-full.txt")


if __name__ == "__main__":
    main()

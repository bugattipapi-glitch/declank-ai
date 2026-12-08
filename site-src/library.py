#!/usr/bin/env python3
"""Build the customer library at declank.ai/library.

The library's markdown lives in library-src/ at the top of the repository. That
folder is git-ignored, so the files never reach the public repo in readable
form. This script encrypts each file with a key made from the customer password
and writes, inside public/:

  - library.html            the public catalog: titles, summaries and the unlock form
  - library.md              the same catalog as markdown, for AI assistants
  - library-data/*.json     each file, encrypted, plus all.json (the whole library as a zip)

Visitors can see every title. Opening a file decrypts it in their browser with
the password, so the password itself is never stored in this repository. The
password is trimmed and lowercased before use, so capital letters don't matter.

    python3 site-src/library.py            # build from library-src/
    python3 site-src/library.py unpack     # recreate library-src/ from public/library-data/all.json

Both ask for the password, or read it from the LIBRARY_PASSWORD environment
variable. To change the password: unpack with the old one, build with the new
one, and commit. Run site-src/build.py afterwards so the sitemap and llms.txt
pick up the library page.

Needs the markdown, pyyaml and cryptography Python packages.
"""
import base64
import getpass
import html
import io
import json
import os
import pathlib
import re
import sys
import zipfile

import markdown
import yaml
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import build  # noqa: E402  (shared header, footer and head tags)

ROOT = build.ROOT
PUBLIC = build.PUBLIC
SITE = build.SITE
LIB_SRC = ROOT / "library-src"
DATA = PUBLIC / "library-data"
ITERATIONS = 250_000
CHECK_TEXT = b"declank-library"
ZIP_NAME = "replicant-repair-library.zip"
ZIP_ROOT = "replicant-repair-library"


# ---------- crypto ----------

def b64(data):
    return base64.b64encode(data).decode("ascii")


def unb64(text):
    return base64.b64decode(text)


def normalize(password):
    return password.strip().lower().encode("utf-8")


def derive_key(password, salt, iterations=ITERATIONS):
    kdf = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=iterations)
    return kdf.derive(normalize(password))


def seal(key, data):
    iv = os.urandom(12)
    return {"iv": b64(iv), "ct": b64(AESGCM(key).encrypt(iv, data, None))}


def open_box(key, box):
    return AESGCM(key).decrypt(unb64(box["iv"]), unb64(box["ct"]), None)


def get_password():
    pw = os.environ.get("LIBRARY_PASSWORD")
    if not pw:
        pw = getpass.getpass("Customer library password: ")
    if not pw.strip():
        sys.exit("No password given.")
    return pw


def existing_manifest():
    page = PUBLIC / "library.html"
    if not page.exists():
        return None
    m = re.search(r'<script type="application/json" id="library-manifest">(.*?)</script>', page.read_text(), re.S)
    return json.loads(m.group(1)) if m else None


def key_for_build(password):
    """Reuse the current salt when the password hasn't changed, so customers stay unlocked across updates."""
    old = existing_manifest()
    if old:
        salt = unb64(old["kdf"]["salt"])
        key = derive_key(password, salt, old["kdf"]["iterations"])
        try:
            open_box(key, old["check"])
            if old["kdf"]["iterations"] == ITERATIONS:
                return salt, key
        except Exception:
            print("Password differs from the last build: making a new salt. Customers will need the new password.")
    salt = os.urandom(16)
    return salt, derive_key(password, salt)


# ---------- reading the library ----------

def split_front(raw):
    if not raw.startswith("---"):
        return {}, raw
    _, front, body = raw.split("---", 2)
    return yaml.safe_load(front) or {}, body.strip()


def slugify(name):
    stem = re.sub(r"\.md$", "", name)
    return re.sub(r"^\d+-", "", stem)


def load_items():
    """One item per top-level .md file, or per folder (shown by its README.md, downloaded as a zip)."""
    items = []
    for path in sorted(LIB_SRC.rglob("*")):
        rel = path.relative_to(LIB_SRC)
        if path.is_file() and path.suffix == ".md" and len(rel.parts) <= 2:
            source = path
            folder = None
        elif path.is_dir() and len(rel.parts) == 2:
            source = path / "README.md"
            folder = path
            if not source.exists():
                sys.exit(f"{rel}: a folder in the library needs a README.md")
        else:
            continue
        meta, body = split_front(source.read_text())
        for field in ("title", "section", "summary"):
            if not meta.get(field):
                sys.exit(f"{source.relative_to(LIB_SRC)}: missing '{field}' in the header")
        num = re.match(r"^(\d+)-", path.name)
        items.append({
            "id": slugify(path.name),
            "num": num.group(1) if num else "+",
            "title": str(meta["title"]),
            "section": str(meta["section"]),
            "summary": str(meta["summary"]),
            "time": str(meta.get("time", "")),
            "works_with": str(meta.get("works_with", "")),
            "updated": str(meta.get("updated", "")),
            "body": body,
            "source": source,
            "folder": folder,
        })
    ids = [i["id"] for i in items]
    dupes = {i for i in ids if ids.count(i) > 1}
    if dupes:
        sys.exit(f"Two library files would share the same address: {', '.join(sorted(dupes))}")
    return items


def zip_bytes(base, files, prefix=None):
    """Zip files, named by their path under base (inside a top folder called prefix, if given)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            rel = f.relative_to(base).as_posix()
            z.write(f, f"{prefix}/{rel}" if prefix else rel)
    return buf.getvalue()


# ---------- rendering ----------

FILL = re.compile(r"\[([A-Z][^\]<>\n]{0,90})\]")


def doc_html(body_md):
    out = markdown.markdown(body_md, extensions=["tables", "sane_lists", "fenced_code"])
    out = re.sub(r'<a href="(https?://(?!(?:www\.)?declank\.ai)[^"]+)"', r'<a href="\1" target="_blank" rel="noopener"', out)
    out = re.sub(r"<li>\[ \]\s*", '<li class="task"><span class="task-box" aria-hidden="true"></span>', out)
    # Highlight fill-in-the-blank brackets, outside of tags.
    parts = re.split(r"(<[^>]+>)", out)
    out = "".join(p if p.startswith("<") else FILL.sub(r'<mark class="fill">[\1]</mark>', p) for p in parts)
    return out


def section_order(items):
    seen = []
    for i in items:
        if i["section"] not in seen:
            seen.append(i["section"])
    return seen


def catalog_html(items):
    e = html.escape
    out = []
    for n, sec in enumerate(section_order(items)):
        rows = []
        for i in [x for x in items if x["section"] == sec]:
            meta = " · ".join(x for x in (i["time"], i["works_with"]) if x)
            rows.append(
                f'<li><a class="lib-item" href="#/{i["id"]}" data-id="{i["id"]}" data-file="/library-data/{i["id"]}.json">'
                f'<span class="lib-num" aria-hidden="true">{e(i["num"])}</span>'
                f'<span class="lib-text"><strong>{e(i["title"])}</strong><span>{e(i["summary"])}</span>'
                f'<span class="lib-meta">{e(meta)}</span></span>'
                f'<span class="lib-lock" aria-hidden="true"></span></a></li>')
        out.append(f'<section class="lib-section" aria-labelledby="lib-sec-{n}"><h2 id="lib-sec-{n}">{e(sec)}</h2>'
                   f'<ol class="lib-list">{"".join(rows)}</ol></section>')
    return "\n".join(out)


PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{description}">
<link rel="canonical" href="{url}">
<link rel="alternate" type="text/markdown" href="/library.md" title="This page as markdown">
<meta property="og:type" content="website">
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
<link rel="stylesheet" href="/library.css">
<script type="application/ld+json">
{jsonld}
</script>
<script type="application/json" id="library-manifest">{manifest}</script>
</head>
<body class="scanlines">
{header}
<main id="main" class="page library-page">
<div class="wrap page-wrap">
<nav class="crumbs" aria-label="Breadcrumb"><a href="/">Home</a> <span aria-hidden="true">/</span> <a href="/library" id="lib-crumb">Customer Library</a><span id="lib-crumb-doc" hidden> <span aria-hidden="true">/</span> <span aria-current="page"></span></span></nav>
<div id="lib-intro">
<span class="eyebrow">For customers · Replicant Repair</span>
<h1>The Customer Library</h1>
<p class="page-lead">Templates, checklists and guides that come with every Replicant Repair job. Fill them in, load them into Claude or ChatGPT, and keep them. Anyone can see what's on the shelf; opening a file takes the customer password.</p>

<div class="lib-gate" id="lib-gate">
<span class="mono">Customers only</span>
<form id="lib-unlock" autocomplete="on">
<label for="lib-pass">Customer password</label>
<input type="text" name="username" value="declank.ai library" autocomplete="username" hidden>
<div class="lib-row"><input id="lib-pass" name="password" type="password" autocomplete="current-password" required spellcheck="false" autocapitalize="off"><button class="btn" type="submit" id="lib-submit">Unlock <span aria-hidden="true">↗</span></button></div>
<p class="lib-msg" id="lib-msg" role="status" aria-live="polite"></p>
</form>
<p class="lib-note">You get the password with your first job. Lost it? Email <a class="text-link" href="mailto:jason@declank.ai">jason@declank.ai</a>.</p>
<noscript><p class="lib-msg">Turn on JavaScript to open the library.</p></noscript>
</div>

<div class="lib-gate lib-open" id="lib-open" hidden>
<span class="mono">Unlocked on this device</span>
<p>New here? Open <a class="text-link" href="#/start-here">Start here</a> first. It explains the order and how to fill in the files.</p>
<div class="lib-actions"><button class="btn" type="button" id="lib-all">Download everything (.zip)</button><button class="btn secondary" type="button" id="lib-lock">Lock</button></div>
<p class="lib-msg" id="lib-all-msg" role="status" aria-live="polite"></p>
</div>

<div id="lib-catalog">
{catalog}
</div>

<aside class="page-cta" aria-label="Not a customer yet">
<span class="mono">Not a customer yet?</span>
<h2>The library comes with the work.</h2>
<p>Every Replicant Repair customer gets the password with their first job. Start with a free check: we reply within two business days with one observation, a suggested fix and a price.</p>
<a class="btn" href="/#slop-check">Free AI Checkup <span aria-hidden="true">↗</span></a>
</aside>
</div>

<div id="lib-reader" class="lib-reader" hidden>
<div class="lib-reader-bar"><a href="#" class="lib-back" id="lib-back"><span aria-hidden="true">←</span> All files</a><button class="btn small" type="button" id="lib-dl">Download</button></div>
<p class="mono lib-reader-meta" id="lib-reader-meta"></p>
<article class="prose lib-doc" id="lib-doc" tabindex="-1"></article>
<nav class="lib-pager" id="lib-pager" aria-label="Library files"></nav>
</div>
</div>
</main>
{footer}
<script src="/pages.js" defer></script>
<script src="/library.js" defer></script>
<script defer src="/_vercel/insights/script.js"></script>
</body>
</html>
"""


def catalog_markdown(items):
    lines = ["# The Customer Library", "", f"Source: {SITE}/library", "",
             "> Templates, checklists and guides that come with every Replicant Repair job. The titles below are public. "
             "Opening a file takes the customer password, which every customer gets with their first job.", ""]
    for sec in section_order(items):
        lines += [f"## {sec}", ""]
        lines += [f"- **{i['title']}:** {i['summary']}" for i in items if i["section"] == sec]
        lines.append("")
    lines += ["---", f"Free check: {SITE}/#slop-check · jason@declank.ai · Replicant Repair, Tucson, Arizona"]
    return "\n".join(lines) + "\n"


def jsonld(items):
    return json.dumps({"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Home", "item": SITE + "/"},
            {"@type": "ListItem", "position": 2, "name": "Customer Library", "item": SITE + "/library"}]},
        {"@type": "CollectionPage", "name": "The Customer Library", "url": SITE + "/library",
         "description": "Templates, checklists and guides included with Replicant Repair jobs.",
         "hasPart": [{"@type": "CreativeWork", "name": i["title"], "abstract": i["summary"],
                      "isAccessibleForFree": False} for i in items],
         "publisher": {"@id": build.BUSINESS_ID}},
    ]}, indent=2, ensure_ascii=False)


# ---------- commands ----------

def cmd_build():
    if not LIB_SRC.exists():
        sys.exit("library-src/ is missing. Run 'python3 site-src/library.py unpack' first.")
    items = load_items()
    password = get_password()
    salt, key = key_for_build(password)

    if DATA.exists():
        for old in DATA.glob("*.json"):
            old.unlink()
    DATA.mkdir(parents=True, exist_ok=True)

    for n, i in enumerate(items):
        if i["folder"]:
            # Zip the folder with itself as the top level, ready to upload as a Claude skill.
            files = sorted(p for p in i["folder"].rglob("*") if p.is_file() and p.name != ".DS_Store")
            download = {"name": f"{i['folder'].name}.zip", "type": "application/zip",
                        "b64": b64(zip_bytes(i["folder"].parent, files))}
        else:
            download = {"name": i["source"].name, "type": "text/markdown",
                        "b64": b64(i["source"].read_bytes())}
        payload = {
            "id": i["id"], "title": i["title"], "section": i["section"], "time": i["time"],
            "updated": i["updated"], "html": doc_html(i["body"]), "download": download,
            "prev": items[n - 1]["id"] if n > 0 else None,
            "next": items[n + 1]["id"] if n + 1 < len(items) else None,
        }
        box = seal(key, json.dumps(payload, ensure_ascii=False).encode("utf-8"))
        (DATA / f"{i['id']}.json").write_text(json.dumps(box))

    all_files = sorted(p for p in LIB_SRC.rglob("*") if p.is_file() and p.name != ".DS_Store")
    (DATA / "all.json").write_text(json.dumps(seal(key, zip_bytes(LIB_SRC, all_files, ZIP_ROOT))))

    manifest = {
        "v": 1, "kdf": {"salt": b64(salt), "iterations": ITERATIONS},
        "check": seal(key, CHECK_TEXT),
        "all": {"file": "/library-data/all.json", "name": ZIP_NAME},
        "titles": {i["id"]: i["title"] for i in items},
    }
    page = PAGE.format(
        title="Customer Library | Replicant Repair",
        description="Templates, checklists and guides that come with every Replicant Repair job. Titles are public; the files need the customer password.",
        url=SITE + "/library", head_extra=build.HEAD_EXTRA, jsonld=jsonld(items),
        manifest=json.dumps(manifest, separators=(",", ":")), header=build.HEADER, footer=build.FOOTER,
        catalog=catalog_html(items))
    (PUBLIC / "library.html").write_text(page)
    (PUBLIC / "library.md").write_text(catalog_markdown(items))
    print(f"Built the library: {len(items)} files, encrypted into public/library-data/")


def cmd_unpack():
    manifest = existing_manifest()
    if not manifest:
        sys.exit("public/library.html has no library manifest to unpack from.")
    password = get_password()
    key = derive_key(password, unb64(manifest["kdf"]["salt"]), manifest["kdf"]["iterations"])
    try:
        open_box(key, manifest["check"])
    except Exception:
        sys.exit("Wrong password.")
    data = open_box(key, json.loads((DATA / "all.json").read_text()))
    LIB_SRC.mkdir(exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        for name in z.namelist():
            rel = pathlib.PurePosixPath(name).relative_to(ZIP_ROOT)
            if ".." in rel.parts:
                continue
            out = LIB_SRC / rel
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(z.read(name))
    print(f"Unpacked the library into {LIB_SRC.relative_to(ROOT)}/")


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "build"
    {"build": cmd_build, "unpack": cmd_unpack}.get(command, lambda: sys.exit(f"Unknown command: {command}"))()

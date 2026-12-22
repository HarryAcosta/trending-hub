#!/usr/bin/env python3
"""
PulseTech Multilingual Publishing, Translation & SEO Pipeline
Automates:
  1. ideas.txt -> structured SEO Markdown drafts in drafts/
  2. Multi-language translation (DeepL / OpenAI / Mock fallback)
  3. Static HTML page generation (Home, Articles with In-Article Ad Slots, Legal pages)
  4. Per-language & master JSON indexes + multilingual sitemap.xml with hreflang
  5. Control & Tracking Recap reports (reports/recap_paginas.csv & reports/recap_paginas.md)
"""

import argparse
import csv
import datetime
import html
import json
import os
import re
import shutil
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from translator import Translator

ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = ROOT / "config" / "languages.json"
I18N_PATH = ROOT / "data" / "i18n.json"
DRAFTS_DIR = ROOT / "drafts"
PUBLISHED_DRAFTS_DIR = DRAFTS_DIR / "published"
IDEAS_FILE = ROOT / "ideas.txt"
DATA_DIR = ROOT / "data"
TEMPLATES_DIR = ROOT / "templates"
REPORTS_DIR = ROOT / "reports"
RECAP_CSV = REPORTS_DIR / "recap_paginas.csv"
RECAP_MD = REPORTS_DIR / "recap_paginas.md"
PROCESSED_IDEAS_FILE = DATA_DIR / "processed_ideas.json"

RECAP_HEADERS = [
    "ID",
    "Group ID",
    "Language",
    "Title",
    "Category",
    "Slug / Local URL",
    "Status",
    "Created Date",
    "Word Count",
    "Translation Mode",
    "Source",
]

LEGAL_CONTENT = {
    "en": {
        "privacy": "We respect your privacy. PulseTech collects minimal analytics and uses third-party advertising partners (such as Google AdSense) that may use cookies to serve relevant ads. You can opt out of personalized advertising at any time via your browser or Google Ads Settings.",
        "cookies": "Cookies help us remember your language preference, theme setting (light/dark), and measure site performance. Essential cookies are required for core functionality, while advertising cookies are only enabled with your consent.",
        "terms": "All editorial content on PulseTech is provided for informational purposes. Product specifications and prices may change. Unauthorized reproduction of our guides or reviews without attribution is prohibited.",
        "about": "PulseTech is an independent multilingual publication dedicated to testing and explaining emerging consumer technology, AI hardware, smart home ecosystems, and wearables for readers in English, Spanish, and French.",
        "contact": "Have a news tip, review unit, or partnership inquiry? Reach our editorial desk at editorial@pulsetech-demo.example.com. We aim to respond within two business days.",
    },
    "es": {
        "privacy": "Respetamos tu privacidad. PulseTech recopila analíticas mínimas y trabaja con socios publicitarios de terceros (como Google AdSense) que pueden usar cookies para mostrar anuncios relevantes. Puedes desactivar la publicidad personalizada en cualquier momento.",
        "cookies": "Las cookies nos ayudan a recordar tu idioma preferido, el tema visual (claro/oscuro) y medir el rendimiento del sitio. Las cookies esenciales son necesarias para el funcionamiento básico.",
        "terms": "Todo el contenido editorial de PulseTech se ofrece con fines informativos. Las especificaciones y precios de los productos pueden variar. Se prohíbe la reproducción sin atribución.",
        "about": "PulseTech es una publicación multilingüe independiente dedicada a analizar tecnología de consumo, hardware de IA, hogar inteligente y wearables para lectores en español, inglés y francés.",
        "contact": "¿Tienes una noticia, equipo para reseña o propuesta comercial? Escríbenos a editorial@pulsetech-demo.example.com. Respondemos en un plazo máximo de dos días laborables.",
    },
    "fr": {
        "privacy": "Nous respectons votre vie privée. PulseTech collecte des statistiques minimales et utilise des partenaires publicitaires tiers (tels que Google AdSense) susceptibles d'utiliser des cookies pour diffuser des annonces pertinentes.",
        "cookies": "Les cookies nous permettent de mémoriser votre langue, votre thème (clair/sombre) et d'analyser les performances du site. Les cookies essentiels assurent le fonctionnement de base.",
        "terms": "Tous les contenus éditoriaux de PulseTech sont fournis à titre informatif. Les caractéristiques et prix des produits peuvent évoluer. Toute reproduction sans attribution est interdite.",
        "about": "PulseTech est un média multilingue indépendant dédié aux tests et guides sur l'IA, les gadgets, la maison connectée et les objets portables en français, anglais et espagnol.",
        "contact": "Une actualité, un produit à tester ou un partenariat ? Contactez notre rédaction à editorial@pulsetech-demo.example.com. Nous répondons sous deux jours ouvrés.",
    },
}


def slugify(text: str) -> str:
    text = re.sub(r"^\[[A-Z]{2}\]\s*", "", text).strip()
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    ascii_text = re.sub(r"[^a-zA-Z0-9\s-]", "", ascii_text).lower()
    slug = re.sub(r"[\s_-]+", "-", ascii_text).strip("-")
    return slug or "article"


def load_json(path: Path, default):
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return default


def save_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def parse_frontmatter(raw_text: str) -> Tuple[Dict[str, str], str]:
    match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", raw_text, re.DOTALL)
    if not match:
        return {}, raw_text.strip()
    fm_block, body = match.group(1), match.group(2).strip()
    meta: Dict[str, str] = {}
    for line in fm_block.splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            meta[key.strip().lower()] = val.strip().strip('"').strip("'")
    return meta, body


def render_inline_md(text: str) -> str:
    text = html.escape(text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"\*(.+?)\*", r"<em>\1</em>", text)
    text = re.sub(r"`(.+?)`", r"<code>\1</code>", text)
    text = re.sub(r"\[([^\]]+)\]\((https?://[^\)]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', text)
    return text


def markdown_to_html_with_ads(md_text: str, ad_label: str) -> str:
    """Convert Markdown to semantic HTML and inject In-Article ad slots after 2nd paragraph and at midpoint."""
    lines = md_text.splitlines()
    blocks: List[str] = []
    paragraph_buf: List[str] = []
    list_buf: List[str] = []
    heading_idx = 0

    def flush_paragraph():
        if paragraph_buf:
            joined = " ".join(paragraph_buf).strip()
            if joined:
                blocks.append(f"<p>{render_inline_md(joined)}</p>")
            paragraph_buf.clear()

    def flush_list():
        if list_buf:
            items = "".join(f"<li>{render_inline_md(item)}</li>" for item in list_buf)
            blocks.append(f"<ul>{items}</ul>")
            list_buf.clear()

    for line in lines:
        stripped = line.strip()
        if not stripped:
            flush_paragraph()
            flush_list()
            continue

        if stripped.startswith("### "):
            flush_paragraph()
            flush_list()
            heading_idx += 1
            h_text = stripped[4:].strip()
            h_id = f"{slugify(h_text)}-{heading_idx}"
            blocks.append(f'<h3 id="{h_id}">{render_inline_md(h_text)}</h3>')
        elif stripped.startswith("## "):
            flush_paragraph()
            flush_list()
            heading_idx += 1
            h_text = stripped[3:].strip()
            h_id = f"{slugify(h_text)}-{heading_idx}"
            blocks.append(f'<h2 id="{h_id}">{render_inline_md(h_text)}</h2>')
        elif stripped.startswith("- ") or stripped.startswith("* "):
            flush_paragraph()
            list_buf.append(stripped[2:].strip())
        elif stripped.startswith("> "):
            flush_paragraph()
            flush_list()
            blocks.append(f"<blockquote><p>{render_inline_md(stripped[2:].strip())}</p></blockquote>")
        else:
            flush_list()
            paragraph_buf.append(stripped)

    flush_paragraph()
    flush_list()

    ad_slot_1 = (
        f'<!-- AD_SLOT: in_article_1 -->\n'
        f'<div class="ad-slot ad-slot-in-article" data-ad-location="in_article_1" data-ad-label="{html.escape(ad_label)}"></div>'
    )
    ad_slot_2 = (
        f'<!-- AD_SLOT: in_article_2 -->\n'
        f'<div class="ad-slot ad-slot-in-article" data-ad-location="in_article_2" data-ad-label="{html.escape(ad_label)}"></div>'
    )

    # Locate paragraph indices
    p_indices = [i for i, b in enumerate(blocks) if b.startswith("<p>")]
    insert_after_2nd = p_indices[1] + 1 if len(p_indices) >= 2 else len(blocks)
    midpoint = max(insert_after_2nd + 1, len(blocks) // 2 + 1)

    result: List[str] = []
    inserted_1 = False
    inserted_2 = False
    for idx, block in enumerate(blocks):
        result.append(block)
        if not inserted_1 and idx + 1 == insert_after_2nd:
            result.append(ad_slot_1)
            inserted_1 = True
        elif inserted_1 and not inserted_2 and idx + 1 >= midpoint:
            result.append(ad_slot_2)
            inserted_2 = True

    if not inserted_1:
        result.append(ad_slot_1)
    if not inserted_2:
        result.append(ad_slot_2)

    return "\n".join(result)


def render_template(template_str: str, context: Dict[str, str]) -> str:
    output = template_str
    for key, value in context.items():
        output = output.replace(f"{{{{{key}}}}}", str(value))
    return output


def generate_drafts_from_ideas(config: Dict) -> List[Dict]:
    """Turn new lines in ideas.txt into structured SEO Markdown drafts in drafts/."""
    if not IDEAS_FILE.exists():
        return []

    processed = set(load_json(PROCESSED_IDEAS_FILE, []))
    created_recaps: List[Dict] = []
    today = datetime.date.today().isoformat()
    default_lang = config["default_lang"]

    lines = [ln.strip() for ln in IDEAS_FILE.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.strip().startswith("#")]
    for idea in lines:
        if idea in processed:
            continue
        slug = slugify(idea)
        draft_path = DRAFTS_DIR / f"{slug}.md"
        if not draft_path.exists():
            content = f"""---
title: {idea}
category: ai-tech
date: {today}
excerpt: An in-depth look at {idea}, covering key features, real-world benchmarks, and buying advice.
image: https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80
tags: tech, gadgets, 2026, guide
source_lang: {default_lang}
source_type: Idea
---

{idea} is rapidly gaining traction among enthusiasts and everyday users alike. In this guide, we break down what matters most before you upgrade.

Whether you are optimizing for performance, battery efficiency, or long-term value, understanding the latest hardware shifts will help you make a smarter decision.

## Key Trends Driving {idea}

Recent breakthroughs in silicon efficiency and modular design have raised the bar across the industry. Manufacturers are now focusing on practical day-to-day gains rather than spec-sheet numbers alone.

### Performance and Efficiency Benchmarks

In everyday workloads, newer models deliver noticeably lower thermals and quieter operation while keeping power draw under control.

### Ecosystem and Compatibility

Before buying, verify compatibility with your existing chargers, displays, and smart home standards so you avoid hidden adapter costs.

## What to Look For Before Buying

- **Build quality and repairability:** Prioritize devices with accessible components and multi-year software support.
- **Connectivity:** Look for USB4, Wi-Fi 7, or Matter support depending on your setup.
- **Total cost of ownership:** Compare warranty coverage and energy efficiency over three to five years.

## Final Verdict

{idea} represents one of the most compelling upgrades of the year. Focus on the features you will use daily, and you will get lasting value from your investment.
"""
            DRAFTS_DIR.mkdir(parents=True, exist_ok=True)
            draft_path.write_text(content, encoding="utf-8")
            word_count = len(re.findall(r"\b\w+\b", content))
            created_recaps.append(
                {
                    "group_id": f"idea-{slug[:18]}",
                    "lang": default_lang,
                    "title": idea,
                    "category": "ai-tech",
                    "slug_url": f"drafts/{slug}.md",
                    "status": "Draft Generated",
                    "date": today,
                    "word_count": word_count,
                    "mode": "Original",
                    "source": "Idea",
                }
            )
        processed.add(idea)

    save_json(PROCESSED_IDEAS_FILE, sorted(processed))
    return created_recaps


def build_hreflang_tags(base_url: str, url_map: Dict[str, str], default_lang: str) -> str:
    tags = []
    for lang_code, rel_path in url_map.items():
        full_url = f"{base_url.rstrip('/')}/{rel_path.lstrip('/')}"
        tags.append(f'  <link rel="alternate" hreflang="{lang_code}" href="{full_url}">')
    default_rel = url_map.get(default_lang) or next(iter(url_map.values()))
    tags.append(f'  <link rel="alternate" hreflang="x-default" href="{base_url.rstrip("/")}/{default_rel.lstrip("/")}">')
    return "\n".join(tags)


def build_nav_links(lang: str, config: Dict, i18n: Dict, home_prefix: str) -> str:
    cats = config["categories"][:5]
    labels = i18n[lang]["categories"]
    links = [f'<a href="{home_prefix}index.html">{html.escape(i18n[lang]["nav_home"])}</a>']
    for cat in cats[:4]:
        links.append(f'<a href="{home_prefix}index.html#articles">{html.escape(labels.get(cat, cat))}</a>')
    return "\n        ".join(links)


def build_footer_legal_links(lang: str, i18n: Dict, page_prefix: str) -> str:
    legal = i18n[lang]["legal"]
    return "\n        ".join(
        f'<a href="{page_prefix}{info["slug"]}.html">{html.escape(info["label"])}</a>'
        for info in legal.values()
    )


def build_article_card_html(article: Dict, link_prefix: str) -> str:
    return f"""<article class="article-card" data-category="{html.escape(article['category'])}" data-reveal>
  <a class="card-media" href="{link_prefix}{article['slug']}.html">
    <img src="{html.escape(article['image'])}" alt="{html.escape(article['title'])}" width="640" height="400" loading="lazy">
  </a>
  <div class="card-body">
    <div class="card-meta">
      <span class="badge">{html.escape(article['category_label'])}</span>
      <time datetime="{article['date']}">{article['date']}</time>
    </div>
    <h3 class="card-title"><a href="{link_prefix}{article['slug']}.html">{html.escape(article['title'])}</a></h3>
    <p class="card-excerpt">{html.escape(article['excerpt'])}</p>
  </div>
</article>"""


def build_popular_list_html(articles: List[Dict], link_prefix: str) -> str:
    items = []
    for idx, art in enumerate(articles[:5], start=1):
        items.append(
            f'<li class="popular-item"><a href="{link_prefix}{art["slug"]}.html">'
            f'<span class="popular-rank">0{idx}</span>'
            f'<span class="popular-title">{html.escape(art["title"])}</span></a></li>'
        )
    return "\n          ".join(items)


def regenerate_site_pages(master_articles: List[Dict], config: Dict, i18n: Dict, target_langs: List[str]) -> None:
    base_url = config["base_url"]
    default_lang = config["default_lang"]
    site_name = config["site_name"]
    all_langs = list(config["languages"].keys())

    article_tpl = (TEMPLATES_DIR / "article_template.html").read_text(encoding="utf-8")
    home_tpl = (TEMPLATES_DIR / "home_template.html").read_text(encoding="utf-8")
    legal_tpl = (TEMPLATES_DIR / "legal_template.html").read_text(encoding="utf-8")

    # Group articles by translation_group_id for cross-language linking
    groups: Dict[str, Dict[str, Dict]] = {}
    for art in master_articles:
        groups.setdefault(art["translation_group_id"], {})[art["lang"]] = art

    for lang in all_langs:
        lang_articles = sorted(
            [a for a in master_articles if a["lang"] == lang],
            key=lambda x: (x["date"], x["slug"]),
            reverse=True,
        )
        save_json(DATA_DIR / f"articles_{lang}.json", lang_articles)

        if lang not in target_langs:
            continue

        lang_dir = ROOT / lang
        articles_dir = lang_dir / "articles"
        articles_dir.mkdir(parents=True, exist_ok=True)
        ui = i18n[lang]
        lang_meta = config["languages"][lang]

        # 1. Render each article page
        for art in lang_articles:
            group_variants = groups.get(art["translation_group_id"], {})
            hreflang_map = {
                l_code: f"{l_code}/articles/{variant['slug']}.html"
                for l_code, variant in group_variants.items()
            }
            canonical_url = f"{base_url.rstrip('/')}/{lang}/articles/{art['slug']}.html"

            # Language switcher routes directly to equivalent translated article or home
            switcher_links = []
            for l_code, l_info in config["languages"].items():
                active_cls = ' class="active"' if l_code == lang else ""
                if l_code in group_variants:
                    href = f"../../{l_code}/articles/{group_variants[l_code]['slug']}.html"
                else:
                    href = f"../../{l_code}/index.html"
                switcher_links.append(f'<a href="{href}"{active_cls}>{l_info["short"]}</a>')

            related = [a for a in lang_articles if a["slug"] != art["slug"]]
            same_cat = [a for a in related if a["category"] == art["category"]]
            other_cat = [a for a in related if a["category"] != art["category"]]
            related_pick = (same_cat + other_cat)[:2]

            json_ld = json.dumps(
                [
                    {
                        "@context": "https://schema.org",
                        "@type": "Article",
                        "headline": art["title"],
                        "description": art["excerpt"],
                        "image": art["image"],
                        "datePublished": art["date"],
                        "inLanguage": lang,
                        "publisher": {"@type": "Organization", "name": site_name},
                        "mainEntityOfPage": canonical_url,
                    },
                    {
                        "@context": "https://schema.org",
                        "@type": "BreadcrumbList",
                        "itemListElement": [
                            {"@type": "ListItem", "position": 1, "name": ui["nav_home"], "item": f"{base_url.rstrip('/')}/{lang}/index.html"},
                            {"@type": "ListItem", "position": 2, "name": art["category_label"], "item": f"{base_url.rstrip('/')}/{lang}/index.html#articles"},
                            {"@type": "ListItem", "position": 3, "name": art["title"], "item": canonical_url},
                        ],
                    },
                ],
                indent=2,
                ensure_ascii=False,
            )

            ctx = {
                "lang": lang,
                "locale": lang_meta["locale"],
                "site_name": site_name,
                "title": html.escape(art["title"]),
                "excerpt": html.escape(art["excerpt"]),
                "image": html.escape(art["image"]),
                "date": art["date"],
                "category_slug": html.escape(art["category"]),
                "article_slug": html.escape(art["slug"]),
                "category_label": html.escape(art["category_label"]),
                "reading_time": str(art["reading_time"]),
                "canonical_url": canonical_url,
                "hreflang_tags": build_hreflang_tags(base_url, hreflang_map, default_lang),
                "json_ld": json_ld,
                "nav_links": build_nav_links(lang, config, i18n, "../"),
                "lang_switcher": "\n          ".join(switcher_links),
                "article_html": art["body_html"],
                "encoded_url": urllib.parse.quote(canonical_url, safe=""),
                "encoded_title": urllib.parse.quote(art["title"], safe=""),
                "related_articles_html": "\n".join(build_article_card_html(r, "./") for r in related_pick),
                "popular_list_html": build_popular_list_html(lang_articles, "./"),
                "footer_legal_links": build_footer_legal_links(lang, i18n, "../"),
                **{k: html.escape(v) for k, v in ui.items() if isinstance(v, str)},
            }
            (articles_dir / f"{art['slug']}.html").write_text(render_template(article_tpl, ctx), encoding="utf-8")

        # 2. Render Home page
        home_hreflang_map = {l_code: f"{l_code}/index.html" for l_code in all_langs}
        home_switcher = "\n          ".join(
            f'<a href="../{l_code}/index.html"{" class=\"active\"" if l_code == lang else ""}>{l_info["short"]}</a>'
            for l_code, l_info in config["languages"].items()
        )
        hero_html = ""
        if lang_articles:
            top = lang_articles[0]
            hero_html = f"""<section class="hero-editorial">
  <span class="hero-eyebrow">{html.escape(ui['hero_badge'])} · {html.escape(top['category_label'])}</span>
  <h1 class="hero-headline"><a href="./articles/{top['slug']}.html">{html.escape(top['title'])}</a></h1>
  <p class="hero-subtitle">{html.escape(top['excerpt'])}</p>
  <div class="hero-actions">
    <a class="btn-primary" href="./articles/{top['slug']}.html">{html.escape(ui['read_article'])}</a>
  </div>
  <a class="hero-media-frame" href="./articles/{top['slug']}.html">
    <img src="{html.escape(top['image'])}" alt="{html.escape(top['title'])}" width="1200" height="514" loading="eager">
  </a>
</section>"""

        filter_pills = "\n          ".join(
            f'<button class="filter-pill" data-filter="{cat}" type="button">{html.escape(ui["categories"].get(cat, cat))}</button>'
            for cat in config["categories"]
        )
        home_json_ld = json.dumps(
            {
                "@context": "https://schema.org",
                "@type": "WebSite",
                "name": site_name,
                "url": f"{base_url.rstrip('/')}/{lang}/index.html",
                "inLanguage": lang,
            },
            indent=2,
            ensure_ascii=False,
        )
        home_ctx = {
            "lang": lang,
            "locale": lang_meta["locale"],
            "site_name": site_name,
            "canonical_url": f"{base_url.rstrip('/')}/{lang}/index.html",
            "hreflang_tags": build_hreflang_tags(base_url, home_hreflang_map, default_lang),
            "json_ld": home_json_ld,
            "nav_links": build_nav_links(lang, config, i18n, "./"),
            "lang_switcher": home_switcher,
            "hero_html": hero_html,
            "category_filter_pills": filter_pills,
            "article_grid_html": "\n".join(build_article_card_html(a, "./articles/") for a in lang_articles),
            "popular_list_html": build_popular_list_html(lang_articles, "./articles/"),
            "footer_legal_links": build_footer_legal_links(lang, i18n, "./"),
            **{k: html.escape(v) for k, v in ui.items() if isinstance(v, str)},
        }
        (lang_dir / "index.html").write_text(render_template(home_tpl, home_ctx), encoding="utf-8")

        # 3. Render Legal pages
        for legal_key, legal_info in ui["legal"].items():
            slug = legal_info["slug"]
            legal_hreflang_map = {l_code: f"{l_code}/{i18n[l_code]['legal'][legal_key]['slug']}.html" for l_code in all_langs}
            legal_switcher = "\n          ".join(
                f'<a href="../{l_code}/{i18n[l_code]["legal"][legal_key]["slug"]}.html"{" class=\"active\"" if l_code == lang else ""}>{l_info["short"]}</a>'
                for l_code, l_info in config["languages"].items()
            )
            body_text = LEGAL_CONTENT.get(lang, LEGAL_CONTENT["en"]).get(legal_key, "")
            legal_ctx = {
                "lang": lang,
                "site_name": site_name,
                "page_title": html.escape(legal_info["label"]),
                "page_body": f"<p>{html.escape(body_text)}</p>",
                "canonical_url": f"{base_url.rstrip('/')}/{lang}/{slug}.html",
                "hreflang_tags": build_hreflang_tags(base_url, legal_hreflang_map, default_lang),
                "nav_links": build_nav_links(lang, config, i18n, "./"),
                "lang_switcher": legal_switcher,
                "footer_legal_links": build_footer_legal_links(lang, i18n, "./"),
                **{k: html.escape(v) for k, v in ui.items() if isinstance(v, str)},
            }
            (lang_dir / f"{slug}.html").write_text(render_template(legal_tpl, legal_ctx), encoding="utf-8")


def generate_sitemap(master_articles: List[Dict], config: Dict) -> None:
    base_url = config["base_url"].rstrip("/")
    all_langs = list(config["languages"].keys())
    default_lang = config["default_lang"]
    today = datetime.date.today().isoformat()

    groups: Dict[str, Dict[str, Dict]] = {}
    for art in master_articles:
        groups.setdefault(art["translation_group_id"], {})[art["lang"]] = art

    urls_xml: List[str] = []

    # Home pages
    for lang in all_langs:
        alternates = [
            f'    <xhtml:link rel="alternate" hreflang="{l}" href="{base_url}/{l}/index.html"/>'
            for l in all_langs
        ]
        alternates.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{base_url}/{default_lang}/index.html"/>')
        urls_xml.append(
            f"  <url>\n    <loc>{base_url}/{lang}/index.html</loc>\n    <lastmod>{today}</lastmod>\n"
            + "\n".join(alternates)
            + "\n  </url>"
        )

    # Article pages
    for group_id, variants in groups.items():
        for lang, art in variants.items():
            alternates = [
                f'    <xhtml:link rel="alternate" hreflang="{l}" href="{base_url}/{l}/articles/{v["slug"]}.html"/>'
                for l, v in variants.items()
            ]
            def_art = variants.get(default_lang) or art
            alternates.append(
                f'    <xhtml:link rel="alternate" hreflang="x-default" href="{base_url}/{def_art["lang"]}/articles/{def_art["slug"]}.html"/>'
            )
            urls_xml.append(
                f'  <url>\n    <loc>{base_url}/{lang}/articles/{art["slug"]}.html</loc>\n    <lastmod>{art["date"]}</lastmod>\n'
                + "\n".join(alternates)
                + "\n  </url>"
            )

    sitemap_xml = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"\n'
        '        xmlns:xhtml="http://www.w3.org/1999/xhtml">\n'
        + "\n".join(urls_xml)
        + "\n</urlset>\n"
    )
    (ROOT / "sitemap.xml").write_text(sitemap_xml, encoding="utf-8")


def update_recap_reports(new_rows: List[Dict]) -> None:
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    existing_rows: List[Dict[str, str]] = []
    if RECAP_CSV.exists():
        with RECAP_CSV.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            existing_rows = list(reader)

    by_key = {(r["Language"], r["Slug / Local URL"]): r for r in existing_rows}
    next_id = len(existing_rows) + 1

    for row in new_rows:
        key = (row["lang"], row["slug_url"])
        if key in by_key:
            rec = by_key[key]
            rec.update(
                {
                    "Group ID": row["group_id"],
                    "Title": row["title"],
                    "Category": row["category"],
                    "Status": row["status"],
                    "Created Date": row["date"],
                    "Word Count": str(row["word_count"]),
                    "Translation Mode": row["mode"],
                    "Source": row["source"],
                }
            )
        else:
            rec = {
                "ID": f"PG-{next_id:04d}",
                "Group ID": row["group_id"],
                "Language": row["lang"],
                "Title": row["title"],
                "Category": row["category"],
                "Slug / Local URL": row["slug_url"],
                "Status": row["status"],
                "Created Date": row["date"],
                "Word Count": str(row["word_count"]),
                "Translation Mode": row["mode"],
                "Source": row["source"],
            }
            existing_rows.append(rec)
            by_key[key] = rec
            next_id += 1

    with RECAP_CSV.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=RECAP_HEADERS)
        writer.writeheader()
        writer.writerows(existing_rows)

    md_lines = [
        "# PulseTech — Publishing & Translation Recap",
        "",
        f"Last updated: `{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}`",
        "",
        "| " + " | ".join(RECAP_HEADERS) + " |",
        "| " + " | ".join(["---"] * len(RECAP_HEADERS)) + " |",
    ]
    for r in existing_rows:
        vals = [str(r.get(h, "")).replace("|", "\\|") for h in RECAP_HEADERS]
        md_lines.append("| " + " | ".join(vals) + " |")
    RECAP_MD.write_text("\n".join(md_lines) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="PulseTech Multilingual Publishing & Translation Pipeline")
    parser.add_argument("--ideas-only", action="store_true", help="Only convert ideas.txt into Markdown drafts.")
    parser.add_argument("--langs", type=str, default="", help="Comma-separated target languages (e.g. en,es).")
    args = parser.parse_args()

    config = load_json(CONFIG_PATH, {})
    i18n = load_json(I18N_PATH, {})
    all_langs = list(config["languages"].keys())

    if args.langs:
        target_langs = [l.strip().lower() for l in args.langs.split(",") if l.strip().lower() in all_langs]
        if not target_langs:
            raise SystemExit(f"No valid languages in --langs={args.langs}. Supported: {', '.join(all_langs)}")
    else:
        target_langs = all_langs

    # Step 1: Ideas -> Drafts
    idea_recaps = generate_drafts_from_ideas(config)
    if args.ideas_only:
        if idea_recaps:
            update_recap_reports(idea_recaps)
        print("=== PulseTech Pipeline (--ideas-only) ===")
        print(f"Ideas turned into drafts: {len(idea_recaps)}")
        print(f"Recap CSV: {RECAP_CSV}")
        print(f"Recap MD : {RECAP_MD}")
        return

    # Step 2: Process drafts/*.md
    translator = Translator()
    master_path = DATA_DIR / "articles.json"
    master_articles: List[Dict] = load_json(master_path, [])
    existing_keys = {(a["lang"], a["slug"]) for a in master_articles}

    draft_files = sorted(p for p in DRAFTS_DIR.glob("*.md") if p.is_file())
    PUBLISHED_DRAFTS_DIR.mkdir(parents=True, exist_ok=True)

    created_per_lang = {l: 0 for l in target_langs}
    skipped_duplicates = 0
    recap_rows: List[Dict] = list(idea_recaps)

    for draft_path in draft_files:
        raw = draft_path.read_text(encoding="utf-8")
        meta, body_md = parse_frontmatter(raw)
        if not meta.get("title"):
            print(f"[skip] Missing title in {draft_path.name}")
            continue

        source_lang = meta.get("source_lang", config["default_lang"]).lower()
        category = meta.get("category", "ai-tech").lower()
        date_str = meta.get("date", datetime.date.today().isoformat())
        image_url = meta.get("image", "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=1200&q=80")
        tags = [t.strip() for t in meta.get("tags", "").split(",") if t.strip()]
        source_type = meta.get("source_type", "Markdown")
        group_id = f"grp-{slugify(draft_path.stem)[:24]}"

        for lang in target_langs:
            title_t, mode_title = translator.translate(meta["title"], source_lang, lang, is_markdown=False)
            excerpt_t, _ = translator.translate(meta.get("excerpt", ""), source_lang, lang, is_markdown=False)
            body_t, mode_body = translator.translate(body_md, source_lang, lang, is_markdown=True)
            mode = "Original" if lang == source_lang else mode_body

            slug = slugify(title_t)
            if (lang, slug) in existing_keys:
                skipped_duplicates += 1
                continue

            word_count = len(re.findall(r"\b\w+\b", body_t))
            reading_time = max(1, round(word_count / 200))
            ad_label = i18n[lang]["ad_label"]
            body_html = markdown_to_html_with_ads(body_t, ad_label)
            cat_label = i18n[lang]["categories"].get(category, category)

            article_record = {
                "translation_group_id": group_id,
                "lang": lang,
                "slug": slug,
                "title": title_t,
                "category": category,
                "category_label": cat_label,
                "date": date_str,
                "excerpt": excerpt_t,
                "image": image_url,
                "tags": tags,
                "word_count": word_count,
                "reading_time": reading_time,
                "translation_mode": mode,
                "source": source_type,
                "body_html": body_html,
            }
            master_articles.append(article_record)
            existing_keys.add((lang, slug))
            created_per_lang[lang] += 1

            recap_rows.append(
                {
                    "group_id": group_id,
                    "lang": lang,
                    "title": title_t,
                    "category": category,
                    "slug_url": f"/{lang}/articles/{slug}.html",
                    "status": "Published",
                    "date": date_str,
                    "word_count": word_count,
                    "mode": mode,
                    "source": source_type,
                }
            )

        # Move processed draft to drafts/published/
        shutil.move(str(draft_path), str(PUBLISHED_DRAFTS_DIR / draft_path.name))

    # Sort master index newest to oldest
    master_articles.sort(key=lambda x: (x["date"], x["slug"]), reverse=True)
    save_json(master_path, master_articles)

    # Step 3: Render static HTML pages & sitemap
    regenerate_site_pages(master_articles, config, i18n, target_langs)
    generate_sitemap(master_articles, config)

    # Step 4: Update Recap Reports
    if recap_rows:
        update_recap_reports(recap_rows)

    # Step 5: Console Summary
    print("\n=== PulseTech Multilingual Pipeline Summary ===")
    print(f"Translator Provider : {translator.active_provider.upper()}")
    print(f"Ideas -> Drafts     : {len(idea_recaps)}")
    print("New Pages Created   : " + ", ".join(f"{l.upper()}={c}" for l, c in created_per_lang.items()))
    print(f"Skipped Duplicates  : {skipped_duplicates}")
    print(f"Recap CSV           : {RECAP_CSV}")
    print(f"Recap Markdown      : {RECAP_MD}")
    print("===============================================\n")


if __name__ == "__main__":
    main()

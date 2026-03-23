#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_fetch.py — Atlas News v2
Collecte RSS toutes les heures, fetch contenu articles, résumé court via Ollama.
Stockage incrémental dans data/articles/YYYYMMDD_articles.json
"""

import os
import json
import time
import hashlib
import logging
import re
import subprocess
import requests
import xml.etree.ElementTree as ET
from datetime import datetime
from urllib.parse import urlparse
from bs4 import BeautifulSoup

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
DATA_DIR  = os.path.join(BASE_DIR, "data", "articles")
LOG_DIR   = os.path.join(BASE_DIR, "data", "logs")
SEEN_FILE = os.path.join(BASE_DIR, "data", "seen_hashes.json")

OLLAMA_MODEL          = "mistral-small:22b"
MAX_ARTICLE_CHARS     = 3500
FETCH_TIMEOUT         = 10
MAX_ARTICLES_PER_FEED = 8

RSS_SOURCES = {

    # ── GÉOPOLITIQUE (12 sources — perspectives mondiales équilibrées) ─────────
    "geopolitique": [
        # Occident
        "https://www.france24.com/fr/rss",
        "https://www.france24.com/en/rss",
        "https://feeds.bbci.co.uk/news/world/rss.xml",
        "https://www.theguardian.com/world/rss",
        "https://www.euronews.com/rss",
        # Agences internationales
        "https://feeds.reuters.com/reuters/worldNews",
        "https://rss.app/feeds/Gn1GHXoIMrPw4QNj.xml",   # AP World
        # Sud global / Moyen-Orient
        "https://www.aljazeera.com/xml/rss/all.xml",
        "https://english.alarabiya.net/tools/rss.xml",
        # Europe / Asie
        "https://rss.dw.com/rdf/rss-en-all",
        "https://rss.dw.com/rdf/rss-fr-all",
        # Analyse internationale
        "https://www.courrierinternational.com/feed/rubrique/geopolitique/rss.xml",
    ],

    # ── ÉCONOMIE (8 sources) ───────────────────────────────────────────────────
    "economie": [
        "https://services.lesechos.fr/rss/les-echos-monde.xml",
        "https://www.cnbc.com/id/100003114/device/rss/rss.html",
        "https://www.politico.com/rss/politicopicks.xml",
        "https://fr.investing.com/rss/news.rss",
        "https://finance.yahoo.com/news/rssindex",
        "https://feeds.content.dowjones.io/public/rss/mw_realtimeheadlines",
        "https://www.courrierinternational.com/feed/rubrique/economie/rss.xml",
        "https://www.federalreserve.gov/feeds/press_all.xml",
    ],

    # ── CRYPTO & FINANCE NUMÉRIQUE (5 sources) ────────────────────────────────
    "crypto": [
        "https://cointelegraph.com/rss",
        "https://www.coindesk.com/arc/outboundfeeds/rss/",
        "https://cryptopanic.com/news/rss/",
        "https://theblock.co/rss.xml",
        "https://decrypt.co/feed",
    ],

    # ── TECH & IA (7 sources) ─────────────────────────────────────────────────
    "tech": [
        "https://www.technologyreview.com/stories.rss",
        "https://www.wired.com/feed/rss",
        "https://www.futura-sciences.com/rss/actualites.xml",
        "https://feeds.arstechnica.com/arstechnica/index",
        "https://hnrss.org/frontpage",                    # Hacker News top stories
        "https://www.01net.com/rss/",
        "https://next.ink/feed/",
    ],

    # ── FRANCE (6 sources — diversité politique) ──────────────────────────────
    "france": [
        "https://www.lemonde.fr/rss/une.xml",
        "https://www.lemonde.fr/rss/en_continu.xml",
        "https://www.liberation.fr/arc/outboundfeeds/rss/",
        "https://www.lefigaro.fr/rss/figaro_actualites.xml",
        "https://www.courrierinternational.com/feed/rubrique/france/rss.xml",
        "https://www.courrierinternational.com/feed/rubrique/societe/rss.xml",
    ],

    # ── MONDE (6 sources) ─────────────────────────────────────────────────────
    "monde": [
        "https://rss.nytimes.com/services/xml/rss/nyt/World.xml",
        "https://feeds.nbcnews.com/nbcnews/public/world",
        "https://www.courrierinternational.com/feed/all/rss.xml",
        "https://news.google.com/rss?hl=fr&gl=FR&ceid=FR:fr",
        "https://news.google.com/rss?hl=en&gl=EN&ceid=EN:en",
        "https://www.theatlantic.com/feed/all/",
    ],

    # ── SCIENCE & SANTÉ (5 sources — nouvelle catégorie) ─────────────────────
    "science": [
        "https://www.futura-sciences.com/rss/actualites.xml",
        "https://www.sciencesetavenir.fr/rss.xml",
        "https://feeds.feedburner.com/sciencedaily",
        "https://www.nature.com/nature.rss",
        "https://www.who.int/rss-feeds/news-english.xml",
    ],

    # ── ENVIRONNEMENT & CLIMAT (5 sources) ────────────────────────────────────
    "environnement": [
        "https://www.theguardian.com/environment/rss",
        "https://www.courrierinternational.com/feed/rubrique/science-environnement/rss.xml",
        "https://reporterre.net/spip.php?page=backend",
        "https://www.connaissancedesenergies.org/feed",
        "https://www.goodplanet.info/feed/",
    ],

    # ── SOCIÉTÉ & DROITS HUMAINS (4 sources — nouvelle catégorie) ────────────
    "societe": [
        "https://www.amnesty.org/en/feed/",
        "https://www.hrw.org/rss",
        "https://theconversation.com/global/articles.atom",
        "https://www.courrierinternational.com/feed/rubrique/expat/rss.xml",
    ],

    # ── CULTURE & ARTS (5 sources — nouvelle catégorie enrichie) ─────────────
    "culture": [
        "https://www.telerama.fr/rss.xml",
        "https://www.lemonde.fr/culture/rss/une.xml",
        "https://pitchfork.com/rss/news/",
        "https://www.courrierinternational.com/feed/rubrique/culture/rss.xml",
        "https://www.lesinrocks.com/feed/",
    ],

    # ── SPORT (3 sources — nouvelle catégorie) ────────────────────────────────
    "sport": [
        "https://www.lequipe.fr/rss/actu_rss.xml",
        "https://www.bbc.co.uk/sport/rss.xml",
        "https://www.espn.com/espn/rss/news",
    ],
}

# ─── LOGGING ──────────────────────────────────────────────────────────────────

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

from atlas_log import get_logger
log = get_logger("atlas_fetch")

# ─── SEEN HASHES ──────────────────────────────────────────────────────────────

def load_seen() -> set:
    if not os.path.exists(SEEN_FILE):
        return set()
    with open(SEEN_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)
    today_int = int(datetime.now().strftime("%Y%m%d"))
    return {h for h, d in data.items() if today_int - int(d) <= 7}

def save_seen(seen: set):
    today = datetime.now().strftime("%Y%m%d")
    existing = {}
    if os.path.exists(SEEN_FILE):
        with open(SEEN_FILE, "r", encoding="utf-8") as f:
            existing = json.load(f)
    for h in seen:
        if h not in existing:
            existing[h] = today
    with open(SEEN_FILE, "w", encoding="utf-8") as f:
        json.dump(existing, f, ensure_ascii=False)

def article_hash(url: str) -> str:
    return hashlib.md5(url.strip().encode()).hexdigest()

def fix_encoding(text: str) -> str:
    """Corrige le double-encodage UTF-8 fréquent dans les flux RSS (ex: Ã© -> é, Â  -> espace insécable)."""
    if not text:
        return text
    # Tente de re-encoder en latin-1 puis décoder en utf-8
    # Corrige les cas comme Ã© -> é, â€™ -> apostrophe, Â  -> espace insécable
    try:
        fixed = text.encode("latin-1").decode("utf-8")
        # Vérifie que le résultat est meilleur (moins de caractères bizarres)
        weird = sum(1 for c in text if ord(c) in range(0x80, 0xC0))
        weird_fixed = sum(1 for c in fixed if ord(c) in range(0x80, 0xC0))
        if weird_fixed < weird:
            return fixed
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    import html
    return html.unescape(text)

# ─── RSS FETCH ────────────────────────────────────────────────────────────────

def fetch_rss(url: str) -> list:
    headers = {"User-Agent": "Mozilla/5.0 (compatible; AtlasNews/2.0)"}
    try:
        r = requests.get(url, headers=headers, timeout=FETCH_TIMEOUT)
        r.raise_for_status()
        # BeautifulSoup XML parser gère l encodage depuis les bytes bruts
        # évite le double-encodage UTF-8 de xml.etree
        soup = BeautifulSoup(r.content, "xml")
        items = []
        for item in soup.find_all("item")[:MAX_ARTICLES_PER_FEED]:
            title_tag = item.find("title")
            link_tag  = item.find("link")
            pub_tag   = item.find("pubDate")
            title = title_tag.get_text().strip() if title_tag else ""
            link  = link_tag.get_text().strip()  if link_tag  else ""
            pub   = pub_tag.get_text().strip()   if pub_tag   else ""
            if title and link:
                items.append({"title": title, "link": link, "pub_date": pub})
        return items
    except Exception as e:
        log.warning(f"RSS fail [{url[:60]}]: {e}")
        return []

# ─── ARTICLE CONTENT FETCH ────────────────────────────────────────────────────

def fetch_article_text(url: str) -> str:
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        r = requests.get(url, headers=headers, timeout=FETCH_TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "nav", "header", "footer",
                          "aside", "form", "iframe", "noscript"]):
            tag.decompose()
        for selector in ["article", "main", "[role='main']", ".article-body",
                          ".post-content", ".entry-content", ".content"]:
            container = soup.select_one(selector)
            if container:
                text = container.get_text(separator="\n", strip=True)
                if len(text) > 200:
                    return text[:MAX_ARTICLE_CHARS]
        paragraphs = [p.get_text(strip=True) for p in soup.find_all("p")
                      if len(p.get_text(strip=True)) > 50]
        return "\n".join(paragraphs)[:MAX_ARTICLE_CHARS]
    except Exception as e:
        log.warning(f"Article fail [{url[:60]}]: {e}")
        return ""

# ─── OLLAMA SUMMARIZE ─────────────────────────────────────────────────────────

def ollama_summarize(title: str, content: str, category: str) -> str:
    if not content.strip():
        return f"[Contenu inaccessible] {title}"

    from atlas_ollama import ollama_call, get_fetch_timeout
    prompt = (
        f"Tu es un journaliste analytique. Résume cet article en 3 à 4 phrases précises en français.\n"
        f"Catégorie : {category}\n"
        f"Titre : {title}\n\n"
        f"Contenu :\n{content[:2000]}\n\n"
        f"Règles strictes :\n"
        f"- 3 à 4 phrases seulement\n"
        f"- Faits précis, chiffres si disponibles\n"
        f"- Ton neutre et factuel\n"
        f"- Pas de formules introductives comme 'L'article présente' ou 'Selon'\n"
        f"- Commence directement par les faits\n\n"
        f"Résumé :"
    )
    output = ollama_call(prompt, timeout=get_fetch_timeout(), caller="fetch")
    if not output:
        log.warning(f"Ollama timeout/vide: {title[:60]}")
        return f"[Timeout] {title}"
    return output

# ─── DAILY STORAGE ────────────────────────────────────────────────────────────

def get_today_file() -> str:
    return os.path.join(DATA_DIR, f"{datetime.now().strftime('%Y%m%d')}_articles.json")

def load_today_articles() -> list:
    f = get_today_file()
    if not os.path.exists(f):
        return []
    try:
        with open(f, "r", encoding="utf-8") as fp:
            return json.load(fp)
    except json.JSONDecodeError:
        import shutil
        corrupted = f + ".corrupted"
        shutil.copy(f, corrupted)
        log.warning(f"JSON corrompu détecté — sauvegardé : {corrupted}")
        return []

def save_today_articles(articles: list):
    target = get_today_file()
    tmp = target + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fp:
        json.dump(articles, fp, ensure_ascii=False, indent=2)
    os.replace(tmp, target)  # atomique — jamais de fichier corrompu

# ─── MAIN CYCLE ───────────────────────────────────────────────────────────────

def _process_item(item: dict, category: str,
                  seen: set, existing_hashes: set,
                  articles: list) -> bool:
    """Traite un article RSS : fetch + résumé + sauvegarde. Retourne True si ajouté."""
    h = article_hash(item["link"])
    if h in seen or h in existing_hashes:
        return False

    content = fetch_article_text(item["link"])
    log.info(f"  [{category[:4].upper()}] → {item['title'][:65]}...")
    summary = ollama_summarize(item["title"], content, category)

    try:
        domain = urlparse(item["link"]).netloc.replace("www.", "")
    except Exception:
        domain = "source inconnue"

    article = {
        "hash":      h,
        "timestamp": datetime.now().isoformat(),
        "category":  category,
        "title":     item["title"],
        "link":      item["link"],
        "source":    domain,
        "pub_date":  item.get("pub_date", ""),
        "summary":   summary,
    }
    articles.append(article)
    existing_hashes.add(h)
    seen.add(h)
    save_today_articles(articles)
    time.sleep(0.3)
    return True


def run_fetch_cycle():
    """
    Cycle de collecte en round-robin par catégorie.
    On prend 1 article nouveau de chaque catégorie à tour de rôle,
    puis on recommence — toutes les catégories sont alimentées en parallèle.
    """
    log.info("═" * 50)
    log.info("Début cycle de collecte (round-robin)")
    log.info("═" * 50)

    seen            = load_seen()
    articles        = load_today_articles()
    existing_hashes = {a["hash"] for a in articles}
    new_count       = 0

    # Phase 1 — Collecte tous les flux RSS de toutes les catégories
    # Structure : {category: [item1, item2, ...]} avec les nouveaux articles non vus
    log.info("Collecte des flux RSS...")
    queues = {}   # {category: [items à traiter]}
    for category, feeds in RSS_SOURCES.items():
        pending = []
        for feed_url in feeds:
            items = fetch_rss(feed_url)
            for item in items:
                h = article_hash(item["link"])
                if h not in seen and h not in existing_hashes:
                    pending.append((item, category))
        if pending:
            queues[category] = pending
            log.info(f"  {category:15} : {len(pending)} nouveaux articles à traiter")

    total_pending = sum(len(v) for v in queues.values())
    log.info(f"Total à traiter : {total_pending} articles")

    if not total_pending:
        log.info("Aucun nouvel article — cycle terminé")
        save_seen(seen)
        return 0

    # Phase 2 — Round-robin : 1 article par catégorie à tour de rôle
    # Toutes les catégories sont alimentées rapidement et équitablement
    cat_keys = list(queues.keys())
    while any(queues.values()):
        for cat in cat_keys:
            if not queues.get(cat):
                continue
            item, category = queues[cat].pop(0)
            added = _process_item(item, category, seen, existing_hashes, articles)
            if added:
                new_count += 1

    save_seen(seen)
    log.info(f"Cycle terminé : {new_count} nouveaux articles ({len(articles)} total aujourd'hui)")
    return new_count

if __name__ == "__main__":
    run_fetch_cycle()

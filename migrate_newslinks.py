#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
migrate_newslinks.py — Atlas News v2
Importe les anciens newslinks.txt dans le format articles JSON d'Atlas v2.
Les entrées auront le lien mais pas de résumé Ollama (titre = URL, summary vide).

Usage :
  python migrate_newslinks.py chemin/vers/newslinks.txt
  python migrate_newslinks.py chemin/vers/newslinks.txt --data chemin/vers/atlas/data
"""

import os
import sys
import json
import hashlib
import argparse
from datetime import datetime
from urllib.parse import urlparse

# ─── CONFIG ───────────────────────────────────────────────────────────────────

DEFAULT_DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "articles")

def article_hash(url: str) -> str:
    return hashlib.md5(url.strip().encode()).hexdigest()

def extract_domain(url: str) -> str:
    try:
        return urlparse(url).netloc.replace("www.", "")
    except Exception:
        return "source inconnue"

def guess_category(url: str) -> str:
    """Devine la catégorie depuis le domaine."""
    domain = url.lower()
    if any(x in domain for x in ["cointelegraph", "coindesk", "cryptopanic", "crypto"]):
        return "crypto"
    if any(x in domain for x in ["investing", "cnbc", "lesechos", "ft.com", "politico"]):
        return "economie"
    if any(x in domain for x in ["wired", "technologyreview", "futura"]):
        return "tech"
    if any(x in domain for x in ["lemonde", "liberation", "courrierinternational"]):
        return "france"
    if any(x in domain for x in ["guardian", "bbc", "aljazeera", "france24", "euronews"]):
        return "geopolitique"
    if any(x in domain for x in ["nytimes", "nbcnews"]):
        return "monde"
    return "monde"

def parse_timestamp(filename: str) -> str:
    """
    Extrait le timestamp ISO depuis le nom de fichier.
    Format attendu : news_YYYYMMDD_HHMMSS.jpg
    """
    try:
        # Retire le chemin et l'extension
        name = os.path.basename(filename).replace(".jpg", "").replace(".jpeg", "")
        parts = name.split("_")
        if len(parts) >= 3:
            date_part = parts[1]   # YYYYMMDD
            time_part = parts[2]   # HHMMSS
            dt = datetime(
                int(date_part[:4]),
                int(date_part[4:6]),
                int(date_part[6:8]),
                int(time_part[:2]),
                int(time_part[2:4]),
                int(time_part[4:6]),
            )
            return dt.isoformat()
    except Exception:
        pass
    return datetime.now().isoformat()

def parse_day(filename: str) -> str:
    """Extrait YYYYMMDD depuis le nom de fichier."""
    try:
        name = os.path.basename(filename)
        parts = name.split("_")
        if len(parts) >= 2:
            return parts[1]  # YYYYMMDD
    except Exception:
        pass
    return datetime.now().strftime("%Y%m%d")

# ─── MAIN ─────────────────────────────────────────────────────────────────────

def migrate(newslinks_file: str, data_dir: str):
    if not os.path.exists(newslinks_file):
        print(f"Erreur : fichier non trouvé → {newslinks_file}")
        sys.exit(1)

    os.makedirs(data_dir, exist_ok=True)

    # Lecture du fichier
    with open(newslinks_file, "r", encoding="utf-8") as f:
        lines = [l.strip() for l in f if l.strip()]

    print(f"{len(lines)} lignes trouvées dans {os.path.basename(newslinks_file)}")

    # Parse toutes les lignes
    entries_by_day = {}  # {YYYYMMDD: [article, ...]}
    skipped = 0

    for line in lines:
        parts = line.split(" | ", 1)
        if len(parts) != 2:
            skipped += 1
            continue

        filename = parts[0].strip()
        url      = parts[1].strip()

        if not url.startswith("http"):
            skipped += 1
            continue

        day       = parse_day(filename)
        timestamp = parse_timestamp(filename)
        h         = article_hash(url)
        domain    = extract_domain(url)
        category  = guess_category(url)

        article = {
            "hash":      h,
            "timestamp": timestamp,
            "category":  category,
            "title":     url,          # Pas de titre fetché — on met l'URL
            "link":      url,
            "source":    domain,
            "pub_date":  "",
            "summary":   "",           # Pas de résumé
            "migrated":  True,
        }

        entries_by_day.setdefault(day, []).append(article)

    print(f"{skipped} lignes ignorées (format invalide)")
    print(f"{sum(len(v) for v in entries_by_day.values())} entrées valides sur {len(entries_by_day)} jours\n")

    # Merge avec les JSON existants (sans écraser les résumés déjà présents)
    total_added = 0
    total_skipped_dup = 0

    for day, new_articles in sorted(entries_by_day.items()):
        json_file = os.path.join(data_dir, f"{day}_articles.json")

        # Charge le JSON existant si présent
        existing = []
        if os.path.exists(json_file):
            with open(json_file, "r", encoding="utf-8") as f:
                existing = json.load(f)

        existing_hashes = {a["hash"] for a in existing}

        added = 0
        for article in new_articles:
            if article["hash"] in existing_hashes:
                total_skipped_dup += 1
                continue
            existing.append(article)
            existing_hashes.add(article["hash"])
            added += 1
            total_added += 1

        # Trie par timestamp
        existing.sort(key=lambda a: a.get("timestamp", ""))

        with open(json_file, "w", encoding="utf-8") as f:
            json.dump(existing, f, ensure_ascii=False, indent=2)

        print(f"  {day} → +{added:3d} liens  ({len(existing):3d} total)")

    print(f"\n✓ Migration terminée")
    print(f"  {total_added} liens ajoutés")
    print(f"  {total_skipped_dup} doublons ignorés")
    print(f"\nLance maintenant : python atlas.py --build")
    print(f"puis : python atlas.py --web")
    print(f"→ http://localhost:5055/")

# ─── ENTRY POINT ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Migre newslinks.txt vers le format Atlas News v2"
    )
    parser.add_argument(
        "newslinks",
        help="Chemin vers newslinks.txt"
    )
    parser.add_argument(
        "--data",
        default=DEFAULT_DATA_DIR,
        help=f"Dossier data/articles (défaut : {DEFAULT_DATA_DIR})"
    )
    args = parser.parse_args()
    migrate(args.newslinks, args.data)

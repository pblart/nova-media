#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas.py — Atlas News v2 — Scheduler principal
Orchestre : collecte RSS (toutes les heures) + rapport (23h) + site web (en continu)

Usage :
  python atlas.py               — lance le scheduler complet
  python atlas.py --fetch       — un cycle de collecte immédiat
  python atlas.py --report      — génère le rapport aujourd'hui
  python atlas.py --report 20260307  — génère le rapport d'un jour précis
  python atlas.py --web         — lance le serveur web
  python atlas.py --build       — génère le site statique
  python atlas.py --migrate     — importe les anciens résumés .txt
"""

import sys
import os
import time
import logging
import threading
import argparse
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ─── LOGGING ──────────────────────────────────────────────────────────────────

LOG_DIR = os.path.join(BASE_DIR, "data", "logs")
os.makedirs(LOG_DIR, exist_ok=True)

from atlas_log import get_logger, setup_logging
setup_logging()
log = get_logger("atlas")

# ─── IMPORT MODULES ───────────────────────────────────────────────────────────

sys.path.insert(0, BASE_DIR)
from atlas_fetch  import run_fetch_cycle
from atlas_report import generate_daily_report
from atlas_web    import generate_static_site, generate_full_site, run_server
from atlas_posts    import generate_posts
from atlas_editions import generate_edition, EDITIONS, detect_current_edition

# ─── SCHEDULER ────────────────────────────────────────────────────────────────

# Heures de collecte RSS (toutes les heures entre 6h et minuit)
FETCH_HOURS  = list(range(6, 24))   # 6h → 23h, minutes 00
REPORT_HOUR  = 23                    # Génération rapport : 23h00
REPORT_MIN   = 0
BUILD_HOUR   = 23                    # Rebuild site : 23h30
BUILD_MIN    = 30
POST_HOURS   = [7, 9, 11, 13, 15, 17, 19, 21]  # Créneaux posts sociaux
# Éditions : (heure, edition_name)
EDITION_SCHEDULE = [(7, "matin"), (13, "midi"), (20, "soir")]

last_fetch_hour  = -1
last_report_day  = ""
last_build_day   = ""
last_post_hour   = -1
last_edition_day = {}

def scheduler_loop():
    global last_fetch_hour, last_report_day, last_build_day, last_post_hour, last_edition_day

    log.info("╔══════════════════════════════════════╗")
    log.info("║      ATLAS NEWS v2 — Démarrage       ║")
    log.info("╠══════════════════════════════════════╣")
    log.info(f"║  Collecte RSS : toutes les heures    ║")
    log.info(f"║  Rapport      : {REPORT_HOUR:02d}h{REPORT_MIN:02d}               ║")
    log.info(f"║  Rebuild site : {BUILD_HOUR:02d}h{BUILD_MIN:02d}               ║")
    log.info("╚══════════════════════════════════════╝")

    # Collecte immédiate au démarrage
    log.info("Collecte initiale au démarrage...")
    try:
        run_fetch_cycle()
        generate_static_site()
    except Exception as e:
        log.error(f"Erreur collecte initiale : {e}")

    while True:
        now = datetime.now()
        h, m = now.hour, now.minute
        today = now.strftime("%Y%m%d")

        # ── Collecte RSS (toutes les heures pile, entre 6h et 23h) ──────────
        if h in FETCH_HOURS and m < 2 and h != last_fetch_hour:
            last_fetch_hour = h
            log.info(f"[FETCH] Cycle horaire {h:02d}h00")
            try:
                new_count = run_fetch_cycle()
                if new_count > 0:
                    generate_static_site()
                    log.info(f"[WEB] Site régénéré ({new_count} nouveaux articles)")
            except Exception as e:
                log.error(f"Erreur cycle fetch : {e}")

        # ── Rapport quotidien (23h00) ────────────────────────────────────────
        if h == REPORT_HOUR and m >= REPORT_MIN and m < REPORT_MIN + 5 and last_report_day != today:
            last_report_day = today
            log.info(f"[REPORT] Génération rapport du {today}")
            try:
                out = generate_daily_report(today)
                if out:
                    log.info(f"[REPORT] Rapport généré : {out}")
            except Exception as e:
                log.error(f"Erreur rapport : {e}")

        # ── Rebuild site après rapport (23h30) ───────────────────────────────
        if h == BUILD_HOUR and m >= BUILD_MIN and m < BUILD_MIN + 5 and last_build_day != today:
            last_build_day = today
            log.info("[WEB] Rebuild site post-rapport")
            try:
                generate_static_site()
            except Exception as e:
                log.error(f"Erreur rebuild : {e}")

        # ── Posts réseaux sociaux (toutes les 2h) ────────────────────────────
        if h in POST_HOURS and m < 3 and h != last_post_hour:
            last_post_hour = h
            log.info(f"[POSTS] Génération posts {h:02d}h00")
            try:
                generate_posts()
            except Exception as e:
                log.error(f"Erreur posts : {e}")

        # ── Éditions Matin / Midi / Soir ─────────────────────────────────────
        for ed_hour, ed_name in EDITION_SCHEDULE:
            key = f"{today}_{ed_name}"
            if h == ed_hour and m < 5 and key not in last_edition_day:
                last_edition_day[key] = True
                log.info(f"[EDITION] Génération édition {ed_name}")
                try:
                    out = generate_edition(ed_name, today)
                    if out:
                        generate_static_site()
                        log.info(f"[EDITION] {ed_name} générée : {out}")
                except Exception as e:
                    log.error(f"Erreur édition {ed_name} : {e}")

        time.sleep(60)

# ─── MIGRATION ANCIENS RÉSUMÉS ────────────────────────────────────────────────

def migrate_old_resumes(old_dir: str):
    """
    Importe les anciens fichiers YYYYMMDD_matin/midi/soir.txt
    et crée des entrées dans le nouveau format JSON.
    """
    import json
    from pathlib import Path

    articles_dir = os.path.join(BASE_DIR, "data", "articles")
    os.makedirs(articles_dir, exist_ok=True)

    files = list(Path(old_dir).glob("????????_*.txt"))
    if not files:
        log.warning(f"Aucun fichier .txt trouvé dans {old_dir}")
        return

    log.info(f"Migration : {len(files)} fichiers trouvés")
    days_done = set()

    for f in sorted(files):
        name = f.stem  # ex: 20260307_matin
        parts = name.split("_")
        if len(parts) < 2:
            continue
        day  = parts[0]
        period = parts[1]  # matin, midi, soir, global

        if period == "global":
            # Sauvegarde le rapport global comme rapport markdown
            reports_dir = os.path.join(BASE_DIR, "data", "reports")
            os.makedirs(reports_dir, exist_ok=True)
            out_report = os.path.join(reports_dir, f"{day}_report.md")
            if not os.path.exists(out_report):
                content = f.read_text(encoding="utf-8")
                with open(out_report, "w", encoding="utf-8") as fp:
                    fp.write(f"# {day}\n\n{content}")
                log.info(f"  Rapport migré : {day}")
            continue

        if day in days_done:
            continue

        # Crée un article synthétique par période pour ce jour
        out_articles = os.path.join(articles_dir, f"{day}_articles.json")
        existing = []
        if os.path.exists(out_articles):
            with open(out_articles, "r", encoding="utf-8") as fp:
                existing = json.load(fp)

        content = f.read_text(encoding="utf-8").strip()
        if content:
            article = {
                "hash":      f"migrated_{day}_{period}",
                "timestamp": f"{day[:4]}-{day[4:6]}-{day[6:8]}T12:00:00",
                "category":  "monde",
                "title":     f"Résumé {period} du {day}",
                "link":      "",
                "source":    "archive",
                "pub_date":  "",
                "summary":   content[:500],
                "migrated":  True,
            }
            existing.append(article)
            with open(out_articles, "w", encoding="utf-8") as fp:
                json.dump(existing, fp, ensure_ascii=False, indent=2)

    days_done.add(day)
    log.info(f"Migration terminée. Rebuild du site...")
    generate_static_site()

# ─── ENTRY POINT ──────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(description="Atlas News v2 — Scheduler")
    parser.add_argument("--fetch",   action="store_true", help="Cycle de collecte immédiat")
    parser.add_argument("--report",  nargs="?", const="today", metavar="YYYYMMDD",
                        help="Génère le rapport (today ou date précise)")
    parser.add_argument("--web",     action="store_true", help="Lance le serveur web")
    parser.add_argument("--build",   action="store_true", help="Génère le site statique")
    parser.add_argument("--migrate", metavar="DIR", help="Migre les anciens résumés .txt")
    parser.add_argument("--edition", nargs="?", const="auto",
                        metavar="matin|midi|soir|auto",
                        help="Génère une édition (matin, midi, soir, ou auto selon l'heure)")
    parser.add_argument("--posts",   nargs="?", const="today", metavar="YYYYMMDD",
                        help="Génère les posts réseaux sociaux (today ou date précise)")
    parser.add_argument("--port",    type=int, default=5055, help="Port serveur web (défaut: 5055)")
    args = parser.parse_args()

    if args.fetch:
        print("\n[FETCH] Cycle de collecte RSS...")
        run_fetch_cycle()
        generate_static_site()

    elif args.report is not None:
        day = None if args.report == "today" else args.report
        print(f"\n[REPORT] Génération rapport pour : {day or 'aujourd\'hui'}...")
        out = generate_daily_report(day)
        if out:
            generate_static_site()
            print(f"\nRapport généré : {out}")

    elif args.build:
        print("\n[BUILD] Génération site statique complet...")
        generate_full_site()

    elif args.migrate:
        print(f"\n[MIGRATE] Import depuis : {args.migrate}")
        migrate_old_resumes(args.migrate)

    elif args.edition is not None:
        ed = args.edition if args.edition else "auto"
        print(f"\n[EDITION] Génération édition : {ed}...")
        out = generate_edition(ed)
        if out:
            generate_static_site()

    elif args.posts is not None:
        day = None if args.posts == "today" else args.posts
        print(f"\n[POSTS] Génération posts pour : {day or 'aujourd\'hui'}...")
        generate_posts(day)

    elif args.web:
        # Serveur web seul (sans scheduler)
        run_server(port=args.port)

    else:
        # Mode complet : scheduler + serveur web en parallèle
        web_thread = threading.Thread(
            target=run_server,
            kwargs={"port": args.port},
            daemon=True,
        )
        web_thread.start()
        log.info(f"Serveur web démarré → http://localhost:{args.port}/")
        scheduler_loop()

if __name__ == "__main__":
    main()

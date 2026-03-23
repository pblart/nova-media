#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_report.py — Atlas News v2
Génère le grand rapport narratif quotidien à partir des articles accumulés.
Lance vers 23h par le scheduler, ou manuellement.
"""

import os
import json
import re
import subprocess
import logging
from datetime import datetime, date

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
ARTICLES_DIR = os.path.join(BASE_DIR, "data", "articles")
REPORTS_DIR  = os.path.join(BASE_DIR, "data", "reports")
LOG_DIR      = os.path.join(BASE_DIR, "data", "logs")

OLLAMA_MODEL = "mistral-small:22b"

CATEGORY_LABELS = {
    "geopolitique":  "Géopolitique",
    "economie":      "Économie",
    "crypto":        "Crypto",
    "tech":          "Tech & IA",
    "france":        "France",
    "monde":         "Monde",
    "science":       "Science & Santé",
    "environnement": "Environnement",
    "societe":       "Société & Droits",
    "culture":       "Culture & Arts",
    "sport":         "Sport",
}

# ─── LOGGING ──────────────────────────────────────────────────────────────────

os.makedirs(REPORTS_DIR, exist_ok=True)
os.makedirs(LOG_DIR, exist_ok=True)

from atlas_log import get_logger
log = get_logger("atlas_report")

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def clean_ansi(text: str) -> str:
    text = re.sub(r'\x1b\[[0-9;]*[mGKHF]', '', text)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text.strip()

def load_articles(day: str = None) -> list:
    """Charge les articles du jour (YYYYMMDD). Par défaut : aujourd'hui."""
    if day is None:
        day = datetime.now().strftime("%Y%m%d")
    f = os.path.join(ARTICLES_DIR, f"{day}_articles.json")
    if not os.path.exists(f):
        return []
    with open(f, "r", encoding="utf-8") as fp:
        return json.load(fp)

def build_context(articles: list) -> dict:
    """Groupe les résumés par catégorie et prépare les stats."""
    by_cat = {}
    for a in articles:
        cat = a.get("category", "monde")
        by_cat.setdefault(cat, []).append(a)
    return by_cat

def format_date_fr(day: str) -> str:
    """Formate YYYYMMDD en 'dimanche 22 mars 2026'."""
    months = ["janvier","février","mars","avril","mai","juin",
              "juillet","août","septembre","octobre","novembre","décembre"]
    days_fr = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
    d = date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    return f"{days_fr[d.weekday()]} {d.day} {months[d.month-1]} {d.year}"

# ─── OLLAMA REPORT ────────────────────────────────────────────────────────────

def ollama_generate(prompt: str, timeout: int = 600) -> str:
    from atlas_ollama import ollama_call, get_model
    return ollama_call(prompt, model=get_model(), timeout=timeout, caller="report")

def generate_section(category: str, articles: list, date_fr: str) -> str:
    """Génère un paragraphe narratif pour une catégorie."""
    label = CATEGORY_LABELS.get(category, category)
    summaries = "\n".join(
        f"- [{a['source']}] {a['title']} : {a['summary']}"
        for a in articles[:12]  # Max 12 articles par catégorie
    )

    prompt = (
        f"Tu es un journaliste analytique de haut niveau. "
        f"Voici les faits marquants du jour ({date_fr}) dans la catégorie '{label}'.\n\n"
        f"{summaries}\n\n"
        f"Rédige un paragraphe narratif dense de 150 à 250 mots qui :\n"
        f"- Synthétise les événements les plus significatifs\n"
        f"- Etablit des liens entre les faits quand c'est pertinent\n"
        f"- Utilise un style journalistique littéraire, fluide, sans bullet points\n"
        f"- Évite les répétitions et les formules creuses\n"
        f"- N'utilise pas la première personne\n"
        f"- Commence directement par les faits, sans titre ni introduction\n\n"
        f"Paragraphe :"
    )
    return ollama_generate(prompt, timeout=180)

def generate_intro(date_fr: str, all_summaries: str, article_count: int) -> str:
    """Génère l'introduction narrative du rapport."""
    prompt = (
        f"Tu es un grand reporter. Tu dois écrire l'introduction du rapport mondial du {date_fr}.\n\n"
        f"Aperçu des événements du jour ({article_count} articles traités) :\n"
        f"{all_summaries[:3000]}\n\n"
        f"Rédige une introduction de 200 à 300 mots qui :\n"
        f"- Capte immédiatement l'attention par une image ou un fait fort\n"
        f"- Donne le ton général de la journée (tension, calme, tournant historique, etc.)\n"
        f"- Annonce les grandes lignes sans tout révéler\n"
        f"- A le style d'un chapitre d'ouverture d'un roman journalistique\n"
        f"- N'utilise pas la première personne\n"
        f"- Commence par une phrase d'accroche puissante\n\n"
        f"Introduction :"
    )
    return ollama_generate(prompt, timeout=180)

def generate_conclusion(date_fr: str, section_texts: dict) -> str:
    """Génère la conclusion analytique du rapport."""
    synthesis = "\n".join(
        f"[{CATEGORY_LABELS.get(cat, cat)}] {text[:300]}..."
        for cat, text in section_texts.items()
        if text
    )

    prompt = (
        f"Tu es un éditorialiste international. Voici les grandes lignes du {date_fr}.\n\n"
        f"{synthesis[:4000]}\n\n"
        f"Rédige une conclusion analytique de 250 à 350 mots qui :\n"
        f"- Identifie les tendances profondes de la journée\n"
        f"- Fait des liens entre les différents domaines (économie, géopolitique, tech, etc.)\n"
        f"- Propose une lecture du monde actuel sans idéologie dominante\n"
        f"- Se termine par une question ouverte ou une perspective\n"
        f"- Utilise un ton intellectuel mais accessible\n"
        f"- N'utilise pas la première personne\n"
        f"- Ne dit pas 'en conclusion' ou 'pour conclure'\n\n"
        f"Conclusion :"
    )
    return ollama_generate(prompt, timeout=180)

# ─── REPORT ASSEMBLY ─────────────────────────────────────────────────────────

def generate_daily_report(day: str = None) -> str:
    """Génère et sauvegarde le rapport complet du jour. Retourne le chemin du fichier."""
    if day is None:
        day = datetime.now().strftime("%Y%m%d")

    log.info(f"Génération rapport pour le {day}")
    articles = load_articles(day)
    if not articles:
        log.error(f"Aucun article trouvé pour {day}")
        return ""

    date_fr = format_date_fr(day)
    by_cat  = build_context(articles)

    log.info(f"{len(articles)} articles dans {len(by_cat)} catégories")

    # Résumés globaux pour l'intro
    all_summaries = "\n".join(
        f"- {a['title']} : {a['summary'][:100]}"
        for a in articles[:40]
    )

    # 1. Introduction
    log.info("Génération introduction...")
    intro = generate_intro(date_fr, all_summaries, len(articles))

    # 2. Sections par catégorie (ordre d'importance)
    category_order = ["geopolitique", "economie", "france", "monde", "crypto", "tech", "science", "environnement", "societe", "culture", "sport"]
    sections = {}
    for cat in category_order:
        if cat in by_cat and by_cat[cat]:
            log.info(f"Génération section : {cat} ({len(by_cat[cat])} articles)...")
            sections[cat] = generate_section(cat, by_cat[cat], date_fr)

    # 3. Conclusion
    log.info("Génération conclusion...")
    conclusion = generate_conclusion(date_fr, sections)

    # ─── ASSEMBLY ─────────────────────────────────────────────────────────────

    report_lines = [
        f"# {date_fr.upper()}",
        f"*Rapport Atlas News — {len(articles)} articles traités*",
        "",
        "---",
        "",
        intro,
        "",
    ]

    for cat in category_order:
        if cat in sections and sections[cat]:
            label = CATEGORY_LABELS.get(cat, cat)
            report_lines += [
                f"## {label}",
                "",
                sections[cat],
                "",
            ]

    report_lines += [
        "---",
        "",
        "## Lecture du monde",
        "",
        conclusion,
        "",
        "---",
        "",
        f"*Atlas News v2 — généré le {datetime.now().strftime('%d/%m/%Y à %H:%M')}*",
        f"*Modèle : {OLLAMA_MODEL} — Sources : {len(set(a['source'] for a in articles))} médias*",
    ]

    report_text = "\n".join(report_lines)

    # Sauvegarde
    out_file = os.path.join(REPORTS_DIR, f"{day}_report.md")
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(report_text)

    log.info(f"Rapport sauvegardé : {out_file}")
    log.info(f"Taille : {len(report_text)} caractères")
    return out_file

# ─── ENTRY POINT ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    day_arg = sys.argv[1] if len(sys.argv) > 1 else None
    out = generate_daily_report(day_arg)
    if out:
        print(f"\nRapport généré : {out}")
    else:
        print("\nEchec de la génération du rapport.")

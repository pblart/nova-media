#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_editions.py — Atlas News v2
Génère les éditions Matin / Midi / Soir à partir des articles de la fenêtre de temps.
Style journalistique narratif, 800-1000 mots.
Archivées dans data/editions/YYYYMMDD_matin.md etc.

Usage :
  python atlas.py --edition matin   — génère l'édition matin maintenant
  python atlas.py --edition midi
  python atlas.py --edition soir
  python atlas.py --edition auto    — détecte l'édition selon l'heure
"""

import os
import json
import re
import subprocess
from datetime import datetime, date, timedelta

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BASE_DIR      = os.path.dirname(os.path.abspath(__file__))
ARTICLES_DIR  = os.path.join(BASE_DIR, "data", "articles")
EDITIONS_DIR  = os.path.join(BASE_DIR, "data", "editions")
LOG_DIR       = os.path.join(BASE_DIR, "data", "logs")

def get_model() -> str:
    """Lit le modèle depuis data/atlas_config.json ou retourne le défaut."""
    cfg_file = os.path.join(BASE_DIR, "data", "atlas_config.json")
    try:
        with open(cfg_file, "r", encoding="utf-8") as f:
            return json.load(f).get("ollama_model", "mistral:7b")
    except Exception:
        return "mistral:7b"

def get_edition_timeout() -> int:
    """Lit le timeout depuis la config."""
    cfg_file = os.path.join(BASE_DIR, "data", "atlas_config.json")
    try:
        with open(cfg_file, "r", encoding="utf-8") as f:
            return int(json.load(f).get("edition_timeout", 900))
    except Exception:
        return 900

# Définition des éditions : nom, heure de début, heure de fin, fenêtre articles
EDITIONS = {
    "matin": {
        "label":      "Édition du Matin",
        "emoji":      "🌅",
        "hour_start": 5,    # articles à partir de 05h
        "hour_end":   13,   # jusqu'à 13h
        "gen_hour":   7,    # génération à 07h
        "words":      900,  # longueur cible
        "tone":       (
            "Ton journalistique matinal — factuel, énergique, donne envie de commencer "
            "la journée informé. Va à l'essentiel. Pas de longueurs."
        ),
    },
    "midi": {
        "label":      "Édition de Midi",
        "emoji":      "☀️",
        "hour_start": 7,
        "hour_end":   14,
        "gen_hour":   13,
        "words":      900,
        "tone":       (
            "Ton journalistique de milieu de journée — synthétise les développements "
            "du matin, met en perspective. Lecteur pressé qui mange en lisant."
        ),
    },
    "soir": {
        "label":      "Édition du Soir",
        "emoji":      "🌙",
        "hour_start": 13,
        "hour_end":   21,
        "gen_hour":   20,
        "words":      1000,
        "tone":       (
            "Ton journalistique du soir — plus analytique, prend du recul sur la journée, "
            "identifie les tendances. Lecteur qui se pose après sa journée."
        ),
    },
}

os.makedirs(EDITIONS_DIR, exist_ok=True)

# ─── HELPERS ──────────────────────────────────────────────────────────────────

def clean_ansi(text: str) -> str:
    text = re.sub(r'\x1b\[[0-9;]*[mGKHF]', '', text)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text.strip()

def ollama_generate(prompt: str, timeout: int = 360, model: str = None) -> str:
    from atlas_ollama import ollama_call
    if model is None:
        model = get_model()
    return ollama_call(prompt, model=model, timeout=timeout, caller="editions")

def format_date_fr(day: str) -> str:
    months = ["janvier","février","mars","avril","mai","juin",
              "juillet","août","septembre","octobre","novembre","décembre"]
    days_fr = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
    d = date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    return f"{days_fr[d.weekday()]} {d.day} {months[d.month-1]} {d.year}"

def detect_current_edition() -> str:
    """Détecte quelle édition générer selon l'heure actuelle."""
    h = datetime.now().hour
    if h < 13:
        return "matin"
    elif h < 20:
        return "midi"
    else:
        return "soir"

# ─── COLLECTE DES ARTICLES DE LA FENÊTRE ─────────────────────────────────────

def get_articles_for_edition(edition_name: str, day: str = None) -> list:
    """
    Retourne les articles de la fenêtre de temps de l'édition.
    Pour l'édition matin du 23 mars : articles entre 05h et 13h du 23 mars.
    """
    if day is None:
        day = datetime.now().strftime("%Y%m%d")

    cfg = EDITIONS[edition_name]
    ref_date = date(int(day[:4]), int(day[4:6]), int(day[6:8]))

    # Fenêtre de temps
    since = datetime(ref_date.year, ref_date.month, ref_date.day,
                     cfg["hour_start"], 0, 0)
    until = datetime(ref_date.year, ref_date.month, ref_date.day,
                     cfg["hour_end"], 0, 0)

    # Charge le jour + la veille (pour l'édition matin qui peut déborder)
    yesterday = (ref_date - timedelta(days=1)).strftime("%Y%m%d")
    all_articles = []
    for d in [yesterday, day]:
        f = os.path.join(ARTICLES_DIR, f"{d}_articles.json")
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    all_articles.extend(json.load(fp))
            except Exception:
                pass

    # Filtre par fenêtre + qualité
    valid = []
    for a in all_articles:
        if a.get("migrated"):
            continue
        if not a.get("summary") or a["summary"].startswith("["):
            continue
        ts_str = a.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts_str)
            if since <= ts <= until:
                valid.append(a)
        except Exception:
            continue

    # Trie par timestamp
    valid.sort(key=lambda a: a.get("timestamp", ""))
    return valid

# ─── GÉNÉRATION DE L'ÉDITION ──────────────────────────────────────────────────

def generate_edition_text(edition_name: str, articles: list, day: str) -> str:
    """
    Demande à Ollama de rédiger l'édition dans le style journalistique approprié.
    """
    cfg      = EDITIONS[edition_name]
    date_fr  = format_date_fr(day)
    label    = cfg["label"]
    tone     = cfg["tone"]
    words    = cfg["words"]

    # Prépare le contexte — résumés groupés par catégorie
    by_cat = {}
    for a in articles:
        cat = a.get("category", "monde")
        by_cat.setdefault(cat, []).append(a)

    cat_order = ["geopolitique", "france", "economie", "monde",
                 "crypto", "tech", "science", "environnement", "societe", "culture", "sport"]

    from atlas_log import get_logger
    log = get_logger("atlas_editions")

    context_parts = []
    for cat in cat_order:
        arts = by_cat.get(cat, [])
        if not arts:
            continue
        cat_label = {
            "geopolitique": "GÉOPOLITIQUE", "france": "FRANCE",
            "economie": "ÉCONOMIE", "monde": "MONDE", "crypto": "CRYPTO",
            "tech": "TECH", "science": "SCIENCE", "environnement": "ENVIRONNEMENT",
            "societe": "SOCIÉTÉ", "culture": "CULTURE", "sport": "SPORT",
        }.get(cat, cat.upper())

        # Max 4 articles par catégorie, résumés courts
        summaries = []
        for a in arts[:4]:
            src  = a.get("source", "")
            summ = a.get("summary", "")[:150]
            summaries.append(f"  · [{src}] {summ}")

        context_parts.append(
            f"[{cat_label} — {len(arts)} articles]\n" + "\n".join(summaries)
        )

    # Max 8 catégories dans le contexte
    context = "\n\n".join(context_parts[:8])

    if not context:
        return ""

    # Compte les sources et sujets
    sources = list({a.get("source","") for a in articles if a.get("source")})[:8]
    nb_articles = len(articles)

    prompt = (
        f"Tu es grand reporter. Rédige la {label} du {date_fr}.\n\n"
        f"Sources consultées ({nb_articles} articles) : {', '.join(sources)}\n\n"
        f"FAITS DU JOUR :\n{context}\n\n"
        f"CONSIGNES :\n"
        f"- {tone}\n"
        f"- Environ {words} mots\n"
        f"- Commence par un TITRE accrocheur qui résume le fil rouge de cette édition\n"
        f"- Structure : 1 paragraphe d'ouverture fort → développements par ordre d'importance "
        f"→ 1 paragraphe de clôture avec perspective\n"
        f"- Utilise des transitions naturelles entre les sujets\n"
        f"- Cite les sources entre parenthèses (France24, Reuters, etc.)\n"
        f"- Pas de bullet points, pas de sous-titres — texte continu fluide\n"
        f"- Ne commence pas par 'Dans cette édition' ou 'Bienvenue'\n"
        f"- N'utilise pas la première personne\n\n"
        f"Commence directement par le TITRE en majuscules, puis le texte :"
    )

    model   = get_model()
    timeout = get_edition_timeout()
    log.info(f"Prompt {edition_name} : {len(prompt)} chars · modèle={model} · timeout={timeout}s")
    return ollama_generate(prompt, timeout=timeout, model=model)

# ─── SAUVEGARDE ───────────────────────────────────────────────────────────────

def save_edition(edition_name: str, text: str, day: str,
                 article_count: int) -> str:
    """Sauvegarde l'édition en Markdown."""
    cfg     = EDITIONS[edition_name]
    date_fr = format_date_fr(day)
    now_str = datetime.now().strftime("%H:%M")

    header = (
        f"# {cfg['emoji']} {cfg['label']} — {date_fr}\n\n"
        f"*{article_count} articles analysés · généré à {now_str} · {OLLAMA_MODEL}*\n\n"
        f"---\n\n"
    )

    footer = (
        f"\n\n---\n\n"
        f"*Atlas News — {cfg['label']} du {date_fr}*\n"
    )

    full_text = header + text + footer

    out = os.path.join(EDITIONS_DIR, f"{day}_{edition_name}.md")
    with open(out, "w", encoding="utf-8") as f:
        f.write(full_text)

    return out

# ─── ENTRY POINT ─────────────────────────────────────────────────────────────

def generate_edition(edition_name: str = "auto", day: str = None) -> str:
    """
    Génère une édition. Retourne le chemin du fichier Markdown.
    edition_name : 'matin', 'midi', 'soir', ou 'auto' (détecte selon l'heure)
    """
    from atlas_log import get_logger
    log = get_logger("atlas_editions")

    if edition_name == "auto":
        edition_name = detect_current_edition()

    if edition_name not in EDITIONS:
        log.error(f"Édition inconnue : {edition_name}")
        return ""

    if day is None:
        day = datetime.now().strftime("%Y%m%d")

    cfg     = EDITIONS[edition_name]
    date_fr = format_date_fr(day)
    log.info(f"Génération {cfg['label']} — {date_fr}")

    # Collecte les articles de la fenêtre
    articles = get_articles_for_edition(edition_name, day)
    log.info(f"{len(articles)} articles dans la fenêtre "
             f"{cfg['hour_start']}h-{cfg['hour_end']}h")

    if not articles:
        log.warning(f"Aucun article pour l'édition {edition_name} — "
                    f"fenêtre {cfg['hour_start']}h-{cfg['hour_end']}h vide")
        # Édition vide placeholder
        placeholder = (
            f"*Aucun article disponible pour cette édition. "
            f"La collecte est en cours...*"
        )
        return save_edition(edition_name, placeholder, day, 0)

    # Génère le texte
    log.info(f"Ollama rédige {cfg['label']}...")
    text = generate_edition_text(edition_name, articles, day)

    if not text:
        log.error("Ollama n'a pas produit de texte")
        return ""

    # Sauvegarde
    out = save_edition(edition_name, text, day, len(articles))

    log.info(f"Édition sauvegardée : {out}")
    log.info(f"Taille : {len(text)} caractères")

    # Affiche un aperçu
    lines = text.split("\n")
    preview = "\n".join(lines[:6])
    print(f"\n{'═'*60}")
    print(f"  {cfg['emoji']} {cfg['label'].upper()} — {date_fr}")
    print(f"  {len(articles)} articles · {len(text)} caractères")
    print(f"{'─'*60}")
    print(preview)
    print(f"  ...")
    print(f"{'═'*60}")
    print(f"  Sauvegardé : {out}\n")

    return out


if __name__ == "__main__":
    import sys
    edition_arg = sys.argv[1] if len(sys.argv) > 1 else "auto"
    day_arg     = sys.argv[2] if len(sys.argv) > 2 else None
    generate_edition(edition_arg, day_arg)

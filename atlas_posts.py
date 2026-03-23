#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_posts.py — Atlas News v2
Génère des posts réseaux sociaux toutes les 2h.
Détecte les breaking news par fréquence de mention multi-sources,
Ollama rédige 3-4 posts prêts à copier-coller.

Usage :
  python atlas.py --posts          — génère les posts maintenant
  python atlas.py --posts 20260322_1100  — posts d'un créneau précis
"""

import os
import json
import re
import subprocess
from collections import defaultdict
from datetime import datetime, date, timedelta

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
ARTICLES_DIR = os.path.join(BASE_DIR, "data", "articles")
POSTS_DIR    = os.path.join(BASE_DIR, "data", "posts")

OLLAMA_MODEL  = "mistral-small:22b"
NB_POSTS      = 4    # posts générés par cycle
WINDOW_HOURS  = 2    # fenêtre d'analyse en heures
POST_MAX_X    = 280  # X/Twitter
POST_MAX_LONG = 500  # Bluesky / Mastodon

# Heures de génération automatique (intégré au scheduler)
POST_HOURS = [7, 9, 11, 13, 15, 17, 19, 21]

CATEGORY_LABELS = {
    "geopolitique":  "GÉOPOLITIQUE",
    "economie":      "ÉCONOMIE",
    "crypto":        "CRYPTO",
    "tech":          "TECH",
    "france":        "FRANCE",
    "monde":         "MONDE",
    "science":       "SCIENCE",
    "environnement": "CLIMAT",
    "societe":       "SOCIÉTÉ",
    "culture":       "CULTURE",
    "sport":         "SPORT",
}

CATEGORY_EMOJIS = {
    "geopolitique":  "🌍",
    "economie":      "📈",
    "crypto":        "₿",
    "tech":          "⚡",
    "france":        "🗼",
    "monde":         "🌐",
    "science":       "🔬",
    "environnement": "🌿",
    "societe":       "✊",
    "culture":       "🎭",
    "sport":         "⚽",
}

# ─── HELPERS ──────────────────────────────────────────────────────────────────

os.makedirs(POSTS_DIR, exist_ok=True)

def clean_ansi(text: str) -> str:
    text = re.sub(r'\x1b\[[0-9;]*[mGKHF]', '', text)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text.strip()

def ollama_generate(prompt: str, timeout: int = 240) -> str:
    from atlas_ollama import ollama_call
    return ollama_call(prompt, timeout=timeout, caller="posts")

def format_date_fr(day: str) -> str:
    months = ["janvier","février","mars","avril","mai","juin",
              "juillet","août","septembre","octobre","novembre","décembre"]
    d = date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    return f"{d.day} {months[d.month-1]} {d.year}"

def load_articles(day: str) -> list:
    f = os.path.join(ARTICLES_DIR, f"{day}_articles.json")
    if not os.path.exists(f):
        return []
    try:
        with open(f, "r", encoding="utf-8") as fp:
            return json.load(fp)
    except Exception:
        return []

# ─── ÉTAPE 1 : ARTICLES DE LA FENÊTRE DE TEMPS ───────────────────────────────

def get_recent_articles(window_hours: int = WINDOW_HOURS) -> list:
    """
    Retourne les articles collectés dans les dernières N heures.
    Regarde aujourd'hui ET hier (pour la fenêtre de 07h qui couvre 05h-07h).
    """
    now   = datetime.now()
    since = now - timedelta(hours=window_hours)
    today = now.strftime("%Y%m%d")
    yesterday = (now - timedelta(days=1)).strftime("%Y%m%d")

    all_articles = []
    for day in [yesterday, today]:
        all_articles.extend(load_articles(day))

    # Filtre par fenêtre de temps et qualité
    recent = []
    for a in all_articles:
        if a.get("migrated"):
            continue
        if not a.get("summary") or a["summary"].startswith("["):
            continue
        if not a.get("link"):
            continue
        ts_str = a.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts_str)
            if ts >= since:
                recent.append(a)
        except Exception:
            continue

    return recent

# ─── ÉTAPE 2 : DÉTECTION DES SUJETS CHAUDS ───────────────────────────────────

def detect_hot_topics(articles: list) -> list:
    """
    Détecte les sujets qui reviennent dans plusieurs articles/sources.
    Retourne une liste de sujets triés par fréquence décroissante.
    Algorithme : extraction de mots-clés des titres, clustering par similarité.
    """
    if not articles:
        return []

    # Mots à ignorer (stop words + termes génériques)
    stopwords = {
        "le","la","les","de","du","des","en","et","à","pour","sur","par",
        "dans","avec","un","une","au","aux","que","qui","est","sont","a",
        "the","of","in","to","and","is","are","for","on","at","an","that",
        "this","it","as","was","be","by","or","from","has","have","its",
        "but","not","with","they","their","been","more","will","can","all",
        "after","says","said","new","report","would","could","also","year",
    }

    # Extrait les mots significatifs de chaque titre
    def keywords(title: str) -> set:
        words = re.findall(r'\b[A-Za-zÀ-ÿ]{4,}\b', title.lower())
        return {w for w in words if w not in stopwords}

    # Compte les co-occurrences entre articles
    # Deux articles "parlent du même sujet" si ils partagent 2+ mots-clés
    topic_articles = defaultdict(list)
    used = set()

    for i, a in enumerate(articles):
        if i in used:
            continue
        kw_i = keywords(a.get("title", ""))
        group = [a]
        used.add(i)

        for j, b in enumerate(articles):
            if j <= i or j in used:
                continue
            kw_j = keywords(b.get("title", ""))
            common = kw_i & kw_j
            if len(common) >= 2:
                group.append(b)
                used.add(j)

        # Identifie le sujet par les mots communs les plus fréquents
        all_kw = defaultdict(int)
        for art in group:
            for w in keywords(art.get("title", "")):
                all_kw[w] += 1
        top_kw = sorted(all_kw.items(), key=lambda x: -x[1])[:3]
        topic_key = " + ".join(w for w, _ in top_kw)

        if not topic_key:
            topic_key = a.get("title", "")[:40]

        topic_articles[topic_key] = group

    # Trie par nombre d'articles (signal de fréquence)
    topics = sorted(
        [(topic, arts) for topic, arts in topic_articles.items()],
        key=lambda x: -len(x[1])
    )

    return topics

# ─── ÉTAPE 3 : OLLAMA RÉDIGE LES POSTS ───────────────────────────────────────

def generate_posts_for_window(articles: list, now: datetime) -> list:
    """
    Demande à Ollama de rédiger NB_POSTS posts à partir des articles récents.
    Priorise les sujets détectés comme chauds (multi-sources).
    """
    if not articles:
        return []

    date_fr  = format_date_fr(now.strftime("%Y%m%d"))
    heure    = now.strftime("%H:%M")
    day      = now.strftime("%Y%m%d")

    # Détecte les sujets chauds
    topics = detect_hot_topics(articles)

    # Prépare le contexte : d'abord les sujets chauds, puis le reste
    context_parts = []

    # Sujets multi-sources en tête (breaking news potentielles)
    hot_count = 0
    for topic, arts in topics:
        if len(arts) >= 2:
            sources = list({a.get("source","") for a in arts})[:4]
            summaries = [a.get("summary","")[:120] for a in arts[:3]]
            block = (
                f"🔥 SUJET CHAUD ({len(arts)} sources : {', '.join(sources)})\n"
                f"Thème : {topic}\n"
                + "\n".join(f"  - {s}" for s in summaries)
            )
            context_parts.append(block)
            hot_count += 1
            if hot_count >= 5:
                break

    # Articles isolés ensuite
    isolated = [a for a in articles if a not in
                [art for _, arts in topics for art in arts if len(arts) >= 2]]
    for a in isolated[:15]:
        cat   = CATEGORY_LABELS.get(a.get("category","monde"), "NEWS")
        block = (
            f"[{cat}] {a.get('title','')[:80]}\n"
            f"  Source: {a.get('source','')}\n"
            f"  {a.get('summary','')[:150]}"
        )
        context_parts.append(block)

    context = "\n\n".join(context_parts[:20])

    prompt = (
        f"Tu es rédacteur en chef d'un compte de news indépendant sur les réseaux sociaux.\n"
        f"Il est {heure} le {date_fr}. Voici les dernières news des 2 dernières heures :\n\n"
        f"{context}\n\n"
        f"Génère exactement {NB_POSTS} posts pour les réseaux sociaux.\n\n"
        f"Règles :\n"
        f"- Priorise les SUJETS CHAUDS (mentionnés par plusieurs sources)\n"
        f"- Diversifie les catégories (pas 3 posts sur le même sujet)\n"
        f"- Accroche forte dès la première ligne (fait marquant, chiffre, question)\n"
        f"- Ton neutre, factuel, jamais sensationnaliste\n"
        f"- Texte max 200 caractères + 3-4 hashtags pertinents\n"
        f"- Commence par l'emoji de catégorie et le label (ex: 🌍 GÉOPOLITIQUE)\n\n"
        f"Réponds UNIQUEMENT en JSON sans texte avant ou après :\n"
        f'{{"posts": [\n'
        f'  {{"categorie": "geopolitique", "texte": "🌍 GÉOPOLITIQUE\\n\\nAccroche forte ici.\\n\\nDétail en 1 phrase.", "hashtags": ["#tag1", "#tag2", "#tag3"], "source": "nom-du-site.com", "lien": "https://..."}},\n'
        f'  ...\n'
        f']}}'
    )

    response = ollama_generate(prompt, timeout=300)

    # Parse le JSON
    posts = []
    try:
        # Extrait le JSON — cherche { ... } autour de "posts"
        match = re.search(r'\{[\s\S]*"posts"[\s\S]*\}', response)
        if match:
            raw = match.group()
            # Nettoie les trailing commas qui cassent json.loads
            raw = re.sub(r',\s*([}\]])', r'\1', raw)
            data = json.loads(raw)
            raw_posts = data.get("posts", [])

            for rp in raw_posts[:NB_POSTS]:
                texte    = rp.get("texte", "").strip()
                hashtags = " ".join(rp.get("hashtags", [])[:5])
                lien     = rp.get("lien", "")
                source   = rp.get("source", "")
                cat      = rp.get("categorie", "monde")

                # Version X (280 chars)
                post_x = f"{texte}\n\n{hashtags}"
                if len(post_x) > POST_MAX_X:
                    post_x = post_x[:POST_MAX_X - 3] + "..."

                # Version longue Bluesky/Mastodon (500 chars, avec lien)
                post_long = f"{texte}\n\n{hashtags}"
                if lien:
                    post_long += f"\n\n🔗 {lien}"
                if len(post_long) > POST_MAX_LONG:
                    post_long = post_long[:POST_MAX_LONG - 3] + "..."

                posts.append({
                    "slot":       now.strftime("%Y%m%d_%H%M"),
                    "category":   cat,
                    "source":     source,
                    "lien":       lien,
                    "post_x":     post_x,
                    "post_long":  post_long,
                    "hashtags":   rp.get("hashtags", []),
                    "generated":  now.isoformat(),
                    "validated":  False,
                })

    except Exception as e:
        pass

    # Fallback si le JSON échoue — posts basiques depuis les articles les plus récents
    if not posts:
        for a in articles[:NB_POSTS]:
            cat   = a.get("category", "monde")
            emoji = CATEGORY_EMOJIS.get(cat, "🌍")
            label = CATEGORY_LABELS.get(cat, "NEWS")
            summ  = a.get("summary", "")[:180]
            lien  = a.get("link", "")
            post_x = f"{emoji} {label}\n\n{summ}"[:POST_MAX_X]
            posts.append({
                "slot":      now.strftime("%Y%m%d_%H%M"),
                "category":  cat,
                "source":    a.get("source", ""),
                "lien":      lien,
                "post_x":    post_x,
                "post_long": f"{post_x}\n\n🔗 {lien}"[:POST_MAX_LONG],
                "hashtags":  [],
                "generated": now.isoformat(),
                "validated": False,
            })

    return posts

# ─── ÉTAPE 4 : AFFICHAGE TERMINAL ─────────────────────────────────────────────

def display_posts(posts: list, topics: list, now: datetime):
    """Affiche les posts dans le terminal, prêts à copier-coller."""
    sep  = "═" * 72
    sep2 = "─" * 72
    heure = now.strftime("%H:%M")
    date_fr = format_date_fr(now.strftime("%Y%m%d"))

    print(f"\n{sep}")
    print(f"  ATLAS NEWS — POSTS {heure} · {date_fr}")
    print(f"  {len(posts)} posts prêts à publier")
    print(sep)

    # Affiche les sujets chauds détectés
    hot = [(t, a) for t, a in topics if len(a) >= 2]
    if hot:
        print(f"\n  🔥 SUJETS CHAUDS DÉTECTÉS :")
        for topic, arts in hot[:4]:
            sources = list({a.get("source","") for a in arts})[:3]
            print(f"     · {topic[:50]} — {len(arts)}x ({', '.join(sources)})")

    print(f"\n{sep2}")

    for i, post in enumerate(posts, 1):
        cat   = CATEGORY_LABELS.get(post["category"], "NEWS")
        emoji = CATEGORY_EMOJIS.get(post["category"], "🌍")

        print(f"\n  POST {i}/{len(posts)} — {emoji} {cat}")
        if post.get("source"):
            print(f"  Source : {post['source']}")
        print(f"\n  ┌─ VERSION X (Twitter) — {len(post['post_x'])} chars ─────────")
        for line in post["post_x"].split("\n"):
            print(f"  │ {line}")
        print(f"  └────────────────────────────────────────────────────────")

        print(f"\n  ┌─ VERSION BLUESKY / MASTODON — {len(post['post_long'])} chars ──")
        for line in post["post_long"].split("\n"):
            print(f"  │ {line}")
        print(f"  └────────────────────────────────────────────────────────")

        if i < len(posts):
            print(f"\n{sep2}")

    print(f"\n{sep}")
    slot = now.strftime("%Y%m%d_%H%M")
    print(f"  Sauvegardé : data/posts/{slot}_posts.json")
    print(f"  Prochain cycle dans ~2h")
    print(f"{sep}\n")

# ─── SAUVEGARDE ───────────────────────────────────────────────────────────────

def save_posts(posts: list, slot: str) -> str:
    out = os.path.join(POSTS_DIR, f"{slot}_posts.json")
    # Charge les posts existants du slot si re-génération
    existing = []
    if os.path.exists(out):
        try:
            with open(out, "r", encoding="utf-8") as f:
                existing = json.load(f)
        except Exception:
            pass
    all_posts = existing + posts
    with open(out, "w", encoding="utf-8") as f:
        json.dump(all_posts, f, ensure_ascii=False, indent=2)
    return out

# ─── ENTRY POINT ─────────────────────────────────────────────────────────────

def generate_posts(slot: str = None) -> str:
    """
    Génère les posts pour le créneau actuel (ou un créneau précis YYYYMMDD_HHMM).
    Retourne le chemin du fichier JSON.
    """
    from atlas_log import get_logger
    log = get_logger("atlas_posts")

    now = datetime.now()
    if slot and slot != "today":
        try:
            now = datetime.strptime(slot, "%Y%m%d_%H%M")
        except ValueError:
            try:
                now = datetime.strptime(slot, "%Y%m%d")
            except ValueError:
                pass

    slot_key = now.strftime("%Y%m%d_%H%M")
    log.info(f"Génération posts pour le créneau {slot_key}")

    # Articles des 2 dernières heures
    articles = get_recent_articles(WINDOW_HOURS)
    log.info(f"{len(articles)} articles dans la fenêtre des {WINDOW_HOURS}h")

    if not articles:
        log.warning("Aucun article récent — posts non générés")
        print(f"\n⚠️  Aucun article dans la fenêtre des {WINDOW_HOURS}h — "
              f"attends le prochain cycle de collecte.")
        return ""

    # Détecte les sujets chauds (pour affichage)
    topics = detect_hot_topics(articles)
    hot = [(t, a) for t, a in topics if len(a) >= 2]
    if hot:
        log.info(f"{len(hot)} sujets chauds détectés : "
                 + ", ".join(t[:30] for t, _ in hot[:3]))

    # Génère les posts
    log.info("Ollama rédige les posts...")
    posts = generate_posts_for_window(articles, now)
    log.info(f"{len(posts)} posts générés")

    if not posts:
        log.error("Échec génération posts")
        return ""

    # Sauvegarde et affichage
    out = save_posts(posts, slot_key)
    display_posts(posts, topics, now)
    return out


if __name__ == "__main__":
    import sys
    slot_arg = sys.argv[1] if len(sys.argv) > 1 else None
    generate_posts(slot_arg)

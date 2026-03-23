#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_web.py — Atlas News v2
Génère le site web statique + serveur Flask local.
"""

import os
import json
import re
import markdown
from datetime import datetime, date
from pathlib import Path
from flask import Flask, render_template_string, send_from_directory, abort

# ─── CONFIG ───────────────────────────────────────────────────────────────────

BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
ARTICLES_DIR = os.path.join(BASE_DIR, "data", "articles")
REPORTS_DIR  = os.path.join(BASE_DIR, "data", "reports")
SITE_DIR      = os.path.join(BASE_DIR, "site")
EDITIONS_DIR  = os.path.join(BASE_DIR, "data", "editions")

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

CATEGORY_ICONS = {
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

# ─── HTML TEMPLATES ───────────────────────────────────────────────────────────

BASE_CSS = """
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,400;0,700;1,400&family=Source+Sans+3:wght@300;400;600&family=JetBrains+Mono:wght@400;500&display=swap');

:root {
  --bg:        #0a0a0f;
  --bg2:       #111118;
  --bg3:       #1a1a24;
  --border:    #2a2a3a;
  --accent:    #e8612a;
  --accent2:   #c44d1e;
  --gold:      #c9a84c;
  --text:      #e2e2e8;
  --text-dim:  #8888a0;
  --text-muted:#555568;
  --radius:    8px;
  --shadow:    0 4px 24px rgba(0,0,0,0.5);
}

* { box-sizing: border-box; margin: 0; padding: 0; }

body {
  background: var(--bg);
  color: var(--text);
  font-family: 'Source Sans 3', sans-serif;
  font-weight: 300;
  line-height: 1.7;
  min-height: 100vh;
}

/* TOPBAR */
.topbar {
  position: sticky; top: 0; z-index: 100;
  background: rgba(10,10,15,0.92);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid var(--border);
  padding: 0 2rem;
  display: flex; align-items: center; justify-content: space-between;
  height: 56px;
}
.topbar-logo {
  font-family: 'JetBrains Mono', monospace;
  font-size: 1.1rem; font-weight: 500;
  color: var(--accent);
  letter-spacing: 0.15em;
  text-decoration: none;
}
.topbar-logo span { color: var(--text-dim); }
.topbar-nav { display: flex; gap: 1.5rem; }
.topbar-nav a {
  color: var(--text-dim); text-decoration: none;
  font-size: 0.85rem; letter-spacing: 0.05em;
  transition: color 0.2s;
}
.topbar-nav a:hover { color: var(--text); }

/* LAYOUT */
.page { max-width: 1240px; margin: 0 auto; padding: 2rem 1.5rem; }

/* HERO DATE */
.hero {
  padding: 3rem 0 2rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 2.5rem;
}
.hero-date {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.75rem; color: var(--accent);
  letter-spacing: 0.2em; text-transform: uppercase;
  margin-bottom: 0.75rem;
}
.hero-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(2rem, 5vw, 3.5rem);
  font-weight: 700; line-height: 1.15;
  color: var(--text);
  margin-bottom: 1rem;
}
.hero-meta {
  color: var(--text-muted); font-size: 0.85rem;
  display: flex; gap: 1.5rem; flex-wrap: wrap;
}
.hero-meta span { display: flex; align-items: center; gap: 0.3rem; }

/* GRID LAYOUT */
.content-grid {
  display: grid;
  grid-template-columns: 1fr 340px;
  gap: 2.5rem;
  align-items: start;
  min-width: 0;
}
.content-grid > * { min-width: 0; }
@media (max-width: 900px) {
  .content-grid { grid-template-columns: 1fr; }
  .sidebar { order: -1; }
}

/* MAIN CONTENT */
.report-body {
  font-family: 'Source Sans 3', sans-serif;
  font-weight: 300;
  font-size: 1.05rem;
  line-height: 1.8;
  color: var(--text);
}
.report-body h2 {
  font-family: 'Playfair Display', serif;
  font-size: 1.4rem; font-weight: 700;
  color: var(--text);
  margin: 2.5rem 0 1rem;
  padding-bottom: 0.5rem;
  border-bottom: 2px solid var(--accent);
  display: flex; align-items: center; gap: 0.5rem;
}
.report-body h2::before {
  content: '//';
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.8rem;
  color: var(--accent); opacity: 0.6;
}
.report-body p {
  margin-bottom: 1.2rem;
  text-align: justify;
  overflow-wrap: break-word;
  word-break: break-word;
}
.report-body hr {
  border: none;
  border-top: 1px solid var(--border);
  margin: 2rem 0;
}
.report-body em {
  color: var(--text-muted); font-size: 0.85rem;
}

/* SIDEBAR */
.sidebar { position: sticky; top: 104px; }

.sidebar-block {
  background: var(--bg2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.25rem;
  margin-bottom: 1.5rem;
}
.sidebar-block h3 {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.7rem;
  color: var(--accent);
  letter-spacing: 0.15em;
  text-transform: uppercase;
  margin-bottom: 1rem;
  padding-bottom: 0.5rem;
  border-bottom: 1px solid var(--border);
}

/* CATEGORY PILLS */
.cat-pills { display: flex; flex-wrap: wrap; gap: 0.4rem; }
.cat-pill {
  display: inline-flex; align-items: center; gap: 0.3rem;
  background: var(--bg3);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 0.25rem 0.7rem;
  font-size: 0.78rem;
  color: var(--text-dim);
  text-decoration: none;
  transition: all 0.2s;
  cursor: default;
}
.cat-pill:hover { border-color: var(--accent); color: var(--text); }
.cat-pill.active { background: var(--accent); border-color: var(--accent); color: white; }
.cat-count {
  background: var(--bg);
  border-radius: 10px;
  padding: 0 0.35rem;
  font-size: 0.65rem;
  color: var(--text-muted);
}

/* ARTICLE LIST */
.article-item {
  padding: 0.75rem 0;
  border-bottom: 1px solid var(--border);
}
.article-item:last-child { border-bottom: none; }
.article-item a {
  color: var(--text);
  text-decoration: none;
  font-size: 0.88rem;
  line-height: 1.4;
  display: block;
  transition: color 0.2s;
}
.article-item a:hover { color: var(--accent); }
.article-source {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.65rem;
  color: var(--text-muted);
  margin-top: 0.2rem;
  text-transform: uppercase;
  letter-spacing: 0.05em;
}

/* STATS */
.stat-row {
  display: flex; justify-content: space-between; align-items: center;
  padding: 0.4rem 0;
  font-size: 0.85rem;
}
.stat-label { color: var(--text-dim); }
.stat-value {
  font-family: 'JetBrains Mono', monospace;
  color: var(--accent); font-weight: 500;
}

/* ARCHIVES */
.archive-list { list-style: none; }
.archive-list li { padding: 0.4rem 0; border-bottom: 1px solid var(--border); }
.archive-list li:last-child { border-bottom: none; }
.archive-list a {
  color: var(--text-dim); text-decoration: none;
  font-size: 0.85rem; display: flex;
  justify-content: space-between; align-items: center;
  transition: color 0.2s;
}
.archive-list a:hover { color: var(--text); }
.archive-date { font-family: 'JetBrains Mono', monospace; font-size: 0.72rem; }
.archive-badge {
  background: var(--bg3);
  border-radius: 10px; padding: 0.1rem 0.5rem;
  font-size: 0.65rem;
  color: var(--text-muted);
  font-family: 'JetBrains Mono', monospace;
}

/* INDEX CARDS */
.cards-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 1.5rem;
  margin-top: 2rem;
}
.card {
  background: var(--bg2);
  border: 1px solid var(--border);
  border-radius: var(--radius);
  padding: 1.5rem;
  text-decoration: none;
  display: block;
  transition: all 0.2s;
  position: relative;
  overflow: hidden;
}
.card::before {
  content: '';
  position: absolute; top: 0; left: 0;
  width: 3px; height: 100%;
  background: var(--accent);
  transform: scaleY(0); transform-origin: bottom;
  transition: transform 0.25s;
}
.card:hover { border-color: var(--accent); transform: translateY(-2px); box-shadow: var(--shadow); }
.card:hover::before { transform: scaleY(1); }
.card-date {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem; color: var(--accent);
  letter-spacing: 0.15em; margin-bottom: 0.5rem;
}
.card-title {
  font-family: 'Playfair Display', serif;
  font-size: 1.15rem; font-weight: 700;
  color: var(--text); line-height: 1.3;
  margin-bottom: 0.75rem;
}
.card-excerpt {
  font-size: 0.85rem; color: var(--text-dim);
  line-height: 1.6;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}
.card-meta {
  margin-top: 1rem; padding-top: 0.75rem;
  border-top: 1px solid var(--border);
  display: flex; gap: 0.75rem;
  font-size: 0.75rem; color: var(--text-muted);
}

/* LIVE INDICATOR */
.live-dot {
  display: inline-block;
  width: 7px; height: 7px;
  background: #22c55e;
  border-radius: 50%;
  margin-right: 0.4rem;
  animation: pulse 1.5s infinite;
}
@keyframes pulse {
  0%, 100% { opacity: 1; }
  50% { opacity: 0.3; }
}

/* FOOTER */
footer {
  margin-top: 4rem;
  padding: 2rem;
  border-top: 1px solid var(--border);
  text-align: center;
  color: var(--text-muted);
  font-size: 0.8rem;
  font-family: 'JetBrains Mono', monospace;
  letter-spacing: 0.05em;
}
footer strong { color: var(--accent); }

/* SOURCES ACCORDION */
.sources-section {
  margin-top: 3rem;
  border-top: 1px solid var(--border);
  padding-top: 1.5rem;
}
.sources-toggle {
  display: flex; align-items: center; gap: 0.75rem;
  cursor: pointer;
  background: none; border: none;
  color: var(--text-dim);
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.8rem;
  letter-spacing: 0.1em;
  text-transform: uppercase;
  padding: 0.5rem 0;
  transition: color 0.2s;
  width: 100%;
  text-align: left;
}
.sources-toggle:hover { color: var(--accent); }
.sources-toggle .toggle-icon {
  transition: transform 0.25s;
  font-style: normal;
  display: inline-block;
}
.sources-toggle.open .toggle-icon { transform: rotate(90deg); }
.sources-count {
  background: var(--bg3);
  border: 1px solid var(--border);
  border-radius: 12px;
  padding: 0.1rem 0.5rem;
  font-size: 0.7rem;
  color: var(--text-muted);
}
.sources-list {
  display: none;
  margin-top: 1rem;
  border: 1px solid var(--border);
  border-radius: var(--radius);
  overflow: hidden;
}
.sources-list.open { display: block; }
.source-row {
  display: grid;
  grid-template-columns: 120px 1fr;
  gap: 1rem;
  align-items: center;
  padding: 0.65rem 1rem;
  border-bottom: 1px solid var(--border);
  transition: background 0.15s;
}
.source-row:last-child { border-bottom: none; }
.source-row:hover { background: var(--bg2); }
.source-domain {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  color: var(--accent);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.source-title {
  font-size: 0.85rem;
  color: var(--text-dim);
  text-decoration: none;
  line-height: 1.4;
  transition: color 0.2s;
}
.source-title:hover { color: var(--text); }
.source-cat {
  font-size: 0.65rem;
  color: var(--text-muted);
  margin-top: 0.15rem;
  font-family: 'JetBrains Mono', monospace;
}

/* SCROLLBAR */
::-webkit-scrollbar { width: 6px; }
::-webkit-scrollbar-track { background: var(--bg); }
::-webkit-scrollbar-thumb { background: var(--border); border-radius: 3px; }
::-webkit-scrollbar-thumb:hover { background: var(--text-muted); }

/* BREAKING BANNER */
.breaking-banner {
  width: 100%;
  background: rgba(232,97,42,0.08);
  border-bottom: 1px solid rgba(232,97,42,0.25);
  display: flex; align-items: center;
  height: 40px; overflow: hidden;
  position: sticky; top: 56px; z-index: 90;
}
.bb-label {
  flex-shrink: 0;
  display: flex; align-items: center; gap: 0.4rem;
  background: var(--accent);
  color: white;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.65rem; font-weight: 600;
  letter-spacing: 0.12em;
  padding: 0 1rem;
  height: 100%;
  white-space: nowrap;
}
.bb-track-wrap {
  flex: 1; overflow: hidden; height: 100%;
  display: flex; align-items: center;
  mask-image: linear-gradient(to right, transparent 0%, black 3%, black 97%, transparent 100%);
}
.bb-track {
  display: flex; align-items: center; gap: 0;
  white-space: nowrap;
  animation: bb-scroll 80s linear infinite;
  padding-left: 2rem;
}
.bb-track:hover { animation-play-state: paused; }
@keyframes bb-scroll {
  0%   { transform: translateX(0); }
  100% { transform: translateX(-50%); }
}
.bb-item {
  display: inline-flex; align-items: center;
  color: var(--text);
  text-decoration: none;
  font-size: 0.82rem;
  padding: 0 1rem;
  transition: color 0.15s;
  white-space: nowrap;
}
.bb-item:hover { color: var(--accent); }
.bb-sep {
  color: var(--text-muted);
  font-size: 0.75rem;
}
.bb-count {
  display: inline-flex; align-items: center;
  background: rgba(232,97,42,0.2);
  border-radius: 8px; padding: 0 0.35rem;
  font-size: 0.62rem;
  font-family: 'JetBrains Mono', monospace;
  color: var(--accent); margin-right: 0.3rem;
}
"""

# ─── TEMPLATE REPORT PAGE ────────────────────────────────────────────────────

REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ title }} — Atlas News</title>
<style>{{ css }}</style>
</head>
<body>

<nav class="topbar">
  <a href="/index.html" class="topbar-logo">ATLAS<span>_NEWS</span></a>
  <div class="topbar-nav">
    <a href="/">Accueil</a>
    <a href="/live" style="color:var(--accent)"><span class="live-dot"></span>Direct</a>
    <a href="/archives">Archives</a>
    <a href="/{{ today_file }}">Chronique</a>
    <a href="/config">⚙</a>
  </div>
</nav>
{{ breaking_banner }}

<div class="page">
  <div class="hero">
    <div class="hero-date">{{ day_label }}</div>
    <h1 class="hero-title">Chronique du {{ date_fr }}</h1>
    <div class="hero-meta">
      <span>📰 {{ article_count }} articles analysés</span>
      <span>🏛️ {{ source_count }} sources</span>
      <span>⏱️ Généré à {{ gen_time }}</span>
    </div>
  </div>

  <div class="content-grid">
    <main>
      <div class="report-body">
        {{ report_html }}
      </div>
    </main>

    <aside class="sidebar">
      <div class="sidebar-block">
        <h3>Catégories</h3>
        <div class="cat-pills">
          {% for cat, count in categories %}
          <span class="cat-pill">
            {{ cat_icons.get(cat, '') }} {{ cat_labels.get(cat, cat) }}
            <span class="cat-count">{{ count }}</span>
          </span>
          {% endfor %}
        </div>
      </div>

      <div class="sidebar-block">
        <h3>Statistiques</h3>
        {% for label, value in stats %}
        <div class="stat-row">
          <span class="stat-label">{{ label }}</span>
          <span class="stat-value">{{ value }}</span>
        </div>
        {% endfor %}
      </div>

      <div class="sidebar-block">
        <h3>Articles récents</h3>
        <div style="max-height:380px;overflow-y:auto;margin:-0.25rem -0.25rem 0;">
        {% for article in recent_articles %}
        <div class="article-item">
          <a href="{{ article.link }}" target="_blank" rel="noopener">
            {{ article.title[:80] }}{% if article.title|length > 80 %}…{% endif %}
          </a>
          <div class="article-source">{{ article.source }} · {{ article.category }}</div>
        </div>
        {% endfor %}
        </div>
      </div>

      {% if archives %}
      <div class="sidebar-block">
        <h3>Archives récentes</h3>
        <ul class="archive-list">
          {% for arch in archives %}
          <li>
            <a href="/{{ arch.file }}">
              <span class="archive-date">{{ arch.date_fr }}</span>
              <span class="archive-badge">{{ arch.count }}</span>
            </a>
          </li>
          {% endfor %}
        </ul>
      </div>
      {% endif %}
    </aside>
  </div>

  {% if all_articles %}
  <div class="sources-section">
    <button class="sources-toggle" onclick="toggleSources(this)" aria-expanded="false">
      <i class="toggle-icon">▶</i>
      Sources consultées
      <span class="sources-count">{{ all_articles|length }} liens</span>
    </button>
    <div class="sources-list" id="sources-list">
      {% for a in all_articles %}{% if a.link %}
      <div class="source-row">
        <div>
          <div class="source-domain">{{ a.source }}</div>
          <div class="source-cat">{{ cat_labels.get(a.category, a.category) }}</div>
        </div>
        <a href="{{ a.link }}" target="_blank" rel="noopener" class="source-title">
          {{ a.title }}
        </a>
      </div>
      {% endif %}{% endfor %}
    </div>
  </div>
  {% endif %}

</div>

<footer>
  <strong>ATLAS NEWS</strong> — Intelligence éditoriale locale<br>
  Modèle : {{ model }} · Sources libres · © {{ year }}
</footer>

<script>
function toggleSources(btn) {
  const list = document.getElementById('sources-list');
  const isOpen = list.classList.contains('open');
  list.classList.toggle('open', !isOpen);
  btn.classList.toggle('open', !isOpen);
  btn.setAttribute('aria-expanded', String(!isOpen));
}
</script>

</body>
</html>"""

# ─── TEMPLATE INDEX ───────────────────────────────────────────────────────────

INDEX_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Atlas News — Archives</title>
<style>{{ css }}</style>
</head>
<body>

<nav class="topbar">
  <a href="/index.html" class="topbar-logo">ATLAS<span>_NEWS</span></a>
  <div class="topbar-nav">
    <a href="/">Accueil</a>
    <a href="/live" style="color:var(--accent)"><span class="live-dot"></span>Direct</a>
    {% if today_file %}
    <a href="/{{ today_file }}">Chronique</a>
    {% endif %}
    <a href="/config">⚙</a>
  </div>
</nav>
{{ breaking_banner }}

<div class="page">
  <div class="hero">
    <div class="hero-date">Archives</div>
    <h1 class="hero-title">Chronique du monde</h1>
    <div class="hero-meta">
      <span>📅 {{ total_days }} journées archivées</span>
      <span>📰 {{ total_articles }} articles traités</span>
    </div>
  </div>

  <div class="cards-grid">
    {% for day in days %}
    <a href="/{{ day.file }}" class="card">
      <div class="card-date">{{ day.day_label }}</div>
      <div class="card-title">{{ day.date_fr }}</div>
      <div class="card-excerpt">{{ day.excerpt }}</div>
      <div class="card-meta">
        <span>📰 {{ day.article_count }} articles</span>
        <span>🏛️ {{ day.source_count }} sources</span>
      </div>
    </a>
    {% endfor %}
  </div>
</div>

<footer>
  <strong>ATLAS NEWS</strong> — Intelligence éditoriale locale<br>
  © {{ year }}
</footer>

</body>
</html>"""

# ─── SITE GENERATOR ───────────────────────────────────────────────────────────

def format_date_fr(day: str) -> str:
    months = ["janvier","février","mars","avril","mai","juin",
              "juillet","août","septembre","octobre","novembre","décembre"]
    days_fr = ["lundi","mardi","mercredi","jeudi","vendredi","samedi","dimanche"]
    d = date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    return f"{days_fr[d.weekday()]} {d.day} {months[d.month-1]} {d.year}"

def format_day_label(day: str) -> str:
    d = date(int(day[:4]), int(day[4:6]), int(day[6:8]))
    return d.strftime("%d/%m/%Y")

def load_articles_for_day(day: str) -> list:
    f = os.path.join(ARTICLES_DIR, f"{day}_articles.json")
    if not os.path.exists(f):
        return []
    with open(f, "r", encoding="utf-8") as fp:
        return json.load(fp)

def load_report(day: str) -> str:
    f = os.path.join(REPORTS_DIR, f"{day}_report.md")
    if not os.path.exists(f):
        return ""
    with open(f, "r", encoding="utf-8") as fp:
        return fp.read()

def get_available_days() -> list:
    """Retourne les jours disponibles (avec rapport + articles), triés décroissants."""
    days = set()
    if os.path.exists(REPORTS_DIR):
        for f in os.listdir(REPORTS_DIR):
            if f.endswith("_report.md"):
                days.add(f[:8])
    if os.path.exists(ARTICLES_DIR):
        for f in os.listdir(ARTICLES_DIR):
            if f.endswith("_articles.json"):
                days.add(f[:8])
    return sorted(days, reverse=True)

def render_report_page(day: str) -> str:
    """Génère le HTML d'une page de rapport."""
    articles = load_articles_for_day(day)
    report_md = load_report(day)

    if not report_md and not articles:
        return ""

    # Si pas de rapport, génère un placeholder
    if not report_md:
        report_md = f"# {format_date_fr(day)}\n\n*Rapport en cours de génération...*"

    # Convertit Markdown → HTML
    report_html = markdown.markdown(report_md, extensions=["extra"])

    # Stats
    by_cat = {}
    for a in articles:
        by_cat.setdefault(a.get("category", "monde"), []).append(a)
    sources = set(a.get("source", "") for a in articles)
    categories = sorted([(cat, len(arts)) for cat, arts in by_cat.items()],
                         key=lambda x: -x[1])

    stats = [
        ("Articles analysés", str(len(articles))),
        ("Sources distinctes", str(len(sources))),
        ("Catégories", str(len(by_cat))),
        ("Date", format_day_label(day)),
    ]

    # Archives récentes (5 derniers jours sauf le jour courant)
    all_days = get_available_days()
    archives = []
    for d in all_days[:6]:
        if d == day:
            continue
        arts = load_articles_for_day(d)
        archives.append({
            "file":    f"{d}_report.html",
            "date_fr": format_day_label(d),
            "count":   f"{len(arts)}",
        })
    archives = archives[:5]

    # Articles récents pour sidebar
    recent = sorted(articles, key=lambda a: a.get("timestamp", ""), reverse=True)[:20]

    today_str = datetime.now().strftime("%Y%m%d")

    # Toutes les sources pour l'accordion (triées par catégorie puis timestamp)
    all_articles_sorted = sorted(
        [a for a in articles if a.get("link")],
        key=lambda a: (a.get("category", ""), a.get("timestamp", ""))
    )

    from jinja2 import Template
    t = Template(REPORT_TEMPLATE)
    return t.render(
        css=BASE_CSS,
        breaking_banner=render_breaking_banner(),
        title=format_date_fr(day),
        date_fr=format_date_fr(day),
        day_label=format_day_label(day),
        report_html=report_html,
        article_count=len(articles),
        source_count=len(sources),
        gen_time=datetime.now().strftime("%H:%M"),
        categories=categories,
        cat_labels=CATEGORY_LABELS,
        cat_icons=CATEGORY_ICONS,
        stats=stats,
        recent_articles=recent,
        archives=archives,
        all_articles=all_articles_sorted,
        today_file=f"{today_str}_report.html",
        model="mistral-small:22b",
        year=datetime.now().year,
    )

def build_index() -> str:
    """Génère la page d'index (archives)."""
    all_days = get_available_days()
    today_str = datetime.now().strftime("%Y%m%d")
    total_articles = 0

    day_cards = []
    for day in all_days:
        articles = load_articles_for_day(day)
        report_md = load_report(day)
        total_articles += len(articles)

        # Extrait les 2 premières phrases du rapport comme excerpt
        excerpt = ""
        if report_md:
            lines = [l.strip() for l in report_md.split("\n")
                     if l.strip() and not l.startswith("#") and not l.startswith("*") and l != "---"]
            excerpt = " ".join(lines[:2])[:200] if lines else ""

        sources = set(a.get("source", "") for a in articles)
        day_cards.append({
            "file":          f"{day}_report.html",
            "date_fr":       format_date_fr(day),
            "day_label":     format_day_label(day),
            "excerpt":       excerpt or "Rapport en cours de génération...",
            "article_count": len(articles),
            "source_count":  len(sources),
        })

    today_file = f"{today_str}_report.html" if today_str in all_days else None

    from jinja2 import Template
    t = Template(INDEX_TEMPLATE)
    return t.render(
        css=BASE_CSS,
        breaking_banner=render_breaking_banner(),
        days=day_cards,
        today_file=today_file,
        total_days=len(all_days),
        total_articles=total_articles,
        year=datetime.now().year,
    )

def generate_static_site(full: bool = False):
    """
    Régénère le site statique.
    full=False (défaut) : seulement aujourd'hui + index (rapide, usage quotidien)
    full=True : tout régénère (premier démarrage, migration)
    """
    os.makedirs(SITE_DIR, exist_ok=True)
    all_days   = get_available_days()
    today      = datetime.now().strftime("%Y%m%d")
    yesterday  = (datetime.now() - __import__('datetime').timedelta(days=1)).strftime("%Y%m%d")

    # Jours à rebuilder
    if full:
        days_to_build = all_days
    else:
        # Seulement aujourd'hui + hier (pour les éditions de nuit)
        days_to_build = [d for d in all_days if d in (today, yesterday)]

    generated = 0
    for day in days_to_build:
        html = render_report_page(day)
        if html:
            out = os.path.join(SITE_DIR, f"{day}_report.html")
            with open(out, "w", encoding="utf-8") as f:
                f.write(html)
            generated += 1
            print(f"  ✓ {day}_report.html")

    # Index toujours régénéré
    index_html = build_index()
    with open(os.path.join(SITE_DIR, "index.html"), "w", encoding="utf-8") as f:
        f.write(index_html)
    print(f"  ✓ index.html")

    mode = "complet" if full else "incrémental"
    print(f"\nSite {mode} : {generated} rapport(s) → {SITE_DIR}")
    return SITE_DIR


def generate_full_site():
    """Alias pour le rebuild complet (premier démarrage, --build CLI)."""
    return generate_static_site(full=True)

# ─── FLASK SERVER ─────────────────────────────────────────────────────────────

app = Flask(__name__)

@app.route("/")
def homepage():
    return build_homepage()

@app.route("/archives")
@app.route("/index.html")
def index():
    return build_index()

@app.route("/live")
@app.route("/live.html")
def live():
    return build_live_feed()

@app.route("/config")
def config_page():
    return build_config_page()

@app.route("/config/save", methods=["POST"])
def config_save():
    from flask import request, jsonify
    try:
        data = request.get_json()
        cfg  = load_atlas_config()
        # Valide et met à jour les clés connues
        allowed = ["ollama_model", "fetch_timeout", "edition_timeout",
                   "max_articles_feed", "live_window_hours"]
        for k in allowed:
            if k in data:
                cfg[k] = data[k]
        save_atlas_config(cfg)
        return jsonify({"status": "ok"})
    except Exception as e:
        return jsonify({"status": "error", "msg": str(e)}), 500

@app.route("/editions/<path:filename>")
def serve_edition(filename):
    # Format attendu : YYYYMMDD_matin.html
    if filename.endswith(".html"):
        parts = filename[:-5].split("_")
        if len(parts) == 2:
            day, edition_name = parts
            html = render_edition_page(day, edition_name)
            if html:
                return html
    abort(404)

@app.route("/<path:filename>")
def serve_page(filename):
    if filename.endswith("_report.html"):
        day = filename[:8]
        html = render_report_page(day)
        if html:
            return html
        abort(404)
    # Fichiers statiques
    try:
        return send_from_directory(SITE_DIR, filename)
    except Exception:
        abort(404)

def run_server(host="0.0.0.0", port=5055, debug=False):
    print(f"\nAtlas News serveur démarré → http://localhost:{port}/\n")
    app.run(host=host, port=port, debug=debug)

# ─── ENTRY POINT ──────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    if "--build" in sys.argv:
        generate_static_site()
    else:
        run_server(debug="--debug" in sys.argv)

# ─── FIL EN DIRECT ────────────────────────────────────────────────────────────

LIVE_CSS_EXTRA = """
/* FIL EN DIRECT */
.live-header {
  padding: 2.5rem 0 1.5rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 0;
  display: flex; align-items: center; justify-content: space-between;
  flex-wrap: wrap; gap: 1rem;
}
.live-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(1.8rem, 4vw, 2.8rem);
  font-weight: 700; color: var(--text);
}
.live-status {
  display: flex; align-items: center; gap: 0.5rem;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.72rem; color: var(--text-muted);
  letter-spacing: 0.1em;
}
.live-updated {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.7rem; color: var(--text-muted);
  margin-top: 0.3rem;
}

/* FILTRES CATÉGORIES */
.filter-bar {
  display: flex; flex-wrap: wrap; gap: 0.5rem;
  padding: 1rem 0;
  border-bottom: 1px solid var(--border);
  margin-bottom: 1.5rem;
  position: sticky; top: 96px; z-index: 50;
  background: rgba(10,10,15,0.95);
  backdrop-filter: blur(8px);
}
.filter-btn {
  display: inline-flex; align-items: center; gap: 0.3rem;
  background: var(--bg2);
  border: 1px solid var(--border);
  border-radius: 20px;
  padding: 0.3rem 0.8rem;
  font-size: 0.78rem;
  color: var(--text-dim);
  cursor: pointer;
  transition: all 0.15s;
  font-family: 'Source Sans 3', sans-serif;
  user-select: none;
}
.filter-btn:hover { border-color: var(--accent); color: var(--text); }
.filter-btn.active {
  background: var(--accent); border-color: var(--accent);
  color: white; font-weight: 600;
}
.filter-count {
  background: rgba(0,0,0,0.25);
  border-radius: 10px; padding: 0 0.35rem;
  font-size: 0.65rem;
}

/* GRILLE CATÉGORIES */
.live-grid {
  display: flex; flex-direction: column; gap: 0;
}
.live-cat-section {
  border-bottom: 1px solid var(--border);
  padding: 1.25rem 0;
}
.live-cat-section[data-cat].hidden { display: none; }
.live-cat-header {
  display: flex; align-items: center; gap: 0.5rem;
  margin-bottom: 0.75rem;
}
.live-cat-label {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.72rem; font-weight: 500;
  color: var(--accent);
  letter-spacing: 0.15em; text-transform: uppercase;
}
.live-cat-count {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.62rem; color: var(--text-muted);
  background: var(--bg3);
  border-radius: 10px; padding: 0.05rem 0.4rem;
}

/* ITEMS DU FIL */
.live-item {
  display: grid;
  grid-template-columns: 52px 1fr;
  gap: 0.75rem;
  padding: 0.6rem 0;
  border-bottom: 1px solid rgba(255,255,255,0.04);
  align-items: start;
  transition: background 0.15s;
}
.live-item:last-child { border-bottom: none; }
.live-item:hover { background: rgba(255,255,255,0.02); border-radius: 4px; }
.live-time {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.68rem;
  color: var(--text-muted);
  padding-top: 0.15rem;
  text-align: right;
  white-space: nowrap;
}
.live-item-body {
  min-width: 0;
  overflow: hidden;
}
.live-item-title {
  font-size: 0.92rem;
  line-height: 1.45;
  margin-bottom: 0.25rem;
  word-break: break-word;
  overflow-wrap: break-word;
}
.live-item-title a {
  color: var(--text);
  text-decoration: none;
  transition: color 0.15s;
}
.live-item-title a:hover { color: var(--accent); }
.live-item-meta {
  display: flex; flex-wrap: wrap; gap: 0.5rem;
  align-items: center;
}
.live-source {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.62rem; color: var(--accent);
  text-transform: uppercase; letter-spacing: 0.05em;
}
.live-cat-tag {
  font-size: 0.85rem;
  margin-right: 0.2rem;
}
.live-source-more {
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.6rem; color: var(--text-muted);
}
.live-source-alt {
  text-decoration: none;
  border-bottom: 1px dotted var(--text-muted);
  transition: color 0.15s, border-color 0.15s;
}
.live-source-alt:hover {
  color: var(--accent);
  border-color: var(--accent);
}
.live-summary {
  font-size: 0.82rem; color: var(--text-dim);
  line-height: 1.5; margin-top: 0.3rem;
  overflow: hidden;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  word-break: break-word;
}
.hot-badge {
  display: inline-flex; align-items: center; gap: 0.25rem;
  background: rgba(232,97,42,0.15);
  border: 1px solid rgba(232,97,42,0.3);
  border-radius: 10px; padding: 0.05rem 0.45rem;
  font-size: 0.6rem; color: var(--accent);
  font-family: 'JetBrains Mono', monospace;
  letter-spacing: 0.05em;
}

/* VIDE */
.live-empty {
  padding: 3rem;
  text-align: center;
  color: var(--text-muted);
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.8rem;
}
"""

LIVE_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta http-equiv="refresh" content="120">
<title>Atlas News — Fil en direct</title>
<style>{{ css }}{{ live_css }}</style>
</head>
<body>

<nav class="topbar">
  <a href="/index.html" class="topbar-logo">ATLAS<span>_NEWS</span></a>
  <div class="topbar-nav">
    <a href="/">Accueil</a>
    <a href="/live" style="color:var(--accent)"><span class="live-dot"></span>Direct</a>
    <a href="/archives">Archives</a>
    <a href="/{{ today_file }}">Chronique</a>
    <a href="/config">⚙</a>
  </div>
</nav>
{{ breaking_banner }}

<div class="page">
  <div class="live-header">
    <div>
      <div class="hero-date">Fil en direct</div>
      <h1 class="live-title">{{ date_fr }}</h1>
      <div class="live-updated">
        Mis à jour à {{ updated_at }} · {{ total }} sujets · {{ source_count }} sources
        · actualisation auto toutes les 2 min
      </div>
    </div>
    <div class="live-status">
      <span class="live-dot"></span>
      EN DIRECT
    </div>
  </div>

  <!-- FILTRES -->
  <div class="filter-bar">
    <button class="filter-btn active" data-filter="all" onclick="filterCat(this, 'all')">
      Tout <span class="filter-count">{{ total }}</span>
    </button>
    {% for cat, count in cat_counts %}
    <button class="filter-btn" data-filter="{{ cat }}" onclick="filterCat(this, '{{ cat }}')">
      {{ cat_icons.get(cat,'') }} {{ cat_labels.get(cat, cat) }}
      <span class="filter-count">{{ count }}</span>
    </button>
    {% endfor %}
  </div>

  <!-- FIL EN DIRECT -->
  <div class="live-grid">
    {% if not sections %}
    <div class="live-empty">
      Collecte en cours… Les premières news apparaîtront dans quelques minutes.
    </div>
    {% endif %}

    <!-- Section Tout : fil chronologique global -->
    <div class="live-cat-section all-section" data-cat="all">
      {% for item in all_items %}
      <div class="live-item">
        <div class="live-time">{{ item.time }}</div>
        <div class="live-item-body">
          <div class="live-item-title">
            {% if item.is_hot %}
            <span class="hot-badge">🔥 {{ item.source_count }} sources</span>
            {% endif %}
            <span class="live-cat-tag">{{ cat_icons.get(item.cat,'') }}</span>
            <a href="{{ item.link }}" target="_blank" rel="noopener">
              {{ item.title }}
            </a>
          </div>
          <div class="live-item-meta">
            <span class="live-source">{{ item.main_source }}</span>
            {% for alt in item.alt_sources %}
            <a href="{{ alt.link }}" target="_blank" rel="noopener"
               class="live-source-more live-source-alt">+{{ alt.domain }}</a>
            {% endfor %}
          </div>
          {% if item.summary %}
          <div class="live-summary">{{ item.summary }}</div>
          {% endif %}
        </div>
      </div>
      {% endfor %}
    </div>

    <!-- Sections par catégorie (masquées par défaut) -->
    {% for cat, items in sections %}
    <div class="live-cat-section" data-cat="{{ cat }}" style="display:none">
      <div class="live-cat-header">
        <span class="live-cat-label">
          {{ cat_icons.get(cat,'') }} {{ cat_labels.get(cat, cat) }}
        </span>
        <span class="live-cat-count">{{ items|length }}</span>
      </div>
      {% for item in items %}
      <div class="live-item">
        <div class="live-time">{{ item.time }}</div>
        <div class="live-item-body">
          <div class="live-item-title">
            {% if item.is_hot %}
            <span class="hot-badge">🔥 {{ item.source_count }} sources</span>
            {% endif %}
            <a href="{{ item.link }}" target="_blank" rel="noopener">
              {{ item.title }}
            </a>
          </div>
          <div class="live-item-meta">
            <span class="live-source">{{ item.main_source }}</span>
            {% for alt in item.alt_sources %}
            <a href="{{ alt.link }}" target="_blank" rel="noopener"
               class="live-source-more live-source-alt">+{{ alt.domain }}</a>
            {% endfor %}
          </div>
          {% if item.summary %}
          <div class="live-summary">{{ item.summary }}</div>
          {% endif %}
        </div>
      </div>
      {% endfor %}
    </div>
    {% endfor %}
  </div>
</div>

<footer>
  <strong>ATLAS NEWS</strong> — Fil en direct · Auto-refresh toutes les 2 min<br>
  © {{ year }}
</footer>

<script>
function filterCat(btn, cat) {
  document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
  btn.classList.add('active');

  const allSection = document.querySelector('.all-section');
  const catSections = document.querySelectorAll('.live-cat-section:not(.all-section)');

  if (cat === 'all') {
    // Mode Tout : fil chronologique global
    allSection.style.display = '';
    catSections.forEach(s => s.style.display = 'none');
  } else {
    // Mode catégorie : masque le fil global, affiche la catégorie
    allSection.style.display = 'none';
    catSections.forEach(s => {
      s.style.display = s.dataset.cat === cat ? '' : 'none';
    });
  }
}
</script>

</body>
</html>"""


def deduplicate_articles(articles: list) -> list:
    """
    Déduplique les articles qui parlent du même sujet.
    Algorithme : deux articles sont "identiques" si leurs titres partagent
    3+ mots significatifs. On garde celui avec le meilleur résumé,
    on mémorise les autres sources.
    """
    import re as _re

    stopwords = {
        "le","la","les","de","du","des","en","et","à","pour","sur","par",
        "dans","avec","un","une","au","aux","que","qui","est","sont","a",
        "the","of","in","to","and","is","are","for","on","at","an","that",
        "this","it","as","was","be","by","or","from","has","have","new",
        "says","said","after","will","can","more","its","but","not","their",
    }

    def keywords(title: str) -> frozenset:
        words = _re.findall(r'\b[A-Za-zÀ-ÿ]{4,}\b', title.lower())
        return frozenset(w for w in words if w not in stopwords)

    groups  = []   # liste de listes d'articles similaires
    grouped = set()

    for i, a in enumerate(articles):
        if i in grouped:
            continue
        kw_i = keywords(a.get("title", ""))
        group = [a]
        grouped.add(i)

        for j, b in enumerate(articles):
            if j <= i or j in grouped:
                continue
            kw_j = keywords(b.get("title", ""))
            if len(kw_i & kw_j) >= 3:
                group.append(b)
                grouped.add(j)

        groups.append(group)

    # Pour chaque groupe, garde l'article avec le meilleur résumé
    result = []
    for group in groups:
        # Trie : préfère les articles avec un vrai résumé
        scored = sorted(
            group,
            key=lambda x: (
                0 if (x.get("summary","").startswith("[") or not x.get("summary")) else 1,
                len(x.get("summary", ""))
            ),
            reverse=True
        )
        best = scored[0].copy()

        # Déduplique par domaine (évite DW-fr + DW-en = 2x DW)
        # Construit un dict domaine → meilleur lien pour ce domaine
        seen_domains = {best.get("source", ""): best.get("link", "")}
        for a in scored[1:]:
            dom  = a.get("source", "")
            link = a.get("link", "")
            if dom and dom not in seen_domains:
                seen_domains[dom] = link

        # Sources alternatives = tous les domaines sauf le principal
        main_domain    = best.get("source", "")
        alt_sources    = [
            {"domain": dom, "link": lnk}
            for dom, lnk in seen_domains.items()
            if dom != main_domain
        ][:4]

        best["_all_sources"]   = [main_domain] + [s["domain"] for s in alt_sources]
        best["_alt_sources"]   = alt_sources   # liste {domain, link} cliquables
        best["_source_count"]  = len(seen_domains)   # nb domaines uniques
        best["_is_hot"]        = len(seen_domains) >= 2
        result.append(best)

    return result


def build_live_feed() -> str:
    """Génère la page fil en direct."""
    today     = datetime.now().strftime("%Y%m%d")
    yesterday = (datetime.now() - __import__('datetime').timedelta(days=1)).strftime("%Y%m%d")

    # Charge les articles d'aujourd'hui (+ un peu d'hier pour les premières heures)
    articles = []
    for day in [yesterday, today]:
        f = os.path.join(ARTICLES_DIR, f"{day}_articles.json")
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    articles.extend(json.load(fp))
            except Exception:
                pass

    # Filtre : articles valides des dernières 20h (couvre toute la journée)
    from datetime import timedelta
    cutoff = datetime.now() - timedelta(hours=20)
    valid  = []
    for a in articles:
        if a.get("migrated"):
            continue
        if not a.get("title") or not a.get("link"):
            continue
        ts_str = a.get("timestamp", "")
        try:
            ts = datetime.fromisoformat(ts_str)
            if ts >= cutoff:
                valid.append(a)
        except Exception:
            continue

    # Déduplique
    deduped = deduplicate_articles(valid)

    # Groupe par catégorie (ordre d'importance)
    cat_order = ["geopolitique","france","economie","monde","crypto",
                 "tech","science","environnement","societe","culture","sport"]
    by_cat    = {}
    for a in deduped:
        cat = a.get("category", "monde")
        by_cat.setdefault(cat, []).append(a)

    MAX_PER_SOURCE = 6   # max articles par domaine source dans une catégorie

    def build_items(articles_list: list, max_total: int = 40) -> list:
        """Construit la liste d'items avec limite par source et ellipsis propre."""
        source_counts = {}
        items = []
        for a in articles_list:
            src = a.get("source", "")
            if source_counts.get(src, 0) >= MAX_PER_SOURCE:
                continue
            source_counts[src] = source_counts.get(src, 0) + 1

            ts_str = a.get("timestamp", "")
            try:
                ts   = datetime.fromisoformat(ts_str)
                time = ts.strftime("%H:%M")
            except Exception:
                time = "--:--"

            summary = a.get("summary", "")
            if summary.startswith("[") or not summary:
                summary = ""
            elif len(summary) > 160:
                # Tronque proprement à la fin d'un mot
                summary = summary[:157].rsplit(" ", 1)[0] + "…"

            items.append({
                "time":         time,
                "title":        a.get("title", "")[:120],
                "link":         a.get("link", ""),
                "main_source":  src,
                "alt_sources":  a.get("_alt_sources", []),
                "source_count": a.get("_source_count", 1),
                "is_hot":       a.get("_is_hot", False),
                "summary":      summary,
                "cat":          a.get("category", "monde"),
            })
            if len(items) >= max_total:
                break
        return items

    sections   = []
    cat_counts = []
    for cat in cat_order:
        items_raw = sorted(
            by_cat.get(cat, []),
            key=lambda a: a.get("timestamp", ""),
            reverse=True
        )
        if not items_raw:
            continue
        items = build_items(items_raw, max_total=40)
        sections.append((cat, items))
        cat_counts.append((cat, len(items)))

    # Section "Tout" = fil chronologique global mélangé (toutes catégories)
    all_sorted = sorted(deduped, key=lambda a: a.get("timestamp",""), reverse=True)
    all_items  = build_items(all_sorted, max_total=200)

    # Stats globales
    all_sources  = {a.get("source","") for a in deduped if a.get("source")}
    today_str    = datetime.now().strftime("%Y%m%d")
    today_file   = f"{today_str}_report.html"
    months       = ["janvier","février","mars","avril","mai","juin",
                    "juillet","août","septembre","octobre","novembre","décembre"]
    now          = datetime.now()
    date_fr      = f"{now.day} {months[now.month-1]} {now.year}"

    from jinja2 import Template
    t = Template(LIVE_TEMPLATE)
    return t.render(
        css=BASE_CSS,
        live_css=LIVE_CSS_EXTRA,
        breaking_banner=render_breaking_banner(),
        all_items=all_items,
        date_fr=date_fr,
        updated_at=now.strftime("%H:%M"),
        total=len(deduped),
        source_count=len(all_sources),
        sections=sections,
        cat_counts=cat_counts,
        cat_labels=CATEGORY_LABELS,
        cat_icons=CATEGORY_ICONS,
        today_file=today_file,
        year=now.year,
    )

# ─── ÉDITIONS MATIN / MIDI / SOIR ─────────────────────────────────────────────

EDITION_CONFIG = {
    "matin": {"label": "Édition du Matin", "emoji": "🌅", "color": "#e8a62a"},
    "midi":  {"label": "Édition de Midi",  "emoji": "☀️",  "color": "#e8612a"},
    "soir":  {"label": "Édition du Soir",  "emoji": "🌙", "color": "#6a5acd"},
}

EDITION_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ edition_label }} — {{ date_fr }} — Atlas News</title>
<style>{{ css }}
.edition-hero {
  padding: 3rem 0 2rem;
  border-bottom: 1px solid var(--border);
  margin-bottom: 2.5rem;
}
.edition-badge {
  display: inline-flex; align-items: center; gap: 0.5rem;
  font-family: 'JetBrains Mono', monospace;
  font-size: 0.75rem; letter-spacing: 0.2em;
  text-transform: uppercase;
  color: {{ edition_color }};
  margin-bottom: 0.75rem;
}
.edition-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(1.8rem, 4vw, 3rem);
  font-weight: 700; line-height: 1.2;
  color: var(--text); margin-bottom: 1rem;
}
.edition-body {
  font-family: 'Source Sans 3', sans-serif;
  font-weight: 300; font-size: 1.08rem;
  line-height: 1.9; color: var(--text);
  max-width: 720px;
}
.edition-body p { margin-bottom: 1.4rem; text-align: justify; }
.edition-body em { color: var(--text-muted); font-size: 0.85rem; }
.edition-body hr { border: none; border-top: 1px solid var(--border); margin: 2rem 0; }
.edition-nav {
  display: flex; gap: 1rem; flex-wrap: wrap;
  margin-top: 2rem; padding-top: 1.5rem;
  border-top: 1px solid var(--border);
}
.edition-nav a {
  display: inline-flex; align-items: center; gap: 0.4rem;
  padding: 0.4rem 0.9rem;
  background: var(--bg2); border: 1px solid var(--border);
  border-radius: 20px; color: var(--text-dim);
  text-decoration: none; font-size: 0.82rem;
  transition: all 0.2s;
}
.edition-nav a:hover { border-color: var(--accent); color: var(--text); }
.edition-nav a.active { background: var(--accent); border-color: var(--accent); color: white; }
</style>
</head>
<body>
<nav class="topbar">
  <a href="/" class="topbar-logo">ATLAS<span>_NEWS</span></a>
  <div class="topbar-nav">
    <a href="/">Accueil</a>
    <a href="/live" style="color:var(--accent)"><span class="live-dot"></span>Direct</a>
    <a href="/archives">Archives</a>
    <a href="/{{ today_report }}">Chronique</a>
    <a href="/config">⚙</a>
  </div>
</nav>
{{ breaking_banner }}
<div class="page">
  <div class="edition-hero">
    <div class="edition-badge">{{ edition_emoji }} {{ edition_label }}</div>
    <h1 class="edition-title">{{ article_title }}</h1>
    <div class="hero-meta">
      <span>📅 {{ date_fr }}</span>
      <span>📰 {{ article_count }} articles analysés</span>
      <span>⏱️ {{ gen_time }}</span>
    </div>
    <!-- Navigation entre éditions du jour -->
    <div class="edition-nav">
      {% for ed_name, ed_cfg in editions_of_day %}
      <a href="/editions/{{ day }}_{{ ed_name }}.html"
         class="{{ 'active' if ed_name == current_edition else '' }}">
        {{ ed_cfg.emoji }} {{ ed_cfg.label }}
      </a>
      {% endfor %}
      <a href="/{{ today_report }}">📖 Chronique</a>
    </div>
  </div>
  <div class="edition-body">
    {{ body_html }}
  </div>
</div>
<footer>
  <strong>ATLAS NEWS</strong> — {{ edition_label }} · {{ date_fr }}<br>
  © {{ year }}
</footer>
</body>
</html>"""


def load_edition(day: str, edition_name: str) -> str:
    """Charge une édition Markdown."""
    f = os.path.join(EDITIONS_DIR, f"{day}_{edition_name}.md")
    if not os.path.exists(f):
        return ""
    with open(f, "r", encoding="utf-8") as fp:
        return fp.read()


def get_editions_of_day(day: str) -> list:
    """Retourne les éditions disponibles pour un jour."""
    available = []
    for name, cfg in EDITION_CONFIG.items():
        f = os.path.join(EDITIONS_DIR, f"{day}_{name}.md")
        if os.path.exists(f):
            available.append((name, cfg))
    return available


def render_edition_page(day: str, edition_name: str) -> str:
    """Génère le HTML d'une page d'édition."""
    md_text = load_edition(day, edition_name)
    if not md_text:
        return ""

    cfg = EDITION_CONFIG.get(edition_name, EDITION_CONFIG["matin"])

    # Parse le titre (première ligne en majuscules après le header)
    lines      = md_text.split("\n")
    body_lines = []
    art_title  = ""
    in_header  = False
    past_sep   = False

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("# "):
            in_header = True
            continue
        if stripped.startswith("---") and in_header and not past_sep:
            past_sep = True
            continue
        if past_sep:
            if not art_title and stripped and not stripped.startswith("*"):
                art_title = stripped.rstrip(".")
                continue  # Ne pas inclure le titre dans le body — déjà affiché en H1
            body_lines.append(line)

    body_md   = "\n".join(body_lines).strip()
    body_html = markdown.markdown(body_md, extensions=["extra"])

    # Stats depuis le JSON
    articles      = load_articles_for_day(day)
    article_count = len([a for a in articles if not a.get("migrated")])

    # Editions disponibles ce jour
    editions_of_day = get_editions_of_day(day)

    today_str = datetime.now().strftime("%Y%m%d")
    now       = datetime.now()
    months    = ["janvier","février","mars","avril","mai","juin",
                 "juillet","août","septembre","octobre","novembre","décembre"]
    date_fr   = f"{int(day[6:8])} {months[int(day[4:6])-1]} {int(day[:4])}"

    from jinja2 import Template
    t = Template(EDITION_TEMPLATE)
    return t.render(
        css=BASE_CSS,
        breaking_banner=render_breaking_banner(),
        edition_label=cfg["label"],
        edition_emoji=cfg["emoji"],
        edition_color=cfg["color"],
        current_edition=edition_name,
        article_title=art_title or cfg["label"],
        date_fr=date_fr,
        article_count=article_count,
        gen_time=now.strftime("%H:%M"),
        body_html=body_html,
        editions_of_day=editions_of_day,
        edition_configs=EDITION_CONFIG,
        day=day,
        today_report=f"{today_str}_report.html",
        year=now.year,
    )


def get_current_edition_name() -> str:
    """Retourne l'édition à afficher selon l'heure."""
    h = datetime.now().hour
    if h < 13:
        return "matin"
    elif h < 20:
        return "midi"
    else:
        return "soir"


def build_homepage() -> str:
    """
    Page d'accueil = édition du moment.
    Si pas encore générée, affiche le fil en direct.
    """
    today         = datetime.now().strftime("%Y%m%d")
    edition_name  = get_current_edition_name()

    # Cherche l'édition du moment, puis les précédentes si absente
    for ed in [edition_name, "soir", "midi", "matin"]:
        md = load_edition(today, ed)
        if md:
            return render_edition_page(today, ed)

    # Aucune édition disponible → fil en direct
    return build_live_feed()

# ─── PAGE DE CONFIGURATION ────────────────────────────────────────────────────

CONFIG_FILE = os.path.join(BASE_DIR, "data", "atlas_config.json")

DEFAULT_CONFIG = {
    "ollama_model":      "mistral-small:22b",
    "fetch_timeout":     240,
    "edition_timeout":   600,
    "max_articles_feed": 8,
    "live_window_hours": 20,
    "post_hours":        [7, 9, 11, 13, 15, 17, 19, 21],
}

AVAILABLE_MODELS = [
    {"id": "mistral-small:22b",   "label": "mistral-small:22b",   "desc": "Meilleur qualité — gros PC (12Go RAM)"},
    {"id": "mistral:7b",          "label": "mistral:7b",           "desc": "Bon équilibre — laptop (4Go VRAM)"},
    {"id": "mistral:7b-instruct", "label": "mistral:7b-instruct",  "desc": "Instruct — suit mieux les consignes"},
    {"id": "llama3.1:8b",         "label": "llama3.1:8b",          "desc": "Meta LLaMA — rapide"},
    {"id": "qwen2.5:7b",          "label": "qwen2.5:7b",           "desc": "Qwen — bon pour les faits"},
    {"id": "gemma2:9b",           "label": "gemma2:9b",            "desc": "Google Gemma"},
    {"id": "phi4:14b",            "label": "phi4:14b",             "desc": "Microsoft Phi4 — excellent"},
    {"id": "deepseek-r1:14b",     "label": "deepseek-r1:14b",      "desc": "DeepSeek — raisonnement"},
]

def load_atlas_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            # Merge avec les defaults pour les nouvelles clés
            for k, v in DEFAULT_CONFIG.items():
                if k not in cfg:
                    cfg[k] = v
            return cfg
        except Exception:
            pass
    return DEFAULT_CONFIG.copy()

def save_atlas_config(cfg: dict):
    os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

CONFIG_TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Atlas News — Configuration</title>
<style>{{ css }}
.config-page { max-width: 720px; margin: 0 auto; padding: 2rem 1.5rem; }
.config-hero { padding: 2rem 0 1.5rem; border-bottom: 1px solid var(--border); margin-bottom: 2rem; }
.config-section {
  background: var(--bg2); border: 1px solid var(--border);
  border-radius: var(--radius); padding: 1.5rem; margin-bottom: 1.5rem;
}
.config-section h2 {
  font-family: 'JetBrains Mono', monospace; font-size: 0.75rem;
  color: var(--accent); letter-spacing: 0.15em; text-transform: uppercase;
  margin-bottom: 1.25rem; padding-bottom: 0.5rem;
  border-bottom: 1px solid var(--border);
}
.config-row {
  display: flex; align-items: flex-start; justify-content: space-between;
  gap: 1.5rem; padding: 0.75rem 0; border-bottom: 1px solid var(--border);
}
.config-row:last-child { border-bottom: none; }
.config-label { font-size: 0.9rem; color: var(--text); font-weight: 400; }
.config-desc  { font-size: 0.75rem; color: var(--text-muted); margin-top: 0.2rem; }
.config-control { flex-shrink: 0; }
select, input[type=number] {
  background: var(--bg3); border: 1px solid var(--border);
  border-radius: var(--radius); color: var(--text);
  font-family: 'JetBrains Mono', monospace; font-size: 0.82rem;
  padding: 0.35rem 0.7rem; min-width: 200px;
  transition: border-color 0.2s;
}
select:focus, input[type=number]:focus {
  outline: none; border-color: var(--accent);
}
.model-badge {
  display: inline-block; margin-left: 0.5rem;
  font-size: 0.65rem; color: var(--text-muted);
  font-family: 'JetBrains Mono', monospace;
}
.btn-save {
  background: var(--accent); border: none; border-radius: var(--radius);
  color: white; font-family: 'Source Sans 3', sans-serif;
  font-size: 0.95rem; font-weight: 600; padding: 0.75rem 2rem;
  cursor: pointer; transition: background 0.2s; width: 100%; margin-top: 1rem;
}
.btn-save:hover { background: var(--accent2); }
.save-msg {
  display: none; text-align: center; padding: 0.75rem;
  background: rgba(34,197,94,0.1); border: 1px solid rgba(34,197,94,0.3);
  border-radius: var(--radius); color: #22c55e;
  font-family: 'JetBrains Mono', monospace; font-size: 0.8rem;
  margin-top: 1rem;
}
.current-tag {
  display: inline-flex; align-items: center;
  background: rgba(232,97,42,0.15); border: 1px solid rgba(232,97,42,0.3);
  border-radius: 10px; padding: 0.1rem 0.5rem;
  font-size: 0.65rem; color: var(--accent);
  font-family: 'JetBrains Mono', monospace; margin-left: 0.5rem;
}
</style>
</head>
<body>
<nav class="topbar">
  <a href="/" class="topbar-logo">ATLAS<span>_NEWS</span></a>
  <div class="topbar-nav">
    <a href="/">Accueil</a>
    <a href="/live" style="color:var(--accent)"><span class="live-dot"></span>Direct</a>
    <a href="/archives">Archives</a>
    <a href="/{{ today_file }}">Chronique</a>
    <a href="/config" style="color:var(--text)">⚙</a>
  </div>
</nav>
<div class="config-page">
  <div class="config-hero">
    <div class="hero-date">Paramètres</div>
    <h1 class="hero-title" style="font-family:'Playfair Display',serif;font-size:2rem;">
      Configuration Atlas News
    </h1>
  </div>

  <form id="configForm">
    <div class="config-section">
      <h2>Modèle Ollama</h2>
      <div class="config-row">
        <div>
          <div class="config-label">
            Modèle actif
            <span class="current-tag">{{ cfg.ollama_model }}</span>
          </div>
          <div class="config-desc">
            Utilisé pour les résumés, éditions et posts.<br>
            Le modèle doit être installé localement via <code>ollama pull &lt;modèle&gt;</code>
          </div>
        </div>
        <div class="config-control">
          <select name="ollama_model">
            {% for m in models %}
            <option value="{{ m.id }}" {{ 'selected' if m.id == cfg.ollama_model else '' }}>
              {{ m.label }}
            </option>
            {% endfor %}
          </select>
        </div>
      </div>
      <div class="config-row">
        <div>
          <div class="config-label">Timeout résumé article</div>
          <div class="config-desc">Secondes max pour résumer un article (défaut 240)</div>
        </div>
        <div class="config-control">
          <input type="number" name="fetch_timeout" value="{{ cfg.fetch_timeout }}"
                 min="60" max="600" step="30" style="min-width:100px">
        </div>
      </div>
      <div class="config-row">
        <div>
          <div class="config-label">Timeout édition matin/midi/soir</div>
          <div class="config-desc">Secondes max pour générer une édition (défaut 600)</div>
        </div>
        <div class="config-control">
          <input type="number" name="edition_timeout" value="{{ cfg.edition_timeout }}"
                 min="120" max="1200" step="60" style="min-width:100px">
        </div>
      </div>
    </div>

    <div class="config-section">
      <h2>Collecte RSS</h2>
      <div class="config-row">
        <div>
          <div class="config-label">Articles max par flux RSS</div>
          <div class="config-desc">Nombre d'articles récupérés par source à chaque cycle (défaut 8)</div>
        </div>
        <div class="config-control">
          <input type="number" name="max_articles_feed" value="{{ cfg.max_articles_feed }}"
                 min="3" max="20" style="min-width:100px">
        </div>
      </div>
    </div>

    <div class="config-section">
      <h2>Fil en direct</h2>
      <div class="config-row">
        <div>
          <div class="config-label">Fenêtre d'affichage</div>
          <div class="config-desc">Heures d'historique affichées dans le fil en direct (défaut 20)</div>
        </div>
        <div class="config-control">
          <input type="number" name="live_window_hours" value="{{ cfg.live_window_hours }}"
                 min="6" max="48" style="min-width:100px">
        </div>
      </div>
    </div>

    <button type="submit" class="btn-save">Enregistrer la configuration</button>
    <div class="save-msg" id="saveMsg">✓ Configuration enregistrée — redémarre Atlas pour appliquer les changements</div>
  </form>
</div>

<footer>
  <strong>ATLAS NEWS</strong> — Configuration · © {{ year }}
</footer>

<script>
document.getElementById('configForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  // Convertit les nombres
  ['fetch_timeout','edition_timeout','max_articles_feed','live_window_hours'].forEach(k => {
    if (data[k]) data[k] = parseInt(data[k]);
  });
  const r = await fetch('/config/save', {
    method: 'POST',
    headers: {'Content-Type': 'application/json'},
    body: JSON.stringify(data)
  });
  if (r.ok) {
    document.getElementById('saveMsg').style.display = 'block';
    setTimeout(() => document.getElementById('saveMsg').style.display = 'none', 4000);
    // Met à jour le tag "actif"
    document.querySelector('.current-tag').textContent = data.ollama_model;
  }
});
</script>
</body>
</html>"""

def build_config_page() -> str:
    cfg = load_atlas_config()
    from jinja2 import Template
    t = Template(CONFIG_TEMPLATE)
    return t.render(
        css=BASE_CSS,
        cfg=cfg,
        models=AVAILABLE_MODELS,
        year=datetime.now().year,
    )

# ─── BREAKING NEWS BANDEAU ────────────────────────────────────────────────────

def get_breaking_news(max_items: int = 6) -> list:
    """Retourne les sujets les plus couverts des 4 dernières heures."""
    from datetime import timedelta
    import re as _re

    stopwords = {
        "le","la","les","de","du","des","en","et","à","pour","sur","par",
        "dans","avec","un","une","au","aux","que","qui","est","sont","a",
        "the","of","in","to","and","is","are","for","on","at","an","that",
        "this","it","as","was","be","by","or","from","has","have","new",
        "says","said","after","will","can","more","its","but","not","their",
    }

    def kw(title):
        words = _re.findall(r'\b[A-Za-zÀ-ÿ]{4,}\b', title.lower())
        return frozenset(w for w in words if w not in stopwords)

    today     = datetime.now().strftime("%Y%m%d")
    yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y%m%d")
    cutoff    = datetime.now() - timedelta(hours=4)

    articles = []
    for day in [yesterday, today]:
        f = os.path.join(ARTICLES_DIR, f"{day}_articles.json")
        if os.path.exists(f):
            try:
                with open(f, "r", encoding="utf-8") as fp:
                    articles.extend(json.load(fp))
            except Exception:
                pass

    recent = []
    for a in articles:
        if a.get("migrated") or not a.get("title") or not a.get("link"):
            continue
        try:
            if datetime.fromisoformat(a["timestamp"]) >= cutoff:
                recent.append(a)
        except Exception:
            continue

    if not recent:
        return []

    groups  = []
    grouped = set()
    for i, a in enumerate(recent):
        if i in grouped:
            continue
        kw_i  = kw(a.get("title", ""))
        group = [a]
        grouped.add(i)
        for j, b in enumerate(recent):
            if j <= i or j in grouped:
                continue
            if len(kw_i & kw(b.get("title",""))) >= 2:
                group.append(b)
                grouped.add(j)
        groups.append(group)

    groups.sort(key=lambda g: -len(g))

    breaking = []
    for group in groups:
        if len(group) < 2:
            continue
        best = sorted(group, key=lambda x: len(x.get("summary","")), reverse=True)[0]
        sources = list({a.get("source","") for a in group if a.get("source")})[:3]
        breaking.append({
            "title":   best.get("title","")[:80],
            "link":    best.get("link",""),
            "count":   len(group),
            "sources": ", ".join(sources),
            "cat":     best.get("category","monde"),
        })
        if len(breaking) >= max_items:
            break

    return breaking


def render_breaking_banner() -> str:
    """Génère le HTML du bandeau breaking news scrollant."""
    items = get_breaking_news()
    if not items:
        return ""

    parts = []
    for item in items:
        emoji = CATEGORY_ICONS.get(item["cat"], "🌐")
        badge = "🔥 " + str(item["count"]) + "  " if item["count"] >= 3 else "🔥 "
        title = item["title"].replace('"', '&quot;').replace('<','&lt;').replace('>','&gt;')
        parts.append(
            '<a href="' + item["link"] + '" target="_blank" rel="noopener" class="bb-item">'
            + badge + emoji + " " + title
            + '</a><span class="bb-sep"> &nbsp;·&nbsp; </span>'
        )

    track_content = "".join(parts)
    # Double le contenu pour le scroll infini
    return (
        '<div class="breaking-banner">'
        '<span class="bb-label"><span class="live-dot"></span>BREAKING</span>'
        '<div class="bb-track-wrap">'
        '<div class="bb-track">' + track_content + track_content + '</div>'
        '</div>'
        '</div>'
    )

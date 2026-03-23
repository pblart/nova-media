# Nova-Media 🚀

**Nova-Media** is a next-generation, AI-powered news platform that collects and synthesizes news in near real-time, delivering impartial insights.

![Python](https://img.shields.io/badge/Python-3.11-blue?logo=python)
![GitHub](https://img.shields.io/github/license/pblart/nova-media)
![Status](https://img.shields.io/badge/status-active-brightgreen)

---

## 🌟 Key Features

- Multi-source RSS news collection every hour  
- Daily reports and editions: **Morning / Noon / Evening**  
- Automated social media posts, prioritizing hot topics  
- Static, interactive website generation  
- AI-powered using Ollama / Mistral models for **neutral and unbiased reporting**

---

## ⚡ Quick Start

```bash
# Full scheduler (fetch + report + posts)
python atlas.py

# Immediate fetch
python atlas.py --fetch

# Generate a report
python atlas.py --report today
python atlas.py --report 20260322

# Generate static website
python atlas.py --build

# Run web server
python atlas.py --web --port 5055

# Generate social media posts
python atlas.py --posts

# Generate edition
python atlas.py --edition morning
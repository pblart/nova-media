# Atlas News v2

Intelligence mondiale — automatisée en continu, analysée par Ollama local.

## Architecture

```
atlas/
├── atlas.py          ← orchestrateur principal (lance tout)
├── atlas_fetch.py    ← collecte RSS + résumés Ollama toutes les heures
├── atlas_report.py   ← génère les rapports (midi/soir/global)
├── atlas_web.py      ← génère le site HTML + serveur Flask
├── atlas_migrate.py  ← migration des anciens résumés (à lancer une fois)
│
└── data/
    ├── YYYYMMDD_articles.json   ← articles du jour avec résumés
    └── resumes/
        ├── YYYYMMDD_midi.txt
        ├── YYYYMMDD_soir.txt
        └── YYYYMMDD_global.txt

└── web/
    ├── index.html               ← page du jour
    ├── archive.html             ← toutes les archives
    └── day_YYYYMMDD.html        ← page par journée

└── logs/
    ├── atlas.log
    ├── atlas_fetch.log
    ├── atlas_report.log
    └── atlas_web.log
```

## Installation

```powershell
pip install requests beautifulsoup4 flask lxml
```

Ollama avec mistral-small:22b installé et running.

## Utilisation

### Démarrage complet (fetch + scheduler + serveur web)
```powershell
python atlas.py --serve
```
Site accessible à : http://localhost:5055

### Premier lancement (fetch immédiat + démarrage)
```powershell
python atlas.py --now --serve
```

### Migration des anciens résumés
```powershell
python atlas_migrate.py
```

### Commandes utiles
```powershell
# Générer le rapport global maintenant
python atlas.py --report

# Reconstruire le site
python atlas.py --web

# Rapport partiel manuel
python atlas_report.py midi
python atlas_report.py soir
python atlas_report.py global

# Fetch manuel
python atlas_fetch.py
```

## Automatisation Windows (Planificateur de tâches)

Créer une tâche au démarrage Windows :
- Programme : `python`
- Arguments : `C:\Users\nikodindon\Desktop\ia\atlas\atlas.py --serve`
- Démarrer dans : `C:\Users\nikodindon\Desktop\ia\atlas`

Ou via PowerShell :
```powershell
$action = New-ScheduledTaskAction -Execute "python" -Argument "C:\Users\nikodindon\Desktop\ia\atlas\atlas.py --serve"
$trigger = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -TaskName "AtlasNews" -Action $action -Trigger $trigger -RunLevel Highest
```

## Planning automatique

| Heure | Action |
|-------|--------|
| Toutes les heures (:00) | Fetch RSS + résumés Ollama + rebuild site |
| 12h05 | Rapport partiel midi |
| 19h05 | Rapport partiel soir |
| 23h00 | Grand rapport global de la journée |

## Sources configurées

- **Géopolitique** : France24, BBC, Guardian, NYT, Al Jazeera, NBC, Euronews, Courrier International
- **France** : Le Monde, Libération, Courrier International, Google News FR
- **Économie** : Politico, Les Echos, CNBC, Investing.com
- **Crypto** : CoinTelegraph, CoinDesk, CryptoPanic
- **Tech** : MIT Technology Review, Wired, Futura Sciences
- **Environnement** : Guardian Environment, Courrier International Sciences
- **Société/Culture** : Courrier International Société & Culture

## Modèle Ollama

Configuré pour `mistral-small:22b` — modifier `OLLAMA_MODEL` dans `atlas_fetch.py` et `atlas_report.py` si besoin.

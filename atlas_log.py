#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_log.py — Atlas News v2
Logging centralisé partagé par tous les modules.
Chaque module fait juste : from atlas_log import get_logger
                            log = get_logger("atlas_fetch")
"""

import os
import logging
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LOG_DIR  = os.path.join(BASE_DIR, "data", "logs")

_initialized = False

def setup_logging():
    global _initialized
    if _initialized:
        return
    _initialized = True

    os.makedirs(LOG_DIR, exist_ok=True)

    today = datetime.now().strftime("%Y%m%d")

    # Format commun
    fmt = logging.Formatter("%(asctime)s [%(name)s] [%(levelname)s] %(message)s")

    # ── Handler console ──────────────────────────────────────────────────────
    console = logging.StreamHandler()
    console.setFormatter(fmt)
    console.setLevel(logging.INFO)

    # ── Handler fichier global (tout) ────────────────────────────────────────
    global_log = os.path.join(LOG_DIR, f"atlas_{today}.log")
    fh_global = logging.FileHandler(global_log, encoding="utf-8")
    fh_global.setFormatter(fmt)
    fh_global.setLevel(logging.INFO)

    # ── Handler fichier fetch ────────────────────────────────────────────────
    fetch_log = os.path.join(LOG_DIR, f"fetch_{today}.log")
    fh_fetch = logging.FileHandler(fetch_log, encoding="utf-8")
    fh_fetch.setFormatter(fmt)
    fh_fetch.setLevel(logging.INFO)
    fh_fetch.addFilter(_ModuleFilter("atlas_fetch"))

    # ── Handler fichier report ───────────────────────────────────────────────
    report_log = os.path.join(LOG_DIR, f"report_{today}.log")
    fh_report = logging.FileHandler(report_log, encoding="utf-8")
    fh_report.setFormatter(fmt)
    fh_report.setLevel(logging.INFO)
    fh_report.addFilter(_ModuleFilter("atlas_report"))

    # ── Root logger ──────────────────────────────────────────────────────────
    root = logging.getLogger()
    root.setLevel(logging.INFO)

    # Supprime les handlers existants pour éviter les doublons
    root.handlers.clear()
    root.addHandler(console)
    root.addHandler(fh_global)
    root.addHandler(fh_fetch)
    root.addHandler(fh_report)

    # Réduit le bruit de Flask et werkzeug
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    logging.getLogger("urllib3").setLevel(logging.WARNING)
    logging.getLogger("requests").setLevel(logging.WARNING)


class _ModuleFilter(logging.Filter):
    """N'accepte que les logs du module spécifié."""
    def __init__(self, module_name: str):
        super().__init__()
        self.module_name = module_name

    def filter(self, record: logging.LogRecord) -> bool:
        return record.name == self.module_name


def get_logger(name: str) -> logging.Logger:
    """Retourne un logger configuré. Appelle setup_logging() si nécessaire."""
    setup_logging()
    return logging.getLogger(name)

#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
atlas_ollama.py — Atlas News v2
Point d'entrée unique pour tous les appels Ollama.
Gère le verrou pour éviter les appels concurrents (fetch + édition + posts).
"""

import os
import re
import subprocess
import time
import json
from datetime import datetime

BASE_DIR  = os.path.dirname(os.path.abspath(__file__))
LOCK_FILE = os.path.join(BASE_DIR, "data", "ollama.lock")
CFG_FILE  = os.path.join(BASE_DIR, "data", "atlas_config.json")

DEFAULT_MODEL   = "mistral:7b"
DEFAULT_TIMEOUT = 240

def get_config() -> dict:
    try:
        with open(CFG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

def get_model() -> str:
    return get_config().get("ollama_model", DEFAULT_MODEL)

def get_fetch_timeout() -> int:
    return int(get_config().get("fetch_timeout", DEFAULT_TIMEOUT))

def get_edition_timeout() -> int:
    return int(get_config().get("edition_timeout", 900))

def clean_ansi(text: str) -> str:
    text = re.sub(r'\x1b\[[0-9;]*[mGKHF]', '', text)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    return text.strip()

# ─── VERROU FICHIER ───────────────────────────────────────────────────────────

def _acquire_lock(caller: str, wait_max: int = 1200) -> bool:
    """
    Attend que le verrou soit libre puis le prend.
    wait_max : secondes max d'attente (défaut 20 min)
    Retourne True si le verrou est acquis, False si timeout d'attente.
    """
    os.makedirs(os.path.dirname(LOCK_FILE), exist_ok=True)
    waited = 0
    while os.path.exists(LOCK_FILE):
        # Lit qui tient le verrou
        try:
            with open(LOCK_FILE, "r") as f:
                info = json.load(f)
            holder = info.get("caller", "?")
            since  = info.get("since", "?")
            age    = int(time.time()) - info.get("ts", int(time.time()))
            # Verrou expiré (> 20 min) → on le force
            if age > 1200:
                print(f"[ollama] Verrou expiré ({age}s) de {holder} — forcé")
                break
        except Exception:
            break

        if waited == 0:
            print(f"[ollama] En attente du verrou (tenu par {holder} depuis {age}s)...")
        time.sleep(5)
        waited += 5
        if waited >= wait_max:
            print(f"[ollama] Timeout d'attente du verrou ({wait_max}s) — abandon")
            return False

    # Prend le verrou
    try:
        with open(LOCK_FILE, "w") as f:
            json.dump({
                "caller": caller,
                "since":  datetime.now().isoformat(),
                "ts":     int(time.time()),
            }, f)
        return True
    except Exception:
        return True  # En cas d'erreur d'écriture, on continue quand même

def _release_lock():
    try:
        if os.path.exists(LOCK_FILE):
            os.remove(LOCK_FILE)
    except Exception:
        pass

# ─── APPEL OLLAMA CENTRALISÉ ──────────────────────────────────────────────────

def ollama_call(prompt: str,
                model: str   = None,
                timeout: int = None,
                caller: str  = "atlas") -> str:
    """
    Appel Ollama thread-safe avec verrou fichier.
    caller : nom du module appelant (pour les logs)
    """
    if model   is None: model   = get_model()
    if timeout is None: timeout = get_fetch_timeout()

    acquired = _acquire_lock(caller, wait_max=timeout + 60)
    if not acquired:
        return ""

    env = dict(os.environ)
    env["TERM"]     = "dumb"
    env["NO_COLOR"] = "1"

    try:
        result = subprocess.run(
            ["ollama", "run", model],
            input=prompt,
            text=True,
            capture_output=True,
            timeout=timeout,
            encoding="utf-8",
            errors="replace",
            env=env,
        )
        return clean_ansi(result.stdout)
    except subprocess.TimeoutExpired:
        return ""
    except Exception:
        return ""
    finally:
        _release_lock()

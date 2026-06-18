"""
Pulse Studio — Flask serverless pour Vercel.
État (cards) → Vercel Blob (state.json à chemin fixe).
Images → Vercel Blob (URLs absolues dans card.image_path).
Regen/theme-change → désactivés (nécessitent GPU local).
Un seul token requis : BLOB_READ_WRITE_TOKEN.
"""
import os
import sys
import json

import requests
from flask import Flask, request, jsonify, Response
from jinja2 import Template

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core.preview_builder import TEMPLATE, LEGAL_MENTION, _DEFAULT_QUOTA

app = Flask(__name__)

_STATE_BLOB = "pulse/state.json"


def _blob_token() -> str:
    return os.environ["BLOB_READ_WRITE_TOKEN"]


def _get_state() -> tuple[str, list[dict], dict]:
    token = _blob_token()
    store_id = token.split("_")[3]  # extrait l'ID du store depuis le token
    url = f"https://{store_id}.public.blob.vercel-storage.com/{_STATE_BLOB}"
    try:
        r = requests.get(url, timeout=10)
        if r.status_code == 200:
            state = r.json()
            return state.get("theme", "summer"), state.get("cards", []), state.get("quota", _DEFAULT_QUOTA)
    except Exception:
        pass
    return "summer", [], _DEFAULT_QUOTA


def _save_state(theme: str, cards: list[dict], quota: dict) -> None:
    token = _blob_token()
    body = json.dumps({"theme": theme, "cards": cards, "quota": quota}, ensure_ascii=False)
    requests.put(
        f"https://blob.vercel-storage.com/{_STATE_BLOB}",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-allow-overwrite": "1",
            "x-add-random-suffix": "0",
        },
        data=body.encode(),
        timeout=15,
    )


# ── Routes ────────────────────────────────────────────────────────────────

@app.route("/")
def index():
    theme, cards, quota = _get_state()

    active = [c for c in cards if c.get("status", "active") == "active"]
    trashed = [c for c in cards if c.get("status") == "trashed"]
    countries = sorted({c["country"] for c in active})
    formats = sorted({c["format_name"] for c in active})
    pass_count = sum(1 for c in active if c.get("brand_status") == "PASS")
    block_count = sum(1 for c in active if c.get("compliance_status") == "BLOCK")

    html = Template(TEMPLATE).render(
        campaign_name="Pulse Studio",
        active_cards=active,
        trashed_cards=trashed,
        countries=countries,
        formats=formats,
        total_cards=len(active),
        pass_count=pass_count,
        block_count=block_count,
        legal_mention=LEGAL_MENTION,
        quota=quota,
        logo_uri="",          # logo servi séparément si besoin
        current_theme=theme,
        is_vercel=True,       # flag pour désactiver regen/theme dans le template
    )
    return Response(html, mimetype="text/html")


@app.route("/api/trash", methods=["POST"])
def trash():
    data = request.get_json(force=True)
    card_id = data.get("card_id")
    theme, cards, quota = _get_state()
    for c in cards:
        if c.get("id") == card_id:
            c["status"] = "trashed"
            break
    _save_state(theme, cards, quota)
    return jsonify({"ok": True})


@app.route("/api/restore", methods=["POST"])
def restore():
    data = request.get_json(force=True)
    card_id = data.get("card_id")
    theme, cards, quota = _get_state()
    for c in cards:
        if c.get("id") == card_id:
            c["status"] = "active"
            break
    _save_state(theme, cards, quota)
    return jsonify({"ok": True})


@app.route("/api/empty_trash", methods=["POST"])
def empty_trash():
    theme, cards, quota = _get_state()
    cards = [c for c in cards if c.get("status", "active") == "active"]
    _save_state(theme, cards, quota)
    return jsonify({"ok": True})


@app.route("/api/regen", methods=["POST"])
def regen():
    return jsonify({"error": "Régénération non disponible en ligne — lancer localement."}), 503


@app.route("/api/change_theme", methods=["POST"])
def change_theme():
    return jsonify({"error": "Changement de thématique non disponible en ligne — lancer localement."}), 503


@app.route("/healthz")
def health():
    return jsonify({"ok": True})

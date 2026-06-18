"""
Pulse Studio — Flask serverless pour Vercel.
État (cards) → Vercel KV (Upstash Redis).
Images → Vercel Blob (URLs absolues dans card.image_path).
Regen/theme-change → désactivés (nécessitent GPU local).
"""
import os
import sys
import json

from flask import Flask, request, jsonify, Response
from jinja2 import Template

# Accès au package parent depuis api/
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from core.preview_builder import TEMPLATE, LEGAL_MENTION, _DEFAULT_QUOTA

app = Flask(__name__)


# ── KV helpers (Upstash Redis via Vercel KV) ──────────────────────────────

def _kv():
    from upstash_redis import Redis
    return Redis(
        url=os.environ["KV_REST_API_URL"],
        token=os.environ["KV_REST_API_TOKEN"],
    )


def _get_state() -> tuple[str, list[dict], dict]:
    """Retourne (theme, cards, quota) depuis KV."""
    raw = _kv().get("pulse_state")
    if not raw:
        return "summer", [], _DEFAULT_QUOTA
    state = json.loads(raw) if isinstance(raw, str) else raw
    return state.get("theme", "summer"), state.get("cards", []), state.get("quota", _DEFAULT_QUOTA)


def _save_state(theme: str, cards: list[dict], quota: dict) -> None:
    _kv().set("pulse_state", json.dumps({"theme": theme, "cards": cards, "quota": quota}))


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

import sqlite3
import json
import requests
from pathlib import Path
from dataclasses import dataclass

from google import genai
from google.genai import types

from config import COMPLIANCE_DB, GEMINI_API_KEY, GEMINI_MODEL, OLLAMA_BASE_URL, OLLAMA_MODEL
from core.copy_generator import _gemini_rate_limit, _parse_json_response


@dataclass
class ComplianceResult:
    country: str
    content: str
    status: str  # PASS / FLAG / BLOCK
    rule_triggered: str
    explanation: str


def init_db():
    COMPLIANCE_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(COMPLIANCE_DB)
    c = conn.cursor()
    c.execute("""
        CREATE TABLE IF NOT EXISTS rules (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country TEXT NOT NULL,
            rule_type TEXT NOT NULL,
            description TEXT NOT NULL,
            severity TEXT NOT NULL CHECK(severity IN ('BLOCK', 'FLAG', 'INFO'))
        )
    """)
    rules = [
        ("UK",  "audience",    "Ne pas cibler les moins de 18 ans avec des produits HFSS (High Fat Sugar Salt)", "BLOCK"),
        ("UK",  "claims",      "Pas de claims santé ou nutritionnels non approuvés par l'ASA", "BLOCK"),
        ("FR",  "claims",      "Pas de claims bien-être ou santé implicites sur boissons sucrées (loi Evin adaptée)", "BLOCK"),
        ("FR",  "transparency","Transparence publicité ciblée obligatoire (DSA)", "FLAG"),
        ("DE",  "comparison",  "Interdiction comparaison directe avec concurrents (UWG §6)", "BLOCK"),
        ("DE",  "claims",      "Pas de superlatifs non substantiés (UWG §5)", "FLAG"),
        ("US",  "claims",      "Tous les claims doivent être véridiques et substantiés (FTC guidelines)", "BLOCK"),
        ("US",  "endorsement", "Les témoignages doivent refléter des opinions sincères (FTC §255)", "FLAG"),
        ("JP",  "claims",      "Pas de claims santé implicites (Loi sur les transactions premium 景品表示法)", "BLOCK"),
        ("JP",  "comparison",  "Comparaisons avec concurrents déconseillées culturellement", "FLAG"),
        ("AU",  "audience",    "Restrictions marketing enfants (ARPA)", "BLOCK"),
        ("AU",  "claims",      "Claims doivent être substantiés (Australian Consumer Law)", "BLOCK"),
    ]
    c.executemany(
        "INSERT OR IGNORE INTO rules (country, rule_type, description, severity) VALUES (?,?,?,?)",
        rules,
    )
    conn.commit()
    conn.close()


def get_rules(country: str) -> list[dict]:
    conn = sqlite3.connect(COMPLIANCE_DB)
    c = conn.cursor()
    c.execute("SELECT rule_type, description, severity FROM rules WHERE country = ?", (country.upper(),))
    rows = c.fetchall()
    conn.close()
    return [{"type": r[0], "description": r[1], "severity": r[2]} for r in rows]


def check_compliance(country: str, content: str) -> ComplianceResult:
    rules = get_rules(country)
    if not rules:
        return ComplianceResult(
            country=country, content=content,
            status="PASS", rule_triggered="", explanation="Aucune règle définie pour ce pays."
        )

    rules_str = "\n".join(
        f"- [{r['severity']}] {r['type']}: {r['description']}" for r in rules
    )
    prompt = f"""Tu es un expert en conformité publicitaire internationale.

PAYS : {country}
CONTENU À VÉRIFIER :
\"\"\"{content}\"\"\"

RÈGLES APPLICABLES :
{rules_str}

Analyse ce contenu. Réponds UNIQUEMENT en JSON :
{{
  "status": "PASS",
  "rule_triggered": "",
  "explanation": "explication courte en français"
}}

status = PASS si aucune règle violée, FLAG si potentiellement concerné, BLOCK si violation claire."""

    result = None
    if GEMINI_API_KEY:
        try:
            client = genai.Client(api_key=GEMINI_API_KEY)
            _gemini_rate_limit()
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    http_options=types.HttpOptions(timeout=30000),
                ),
            )
            result = _parse_json_response(response.text)
        except Exception as e:
            print(f"[Compliance] Gemini erreur : {e}")

    if result is None:
        try:
            resp = requests.post(
                f"{OLLAMA_BASE_URL}/api/generate",
                json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
                timeout=120,
            )
            result = _parse_json_response(resp.json().get("response", ""))
        except Exception as e:
            print(f"[Compliance] Ollama erreur : {e}")

    if result is None:
        return ComplianceResult(
            country=country, content=content,
            status="FLAG", rule_triggered="check_failed",
            explanation="Vérification automatique impossible — révision humaine requise."
        )

    return ComplianceResult(
        country=country,
        content=content,
        status=result.get("status", "FLAG"),
        rule_triggered=result.get("rule_triggered", ""),
        explanation=result.get("explanation", ""),
    )

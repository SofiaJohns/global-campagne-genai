import time
import json
import requests
from dataclasses import dataclass
from typing import Optional

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL, OLLAMA_BASE_URL, OLLAMA_MODEL, GEMINI_RPM_LIMIT
from core.ingestion import CampaignBrief
from core.cultural_engine import CountryProfile


@dataclass
class CopyVariation:
    country: str
    format_name: str
    headline: str
    body: str
    cta: str
    char_count: int
    model_used: str
    headline_en: str = ""
    body_en: str = ""


_last_gemini_calls: list[float] = []
_gemini_unavailable: bool = False


def _gemini_rate_limit():
    now = time.time()
    window = [t for t in _last_gemini_calls if now - t < 60]
    if len(window) >= GEMINI_RPM_LIMIT:
        sleep_for = 60 - (now - window[0]) + 0.5
        time.sleep(sleep_for)
    _last_gemini_calls.clear()
    _last_gemini_calls.extend(window)
    _last_gemini_calls.append(time.time())


def _build_prompt(brief: CampaignBrief, profile: CountryProfile, format_name: str, compliance_feedback: str = "") -> str:
    max_chars = profile.copy_max_chars.get(format_name, 125)
    avoid_str = "\n".join(f"- {a}" for a in profile.avoid)
    prefs_str = "\n".join(f"- {p}" for p in profile.preferences)
    regulatory_str = "\n".join(f"- {r}" for r in profile.regulatory)

    # Climate/Geographical Context Integration
    from core.cultural_engine import COUNTRY_GEOGRAPHY
    geo = COUNTRY_GEOGRAPHY.get(profile.country, {})
    climate_info = ""
    if geo:
        hemisphere = geo.get("hemisphere")
        climate_zone = geo.get("climate_zone")
        coke_habits = geo.get("coke_habits")
        theme = brief.campaign_type.lower()
        seasonal_context = geo.get("seasonal_adaptation", {}).get(theme, "")
        
        climate_info = f"""
CONTEXTE GEOGRAPHIQUE & CLIMATIQUE DU PAYS :
- Hémisphère : {hemisphere} | Zone climatique : {climate_zone}
- Habitudes de consommation locale de Coca-Cola : {coke_habits}
- Adaptation saisonnière et visuelle pour la thématique '{theme}' : {seasonal_context}
"""

    needs_translation = profile.language.lower() != "en"
    translation_instruction = (
        "\n6. Pour chaque variation, fournis aussi une traduction anglaise fidèle dans `headline_en` et `body_en`"
        if needs_translation else ""
    )
    translation_fields = (
        '\n      "headline_en": "...",\n      "body_en": "...",'
        if needs_translation else ""
    )

    compliance_block = (
        f"\n\nATTENTION — REFUS DE COMPLIANCE PRÉCÉDENT :\n"
        f"La version précédente a été rejetée pour ce motif : {compliance_feedback}\n"
        f"Reécris ENTIÈREMENT les variations en évitant ce problème.\n"
    ) if compliance_feedback else ""

    return f"""Tu es un expert en publicité internationale pour Coca-Cola.{compliance_block}
{climate_info}


CAMPAGNE GLOBALE :
- Nom : {brief.name}
- Message global : {brief.global_message}
- Ton global : {brief.tone_global}
- Audience cible : {brief.target_audience}
- CTA global : {brief.cta}
- Éléments interdits : {', '.join(brief.forbidden_elements)}

MARCHÉ CIBLE : {profile.country} | Langue : {profile.language}
- Ton local : {profile.tone}
- Contexte local : {profile.local_context}
- Préférences culturelles :
{prefs_str}
- À éviter absolument :
{avoid_str}
- Contraintes réglementaires :
{regulatory_str}

FORMAT : {format_name} | Limite : {max_chars} caractères (headline + body + CTA combinés)

INSTRUCTIONS :
1. Génère 3 variations de copy distinctes, toutes en {profile.language}
2. Chaque variation : headline accrocheur + body court + CTA adapté localement
3. Respecte strictement la limite de {max_chars} caractères total par variation
4. Intègre subtilement les références culturelles locales
5. Ne jamais dépasser les contraintes réglementaires listées{translation_instruction}

Réponds UNIQUEMENT en JSON valide avec ce format :
{{
  "variations": [
    {{{translation_fields}
      "headline": "...",
      "body": "...",
      "cta": "..."
    }}
  ]
}}"""


def _parse_json_response(raw: str) -> Optional[dict]:
    raw = raw.strip()
    if raw.startswith("```"):
        parts = raw.split("```")
        raw = parts[1] if len(parts) > 1 else raw
        if raw.startswith("json"):
            raw = raw[4:]
    raw = raw.strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(raw[start:end])
            except Exception:
                pass
    return None


def _call_gemini(prompt: str) -> Optional[dict]:
    global _gemini_unavailable
    if not GEMINI_API_KEY or _gemini_unavailable:
        return None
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
        return _parse_json_response(response.text)
    except Exception as e:
        print(f"[Gemini] Erreur : {e}")
        _gemini_unavailable = True
        print("[Gemini] Circuit-breaker activé — Ollama utilisé pour la suite du run")
    return None


def _call_ollama(prompt: str) -> Optional[dict]:
    try:
        resp = requests.post(
            f"{OLLAMA_BASE_URL}/api/generate",
            json={"model": OLLAMA_MODEL, "prompt": prompt, "stream": False},
            timeout=120,
        )
        resp.raise_for_status()
        raw = resp.json().get("response", "")
        return _parse_json_response(raw)
    except Exception as e:
        print(f"[Ollama] Erreur : {e}")
    return None


def generate_copy(
    brief: CampaignBrief,
    profile: CountryProfile,
    format_name: str,
    compliance_feedback: str = "",
) -> list[CopyVariation]:
    prompt = _build_prompt(brief, profile, format_name, compliance_feedback)
    max_chars = profile.copy_max_chars.get(format_name, 125)

    result = _call_gemini(prompt)
    model_used = GEMINI_MODEL

    if result is None:
        print(f"[Copy] Gemini indisponible, fallback Ollama pour {profile.country}/{format_name}")
        result = _call_ollama(prompt)
        model_used = OLLAMA_MODEL

    if result is None or "variations" not in result:
        print(f"[Copy] Échec génération pour {profile.country}/{format_name}")
        return []

    variations = []
    for v in result["variations"]:
        combined = f"{v.get('headline','')} {v.get('body','')} {v.get('cta','')}".strip()
        if len(combined) > max_chars * 1.3:
            continue
        variations.append(CopyVariation(
            country=profile.country,
            format_name=format_name,
            headline=v.get("headline", ""),
            body=v.get("body", ""),
            cta=v.get("cta", ""),
            char_count=len(combined),
            model_used=model_used,
            headline_en=v.get("headline_en", ""),
            body_en=v.get("body_en", ""),
        ))

    return variations

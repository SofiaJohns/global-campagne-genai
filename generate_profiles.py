"""
Generate country profiles for top 50 Coca-Cola markets using Gemini.
Skips countries that already have a profile.
"""

import json
import time
import sys
from pathlib import Path

from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL, GEMINI_RPM_LIMIT

PROFILES_DIR = Path(__file__).parent / "data" / "country_profiles"

# Top 50 Coca-Cola markets — existing 5 will be skipped
MARKETS = [
    # Already done: FR, DE, UK, JP, US
    # Americas
    {"code": "MX", "name": "Mexico",     "language": "es"},
    {"code": "BR", "name": "Brazil",     "language": "pt"},
    {"code": "CA", "name": "Canada",     "language": "en"},
    {"code": "AR", "name": "Argentina",  "language": "es"},
    {"code": "CO", "name": "Colombia",   "language": "es"},
    {"code": "CL", "name": "Chile",      "language": "es"},
    {"code": "PE", "name": "Peru",       "language": "es"},
    # Europe
    {"code": "ES", "name": "Spain",      "language": "es"},
    {"code": "IT", "name": "Italy",      "language": "it"},
    {"code": "PL", "name": "Poland",     "language": "pl"},
    {"code": "RU", "name": "Russia",     "language": "ru"},
    {"code": "TR", "name": "Turkey",     "language": "tr"},
    {"code": "NL", "name": "Netherlands","language": "nl"},
    {"code": "BE", "name": "Belgium",    "language": "fr"},
    {"code": "PT", "name": "Portugal",   "language": "pt"},
    {"code": "SE", "name": "Sweden",     "language": "sv"},
    {"code": "NO", "name": "Norway",     "language": "no"},
    {"code": "DK", "name": "Denmark",    "language": "da"},
    {"code": "CH", "name": "Switzerland","language": "de"},
    {"code": "AT", "name": "Austria",    "language": "de"},
    {"code": "GR", "name": "Greece",     "language": "el"},
    {"code": "CZ", "name": "Czech Republic","language": "cs"},
    {"code": "HU", "name": "Hungary",   "language": "hu"},
    {"code": "RO", "name": "Romania",    "language": "ro"},
    # Asia-Pacific
    {"code": "CN", "name": "China",      "language": "zh"},
    {"code": "IN", "name": "India",      "language": "hi"},
    {"code": "AU", "name": "Australia",  "language": "en"},
    {"code": "KR", "name": "South Korea","language": "ko"},
    {"code": "ID", "name": "Indonesia",  "language": "id"},
    {"code": "TH", "name": "Thailand",   "language": "th"},
    {"code": "PH", "name": "Philippines","language": "tl"},
    {"code": "MY", "name": "Malaysia",   "language": "ms"},
    {"code": "SG", "name": "Singapore",  "language": "en"},
    {"code": "VN", "name": "Vietnam",    "language": "vi"},
    {"code": "NZ", "name": "New Zealand","language": "en"},
    {"code": "PK", "name": "Pakistan",   "language": "ur"},
    {"code": "TW", "name": "Taiwan",     "language": "zh"},
    {"code": "BD", "name": "Bangladesh", "language": "bn"},
    # Middle East / Africa
    {"code": "ZA", "name": "South Africa","language": "en"},
    {"code": "NG", "name": "Nigeria",    "language": "en"},
    {"code": "EG", "name": "Egypt",      "language": "ar"},
    {"code": "KE", "name": "Kenya",      "language": "sw"},
    {"code": "MA", "name": "Morocco",    "language": "fr"},
    {"code": "AE", "name": "UAE",        "language": "ar"},
    {"code": "SA", "name": "Saudi Arabia","language": "ar"},
    {"code": "GH", "name": "Ghana",      "language": "en"},
    {"code": "IL", "name": "Israel",     "language": "he"},
]

EXAMPLE_PROFILE = json.dumps({
    "country": "FR",
    "language": "fr",
    "tone": "direct, élégant, légèrement hédoniste",
    "avoid": ["superlatifs excessifs", "claims santé implicites", "comparaisons directes concurrents"],
    "preferences": ["convivialité", "plaisir partagé", "été méditerranéen", "terrasse"],
    "regulatory": ["pas de claims bien-être sur boissons sucrées (loi Evin adaptée)", "DSA transparence pub ciblée"],
    "local_context": "été = vacances, terrasse, apéro entre amis, mer, soleil du sud",
    "copy_max_chars": {
        "meta_1x1": 125,
        "meta_9x16": 90,
        "meta_1_91x1": 125,
        "tiktok_9x16": 60,
        "google_16x9": 90
    },
    "legal_mentions": "Coca-Cola est une marque déposée. À consommer avec modération."
}, ensure_ascii=False, indent=2)

PROMPT_TEMPLATE = """You are a cultural and regulatory expert for advertising in {name} ({code}).

Generate a Coca-Cola advertising cultural profile for {name} for a summer 2026 campaign.
The primary ad language is {language}.

Return ONLY valid JSON, no markdown, no explanation. Follow this exact structure:

{example}

Rules:
- "country" must be the 2-letter ISO code: {code}
- "language" must be the ISO 639-1 code: {language}
- "tone": 3-5 adjectives describing local advertising tone
- "avoid": 3-5 things to avoid in ads for this market (cultural taboos, regulatory limits)
- "preferences": 3-5 themes that resonate with {name} audiences in summer
- "regulatory": 2-4 real advertising regulations applicable to sugary drinks in {name}
- "local_context": one sentence describing summer cultural context in {name} (festivals, traditions, climate)
- "copy_max_chars": keep exactly these keys with appropriate character limits for the language (shorter for CJK/Arabic scripts)
- "legal_mentions": standard legal disclaimer in {language} for Coca-Cola ads

Respond with JSON only."""


_last_calls: list[float] = []

def _rate_limit():
    now = time.time()
    window = [t for t in _last_calls if now - t < 60]
    if len(window) >= GEMINI_RPM_LIMIT:
        wait = 60 - (now - window[0]) + 1
        print(f"  [rate limit] attente {wait:.1f}s...")
        time.sleep(wait)
    _last_calls.clear()
    _last_calls.extend(window)
    _last_calls.append(time.time())


def generate_profile(client: genai.Client, market: dict) -> dict | None:
    prompt = PROMPT_TEMPLATE.format(
        name=market["name"],
        code=market["code"],
        language=market["language"],
        example=EXAMPLE_PROFILE,
    )
    _rate_limit()
    for attempt in range(3):
        try:
            response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(
                    temperature=0.3,
                    response_mime_type="application/json",
                ),
            )
            text = response.text.strip()
            if text.startswith("```"):
                text = text.split("```")[1]
                if text.startswith("json"):
                    text = text[4:]
            return json.loads(text)
        except Exception as e:
            msg = str(e)
            if "429" in msg or "RESOURCE_EXHAUSTED" in msg:
                wait = 65
                import re
                m = re.search(r"retryDelay.*?(\d+)s", msg)
                if m:
                    wait = int(m.group(1)) + 5
                print(f"  [429] quota — attente {wait}s (tentative {attempt+1}/3)...")
                time.sleep(wait)
            else:
                print(f"  [erreur] {market['code']}: {e}")
                return None
    print(f"  [échec] {market['code']}: quota épuisé après 3 tentatives")
    return None


def main():
    if not GEMINI_API_KEY:
        print("GEMINI_API_KEY manquante")
        sys.exit(1)

    client = genai.Client(api_key=GEMINI_API_KEY)
    PROFILES_DIR.mkdir(parents=True, exist_ok=True)

    to_generate = [m for m in MARKETS if not (PROFILES_DIR / f"{m['code']}.json").exists()]
    print(f"{len(to_generate)} profils à générer (sur {len(MARKETS)} marchés)\n")

    ok, fail = 0, 0
    for i, market in enumerate(to_generate, 1):
        print(f"[{i}/{len(to_generate)}] {market['code']} — {market['name']}...")
        profile = generate_profile(client, market)
        if profile:
            out = PROFILES_DIR / f"{market['code']}.json"
            out.write_text(json.dumps(profile, ensure_ascii=False, indent=2))
            print(f"  ✓ sauvegardé ({out.name})")
            ok += 1
        else:
            fail += 1

    print(f"\nTerminé : {ok} générés, {fail} échecs")

    # Print the full list of available markets
    all_profiles = sorted(p.stem for p in PROFILES_DIR.glob("*.json"))
    print(f"\nMarchés disponibles ({len(all_profiles)}) :")
    print(",".join(all_profiles))


if __name__ == "__main__":
    main()

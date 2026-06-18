import json
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
from config import COUNTRY_PROFILES_DIR


@dataclass
class CountryProfile:
    country: str
    language: str
    tone: str
    avoid: list[str]
    preferences: list[str]
    regulatory: list[str]
    local_context: str
    copy_max_chars: dict[str, int]
    legal_mentions: str


def load_country_profile(country_code: str) -> CountryProfile:
    path = COUNTRY_PROFILES_DIR / f"{country_code.upper()}.json"
    if not path.exists():
        raise FileNotFoundError(f"Profil pays introuvable : {country_code} ({path})")

    with open(path) as f:
        data = json.load(f)

    return CountryProfile(
        country=data["country"],
        language=data["language"],
        tone=data["tone"],
        avoid=data.get("avoid", []),
        preferences=data.get("preferences", []),
        regulatory=data.get("regulatory", []),
        local_context=data.get("local_context", ""),
        copy_max_chars=data.get("copy_max_chars", {}),
        legal_mentions=data.get("legal_mentions", ""),
    )


def list_available_countries() -> list[str]:
    return [p.stem for p in COUNTRY_PROFILES_DIR.glob("*.json")]


COUNTRY_GEOGRAPHY = {
    "FR": {
        "hemisphere": "Nord",
        "climate_zone": "Tempéré",
        "coke_habits": "Consommé très frais en terrasse de café ou lors d'un apéritif décontracté entre amis. En hiver, associé aux repas familiaux chaleureux de Noël.",
        "seasonal_adaptation": {
            "summer": "Ambiance estivale de terrasse, soleil chaud, détente, vacances, terrasse à Paris ou plages du Sud de la France.",
            "christmas": "Ambiance hivernale cocooning en intérieur (feu de cheminée, table festive, sapin décoré, fenêtres givrées)."
        }
    },
    "US": {
        "hemisphere": "Nord",
        "climate_zone": "Tempéré/Subtropical",
        "coke_habits": "Servi en grand format avec beaucoup de glaçons dans un verre. Accompagne les barbecues (BBQ) dans le jardin en été et les repas de fête en hiver (Thanksgiving, Noël).",
        "seasonal_adaptation": {
            "summer": "Barbecue américain typique en extérieur dans un jardin verdoyant sous un soleil éclatant, ambiance détendue.",
            "christmas": "Ambiance festive de Noël en intérieur, grande cheminée chaleureuse, chaussettes suspendues, lumières, sapin géant."
        }
    },
    "JP": {
        "hemisphere": "Nord",
        "climate_zone": "Tempéré",
        "coke_habits": "Consommé froid dans des canettes de distributeurs automatiques de rue. En été, bu lors des festivals traditionnels (Matsuri) sous les feux d'artifice (Hanabi) ou près des sanctuaires. En hiver, lié au rituel de Noël (poulet frit et repas de fête). Esthétique visuelle épurée.",
        "seasonal_adaptation": {
            "summer": "Festival d'été japonais (Matsuri) avec lanternes en papier, yukatas traditionnels et feux d'artifice (Hanabi) dans la nuit d'été.",
            "christmas": "Ambiance urbaine de Tokyo illuminée pour l'hiver, décorations modernes et chaleureuses, ambiance festive de fin d'année."
        }
    },
    "DE": {
        "hemisphere": "Nord",
        "climate_zone": "Tempéré",
        "coke_habits": "Se boit très frais lors d'un barbecue de quartier dans un parc public ou dans un Biergarten ombragé en été. En hiver, associé aux repas familiaux chaleureux.",
        "seasonal_adaptation": {
            "summer": "Barbecue convivial en plein air dans un parc public verdoyant sous le soleil chaud d'été.",
            "christmas": "Décoration hivernale rustique en intérieur, chalet de bois, ambiance chaleureuse et réconfortante de repas de fête."
        }
    },
    "UK": {
        "hemisphere": "Nord",
        "climate_zone": "Tempéré (océanique)",
        "coke_habits": "Consommé frais dans un pub garden ensoleillé ou lors d'un pique-nique au parc en été. En hiver, lié aux traditions chaleureuses dans les pubs de quartier ou à la maison (crackers, pull tricoté de Noël).",
        "seasonal_adaptation": {
            "summer": "Ambiance de jardin de pub anglais typique sous le soleil d'été, pelouse verdoyante.",
            "christmas": "Intérieur chaleureux de pub traditionnel anglais avec feu de cheminée, décorations de Noël classiques."
        }
    },
    "AU": {
        "hemisphere": "Sud",
        "climate_zone": "Tempéré/Aride",
        "coke_habits": "Se boit ultra-frais pour lutter contre les fortes chaleurs. Fait marquant : Noël se fête en plein été sous un soleil de plomb ! Barbecues de fruits de mer sur la plage (comme Bondi Beach) en maillot de bain.",
        "seasonal_adaptation": {
            "summer": "Ambiance de vacances d'été à la plage sous un soleil de plomb (surf, pique-nique estival, sable fin).",
            "christmas": "Noël d'été très chaud sous le soleil d'Australie à la plage (barbecue sur le sable, maillots de bain, bonnets de Noël, surf, fraîcheur glacée)."
        }
    },
    "BR": {
        "hemisphere": "Sud",
        "climate_zone": "Tropical/Équatorial",
        "coke_habits": "Consommé glacé ('estupidamente gelada') toute l'année pour se rafraîchir. Très lié au football, aux barbecues en plein air (churrasco) et à la plage (Copacabana). Noël se fête sous une chaleur tropicale.",
        "seasonal_adaptation": {
            "summer": "Ambiance de plage ensoleillée de Rio de Janeiro, football sur le sable, musique et fête en plein air.",
            "christmas": "Noël sous les tropiques, réunion festive en plein air en soirée avec décorations lumineuses festives sous les palmiers."
        }
    }
}


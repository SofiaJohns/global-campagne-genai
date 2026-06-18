"""
Image & Video generation — Pulse by Coca-Cola pipeline.

Priority order:
  Images : Imagen 4.0 Fast (Gemini API) → diffusers MPS (local fallback)
  Video  : Veo 3.0 Fast (Gemini API)
"""

import base64
import time
import json
import requests
from pathlib import Path
from dataclasses import dataclass
from typing import Optional

from config import (
    GEMINI_API_KEY, FORMATS,
    SD_MODEL_ID, CONTROLNET_MODEL_ID,
)

IMAGEN_MODEL = "imagen-4.0-fast-generate-001"
VEO_MODEL = "veo-3.0-fast-generate-001"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"
LOGO_SOURCE_PATH = Path(__file__).resolve().parents[1] / "data" / "coca-cola-logo.png"


@dataclass
class GeneratedImage:
    path: Path
    source: str  # "imagen" | "diffusers"
    prompt_used: str


@dataclass
class GeneratedVideo:
    path: Path
    source: str  # "veo3"
    prompt_used: str
    duration_seconds: int


# Compact English scene keywords per country+theme — stays within SDXL 77-token budget
_SCENE_KEYWORDS: dict[str, dict[str, str]] = {
    "FR": {
        "summer": "Paris cafe terrace, sunny summer, friends relaxing outdoors",
        "christmas": "cozy French living room, Christmas tree, fireplace glow",
    },
    "US": {
        "summer": "American backyard BBQ, sunny summer, green lawn, relaxed",
        "christmas": "festive Christmas living room, fireplace, stockings, warm",
    },
    "JP": {
        "summer": "Japanese summer Matsuri festival, paper lanterns, yukata, fireworks night",
        "christmas": "Tokyo city lights winter, modern festive decorations, warm glow",
    },
    "DE": {
        "summer": "outdoor park BBQ, sunny summer, Biergarten, friends",
        "christmas": "rustic wooden chalet interior, Christmas warmth, cozy",
    },
    "UK": {
        "summer": "English pub garden, sunny afternoon, green lawn, relaxed",
        "christmas": "traditional pub interior, fireplace, Christmas decorations",
    },
    "AU": {
        "summer": "Australian beach summer, surf, sunlight, sand, outdoor fun",
        "christmas": "sunny beach Christmas, surfboard, Santa hat, palm trees",
    },
    "BR": {
        "summer": "Rio de Janeiro beach, football on sand, outdoor music party",
        "christmas": "tropical outdoor night party, festive lights, palm trees",
    },
    "IN": {
        "summer": "vibrant Indian outdoor festival, colorful, summer celebration",
    },
    "CN": {
        "summer": "modern Chinese city rooftop, summer evening, young adults",
        "lunarnewyear": "Lunar New Year red lanterns, gold decorations, celebration",
    },
    "KR": {
        "summer": "Seoul rooftop party, city skyline, summer night, K-pop energy",
    },
    "MX": {
        "summer": "Mexico outdoor fiesta, colorful, sunny, street party",
    },
    "ZA": {
        "summer": "South Africa outdoor braai, sunset, savanna landscape",
    },
    "NG": {
        "summer": "Lagos outdoor celebration, vibrant, colorful, sunny",
    },
}

_GENERIC_SCENE_KEYWORDS: dict[str, str] = {
    "summer": "sunny outdoor terrace, golden hour, summer party, young adults",
    "christmas": "cozy indoor Christmas, fireplace, warm festive lights",
    "worldcup": "football fan zone, stadium energy, red flags, crowd excitement",
    "olympics": "sports victory celebration, stadium lights, gold red accent",
    "music": "outdoor music festival, neon lights, crowd energy",
    "gaming": "gaming room, red LED lights, e-sports energy",
    "movienight": "cozy home cinema, TV glow, popcorn, warm light",
    "springpicnic": "spring park picnic, cherry blossoms, fresh morning light",
    "halloween": "Halloween evening, pumpkins, candlelight, autumn leaves",
    "lunarnewyear": "Lunar New Year, red lanterns, gold decorations, celebration",
    "backtoschool": "back to school campus, late summer sun, youthful energy",
    "valentines": "romantic candlelit dinner, red roses, intimate warm light",
}


def _build_image_prompt(
    country: str,
    format_name: str,
    local_context: str,
    preferences: list[str],
    campaign_message: str,
    theme: str = "summer",
    compact: bool = False,
) -> str:
    theme_lower = theme.lower()

    # Country-specific compact scene first, fallback to generic
    scene_kw = (
        _SCENE_KEYWORDS.get(country, {}).get(theme_lower)
        or _GENERIC_SCENE_KEYWORDS.get(theme_lower)
        or "sunny outdoor terrace, summer, golden hour"
    )

    if compact:
        # SDXL CLIP is 77-token hard limit — bottle first so it survives truncation
        return (
            f"Cola bottle with ice, condensation, dark amber liquid, clear glass, no text. "
            f"{scene_kw}. Photorealistic, sharp focus, warm light, editorial quality."
        )

    # Full prompt for Imagen/HuggingFace (no token limit)
    prefs_str = ", ".join(preferences[:2]) if preferences else ""
    cultural_hint = f" {prefs_str}." if prefs_str else ""
    return (
        f"Lifestyle photograph: {scene_kw}.{cultural_hint} "
        f"A glass bottle of cola with ice on a table in the foreground, "
        f"condensation droplets visible, dark amber liquid inside clear glass bottle, no logos, no text on bottle. "
        f"Young adults 18-35 sharing a joyful moment in the background. "
        f"Photorealistic, editorial quality, warm golden light, vibrant colors, sharp focus, cinematic depth of field."
    )




def _make_transparent_logo_variant(color: tuple[int, int, int, int]):
    """Create a clean transparent logo from the local red logo asset."""
    from PIL import Image

    logo = Image.open(LOGO_SOURCE_PATH).convert("RGBA")
    pixels = logo.load()
    width, height = logo.size

    min_x, min_y = width, height
    max_x, max_y = 0, 0

    for y in range(height):
        for x in range(width):
            r, g, b, a = pixels[x, y]
            is_logo_pixel = a > 0 and r > 140 and g < 80 and b < 80
            if is_logo_pixel:
                pixels[x, y] = color
                min_x, min_y = min(min_x, x), min(min_y, y)
                max_x, max_y = max(max_x, x), max(max_y, y)
            else:
                pixels[x, y] = (255, 255, 255, 0)

    if min_x >= max_x or min_y >= max_y:
        return None

    padding = 8
    return logo.crop((
        max(min_x - padding, 0),
        max(min_y - padding, 0),
        min(max_x + padding, width),
        min(max_y + padding, height),
    ))


def _logo_variant_for_region(image, box: tuple[int, int, int, int]) -> str:
    crop = image.crop(box)
    luminance = crop.convert("L").resize((1, 1)).getpixel((0, 0))
    return "red" if luminance > 145 else "white"


def _choose_logo_box(image, logo_size: tuple[int, int]) -> tuple[int, int, int, int]:
    from PIL import ImageStat

    width, height = image.size
    logo_w, logo_h = logo_size
    margin = int(width * 0.045)
    candidates = [
        (margin, margin),
        (width - logo_w - margin, margin),
        ((width - logo_w) // 2, margin),
        (margin, height - logo_h - margin),
        (width - logo_w - margin, height - logo_h - margin),
    ]

    best_box = None
    best_score = None
    for x, y in candidates:
        box = (x, y, x + logo_w, y + logo_h)
        crop = image.crop(box).convert("L")
        stat = ImageStat.Stat(crop)
        luminance = stat.mean[0]
        texture = stat.stddev[0]
        edge_penalty = 18 if 80 < luminance < 175 else 0
        score = texture + edge_penalty
        if best_score is None or score < best_score:
            best_score = score
            best_box = box

    return best_box


def _apply_official_logo(image_path: Path, product_focus: str = "Coca-Cola Original Taste") -> bool:
    logo_dir = Path(__file__).resolve().parents[1] / "pulse-by-coca-cola" / "frontend" / "logo"
    white_path = logo_dir / "logo-cocacola-white.png"
    black_path = logo_dir / "logo-cocacola-black.png"
    light_path = logo_dir / "logo-cocacola-light.png"
    pastille_path = logo_dir / "loco-cocacola-limited.png"

    use_official = (
        white_path.exists() and
        black_path.exists() and
        light_path.exists() and
        pastille_path.exists()
    )

    try:
        from PIL import Image

        base = Image.open(image_path).convert("RGBA")
        width, height = base.size

        if use_official:
            print(f"[Logo] Utilisation des logos officiels sans modification.")
            if "light" in product_focus.lower():
                logo_file = light_path
            else:
                # Use a temp size of 20% width for positioning
                temp_w = int(width * 0.20)
                temp_h = temp_w
                box = _choose_logo_box(base, (temp_w, temp_h))
                
                crop = base.crop(box)
                luminance = crop.convert("L").resize((1, 1)).getpixel((0, 0))
                
                if luminance <= 135:
                    logo_file = white_path
                else:
                    logo_file = pastille_path

            logo = Image.open(logo_file).convert("RGBA")
            target_width = int(width * 0.20)
            target_height = int(target_width * logo.height / logo.width)
            box = _choose_logo_box(base, (target_width, target_height))
        else:
            print(f"[Logo] Logos officiels introuvables. Utilisation du fallback dynamique.")
            if not LOGO_SOURCE_PATH.exists():
                print(f"[Logo] Asset introuvable : {LOGO_SOURCE_PATH}")
                return False

            seed_logo = _make_transparent_logo_variant((244, 0, 9, 255))
            if seed_logo is None:
                return False

            target_width = int(width * 0.20)
            target_height = int(target_width * seed_logo.height / seed_logo.width)
            box = _choose_logo_box(base, (target_width, target_height))

            variant = _logo_variant_for_region(base, box)
            color = {
                "red": (244, 0, 9, 255),
                "white": (255, 255, 255, 255),
                "black": (0, 0, 0, 255),
            }[variant]
            logo = _make_transparent_logo_variant(color)
            if logo is None:
                return False

        logo = logo.resize((target_width, target_height), Image.Resampling.LANCZOS)
        x, y, _, _ = box
        base.alpha_composite(logo, (x, y))
        base.convert("RGB").save(image_path, "PNG", optimize=True)
        return True
    except Exception as e:
        print(f"[Logo] Erreur overlay : {e}")
        return False


def _generate_imagen(prompt: str, output_path: Path, aspect_ratio: str = "1:1") -> Optional[Path]:
    global _imagen_unavailable
    if not GEMINI_API_KEY or _imagen_unavailable:
        return None
    try:
        url = f"{GEMINI_API_BASE}/models/{IMAGEN_MODEL}:predict?key={GEMINI_API_KEY}"
        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {
                "sampleCount": 1,
                "aspectRatio": aspect_ratio,
                "safetyFilterLevel": "BLOCK_ONLY_HIGH",
                "personGeneration": "ALLOW_ADULT",
            }
        }
        resp = requests.post(url, json=payload, timeout=60)
        if resp.status_code == 400:
            _imagen_unavailable = True
            print(f"[Imagen] Plan gratuit détecté — Imagen désactivé pour ce run")
            return None
        resp.raise_for_status()
        data = resp.json()

        predictions = data.get("predictions", [])
        if not predictions:
            print(f"[Imagen] Aucune image retournée")
            return None

        img_b64 = predictions[0].get("bytesBase64Encoded", "")
        if not img_b64:
            return None

        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(base64.b64decode(img_b64))
        return output_path

    except Exception as e:
        print(f"[Imagen] Erreur : {e}")
        return None


# HuggingFace FLUX désactivé — quota gratuit épuisé.
# Réactiver quand les crédits sont rechargés : mettre HF_ENABLED = True
HF_ENABLED = False
HF_API_URL = "https://router.huggingface.co/hf-inference/models/runwayml/stable-diffusion-v1-5"


def _generate_hf_inference(prompt: str, output_path: Path) -> Optional[Path]:
    import os
    import random
    from dotenv import load_dotenv
    load_dotenv()
    token = os.environ.get("HF_TOKEN", "")
    if not token:
        print("[HF] HF_TOKEN absent — ajout dans .env requis")
        return None
    try:
        seed = random.randint(0, 999999)
        resp = requests.post(
            HF_API_URL,
            headers={"Authorization": f"Bearer {token}"},
            json={
                "inputs": prompt,
                "parameters": {
                    "seed": seed
                },
                "options": {
                    "use_cache": False,
                    "wait_for_model": True
                }
            },
            timeout=120,
        )
        resp.raise_for_status()
        content = resp.content
        if len(content) < 1000:
            print(f"[HF] Réponse trop petite ({len(content)} bytes)")
            return None
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_bytes(content)
        return output_path
    except Exception as e:
        print(f"[HF] Erreur : {e}")
        return None


_diffusers_pipe = None
_imagen_unavailable = False  # circuit-breaker: skip Imagen after first 400/plan error

def _generate_diffusers_mps(prompt: str, output_path: Path, size: tuple[int, int]) -> Optional[Path]:
    global _diffusers_pipe
    try:
        import torch
        from diffusers import StableDiffusionXLPipeline

        device = "mps" if torch.backends.mps.is_available() else "cpu"
        dtype = torch.float32 if device == "mps" else torch.float16

        if _diffusers_pipe is None:
            print(f"[diffusers] Chargement initial de SDXL sur {device} (sera conservé en cache)...")
            _diffusers_pipe = StableDiffusionXLPipeline.from_pretrained(
                SD_MODEL_ID,
                torch_dtype=dtype,
                use_safetensors=True,
            ).to(device)
            _diffusers_pipe.enable_attention_slicing()
        else:
            print(f"[diffusers] Utilisation du modèle SDXL en cache sur {device}")

        w, h = size
        max_dim = 512
        if w > h:
            target_w = min(w, max_dim)
            target_h = int(target_w * h / w)
        else:
            target_h = min(h, max_dim)
            target_w = int(target_h * w / h)

        target_w = (target_w // 8) * 8
        target_h = (target_h // 8) * 8

        image = _diffusers_pipe(
            prompt=prompt,
            negative_prompt=(
                "green bottle, green glass, deformed bottle, distorted shape, "
                "blurry, low quality, text, watermark, logo, nsfw, "
                "cartoon, illustration, painting, unrealistic"
            ),
            width=target_w,
            height=target_h,
            num_inference_steps=40,
            guidance_scale=8.0,
        ).images[0]

        if (w, h) != (target_w, target_h):
            image = image.resize((w, h))

        output_path.parent.mkdir(parents=True, exist_ok=True)
        image.save(output_path, "PNG", optimize=True)

        # Explicitly clean memory to prevent MPS VRAM memory leaks and swaps
        import gc
        gc.collect()
        if device == "mps":
            torch.mps.empty_cache()

        return output_path

    except ImportError:
        print("[diffusers] Non installé — skip image gen locale")
        return None
    except Exception as e:
        print(f"[diffusers] Erreur : {e}")
        return None


def _format_to_aspect_ratio(format_name: str) -> str:
    ratio_map = {
        "meta_1x1":    "1:1",
        "meta_9x16":   "9:16",
        "meta_1_91x1": "16:9",
        "tiktok_9x16": "9:16",
        "google_16x9": "16:9",
    }
    return ratio_map.get(format_name, "1:1")


def generate_image(
    country: str,
    format_name: str,
    local_context: str,
    preferences: list[str],
    campaign_message: str,
    output_path: Path,
    product_focus: str = "Coca-Cola Original Taste",
    theme: str = "summer"
) -> Optional[GeneratedImage]:
    size = FORMATS.get(format_name, (1080, 1080))
    aspect_ratio = _format_to_aspect_ratio(format_name)

    # Priority: Imagen 4.0 (Gemini API) → HuggingFace FLUX → diffusers MPS (local)
    if GEMINI_API_KEY:
        prompt = _build_image_prompt(country, format_name, local_context, preferences, campaign_message, theme=theme, compact=False)
        print(f"[ImageGen] Imagen 4.0 pour {country}/{format_name}...")
        result = _generate_imagen(prompt, output_path, aspect_ratio)
        if result:
            _apply_official_logo(result, product_focus)
            return GeneratedImage(path=result, source="imagen4_logo_overlay", prompt_used=prompt)
        print(f"[ImageGen] Imagen indisponible, fallback suivant...")

    if HF_ENABLED:
        prompt = _build_image_prompt(country, format_name, local_context, preferences, campaign_message, theme=theme, compact=False)
        print(f"[ImageGen] HuggingFace FLUX pour {country}/{format_name}...")
        result = _generate_hf_inference(prompt, output_path)
        if result:
            _apply_official_logo(result, product_focus)
            return GeneratedImage(path=result, source="hf_flux_logo_overlay", prompt_used=prompt)
        print(f"[ImageGen] HuggingFace indisponible, fallback diffusers MPS...")

    # SDXL compact prompt — CLIP tokenizer limit 77 tokens, must stay under
    prompt = _build_image_prompt(country, format_name, local_context, preferences, campaign_message, theme=theme, compact=True)
    print(f"[ImageGen] Diffusers MPS (local) pour {country}/{format_name}...")
    result = _generate_diffusers_mps(prompt, output_path, size)
    if result:
        _apply_official_logo(result, product_focus)
        return GeneratedImage(path=result, source="diffusers_mps_logo_overlay", prompt_used=prompt)

    print(f"[ImageGen] Échec génération image pour {country}/{format_name}")
    return None


def _build_video_prompt(
    country: str,
    local_context: str,
    headline: str,
    campaign_message: str,
) -> str:
    return (
        f"Short cinematic video ad, 8 seconds, Coca-Cola brand aesthetic. "
        f"Market: {country}. Setting: {local_context}. "
        f"Story: {headline}. Theme: {campaign_message}. "
        f"Warm golden light, editorial photography style, no logos visible. "
        f"Vertical 9:16 format, smooth camera movement, lifestyle brand feel."
    )


def generate_video(
    country: str,
    local_context: str,
    headline: str,
    campaign_message: str,
    output_path: Path,
    duration_seconds: int = 8,
) -> Optional[GeneratedVideo]:
    if not GEMINI_API_KEY:
        return None

    prompt = _build_video_prompt(country, local_context, headline, campaign_message)

    try:
        url = f"{GEMINI_API_BASE}/models/{VEO_MODEL}:predictLongRunning?key={GEMINI_API_KEY}"
        payload = {
            "instances": [{"prompt": prompt}],
            "parameters": {
                "aspectRatio": "9:16",
                "durationSeconds": duration_seconds,
                "sampleCount": 1,
            }
        }
        resp = requests.post(url, json=payload, timeout=30)
        resp.raise_for_status()
        operation = resp.json()
        op_name = operation.get("name", "")

        if not op_name:
            print("[Veo3] Opération non créée")
            return None

        print(f"[Veo3] Opération lancée : {op_name}")
        print(f"[Veo3] Polling résultat (peut prendre 2-5 min)...")

        poll_url = f"{GEMINI_API_BASE}/{op_name}?key={GEMINI_API_KEY}"
        max_attempts = 40
        for attempt in range(max_attempts):
            time.sleep(15)
            poll = requests.get(poll_url, timeout=30)
            poll.raise_for_status()
            poll_data = poll.json()

            if poll_data.get("done"):
                response = poll_data.get("response", {})
                predictions = response.get("predictions", [])
                if not predictions:
                    print("[Veo3] Aucune vidéo dans la réponse")
                    return None

                video_b64 = predictions[0].get("bytesBase64Encoded", "")
                mime_type = predictions[0].get("mimeType", "video/mp4")
                ext = "mp4" if "mp4" in mime_type else "webm"
                video_path = output_path.with_suffix(f".{ext}")

                video_path.parent.mkdir(parents=True, exist_ok=True)
                video_path.write_bytes(base64.b64decode(video_b64))
                print(f"[Veo3] Vidéo générée : {video_path}")
                return GeneratedVideo(
                    path=video_path,
                    source="veo3",
                    prompt_used=prompt,
                    duration_seconds=duration_seconds,
                )

            print(f"[Veo3] En attente... ({attempt + 1}/{max_attempts})")

        print("[Veo3] Timeout — vidéo non générée dans les délais")
        return None

    except Exception as e:
        print(f"[Veo3] Erreur : {e}")
        return None

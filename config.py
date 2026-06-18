import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

BASE_DIR = Path(__file__).parent
DATA_DIR = BASE_DIR / "data"
CAMPAIGNS_DIR = BASE_DIR / "campaigns"
OUTPUT_DIR = BASE_DIR / "output"
MODELS_DIR = BASE_DIR / "models"

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-flash-lite-latest"
OLLAMA_MODEL = "gpt-oss:20b"
OLLAMA_BASE_URL = "http://localhost:11434"

SD_MODEL_ID = "stabilityai/stable-diffusion-xl-base-1.0"
CONTROLNET_MODEL_ID = "diffusers/controlnet-canny-sdxl-1.0"

CLIP_MODEL_ID = "openai/clip-vit-large-patch14"
BRAND_GUARDIAN_THRESHOLD = 0.85
BRAND_GUARDIAN_REVIEW_THRESHOLD = 0.70

COMPLIANCE_DB = DATA_DIR / "compliance_rules.db"
BRAND_SPEC = DATA_DIR / "brand_spec.json"
COUNTRY_PROFILES_DIR = DATA_DIR / "country_profiles"

FORMATS = {
    "meta_1x1":    (1080, 1080),
    "meta_9x16":   (1080, 1920),
    "meta_1_91x1": (1200, 628),
    "tiktok_9x16": (1080, 1920),
    "google_16x9": (1200, 628),
}

GEMINI_RPM_LIMIT = 15
GEMINI_RPD_LIMIT = 1500

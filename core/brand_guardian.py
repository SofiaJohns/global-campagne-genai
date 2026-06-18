import json
from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import numpy as np

from config import BRAND_SPEC, CLIP_MODEL_ID, BRAND_GUARDIAN_THRESHOLD, BRAND_GUARDIAN_REVIEW_THRESHOLD

_clip_model = None
_clip_processor = None


def _load_clip():
    global _clip_model, _clip_processor
    if _clip_model is None:
        import torch
        from transformers import CLIPModel, CLIPProcessor
        device = "mps" if torch.backends.mps.is_available() else "cpu"
        print(f"[BrandGuardian] Chargement CLIP sur {device}...")
        _clip_processor = CLIPProcessor.from_pretrained(CLIP_MODEL_ID)
        _clip_model = CLIPModel.from_pretrained(CLIP_MODEL_ID).to(device)
        _clip_model.eval()
    return _clip_model, _clip_processor


@dataclass
class BrandScore:
    image_path: Path
    clip_similarity: float
    dominant_color_match: bool
    status: str  # PASS / REVIEW / REJECT
    details: dict


def _hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    return tuple(int(hex_color[i:i+2], 16) for i in (0, 2, 4))


def _check_dominant_color(image_path: Path, brand_spec: dict) -> bool:
    from PIL import Image
    img = Image.open(image_path).convert("RGB").resize((100, 100))
    pixels = np.array(img).reshape(-1, 3)
    primary = np.array(_hex_to_rgb(brand_spec["primary_color_hex"]))
    tolerance = brand_spec.get("color_tolerance", 15)
    distances = np.linalg.norm(pixels - primary, axis=1)
    match_ratio = (distances < tolerance).sum() / len(pixels)
    return match_ratio > 0.05


def _clip_similarity(reference_path: Path, candidate_path: Path) -> float:
    import torch
    from PIL import Image

    model, processor = _load_clip()
    device = next(model.parameters()).device

    ref_img = Image.open(reference_path).convert("RGB")
    cand_img = Image.open(candidate_path).convert("RGB")

    inputs = processor(images=[ref_img, cand_img], return_tensors="pt", padding=True)
    inputs = {k: v.to(device) for k, v in inputs.items()}

    with torch.no_grad():
        features = model.get_image_features(**inputs)
        features = features / features.norm(dim=-1, keepdim=True)

    similarity = (features[0] @ features[1]).item()
    return float(similarity)


def score_image(
    candidate_path: Path,
    reference_path: Optional[Path],
    brand_spec_path: Path = BRAND_SPEC,
) -> BrandScore:
    with open(brand_spec_path) as f:
        brand_spec = json.load(f)

    color_match = _check_dominant_color(candidate_path, brand_spec)

    if reference_path and reference_path.exists():
        similarity = _clip_similarity(reference_path, candidate_path)
    else:
        similarity = 1.0

    if similarity >= BRAND_GUARDIAN_THRESHOLD and color_match:
        status = "PASS"
    elif similarity >= BRAND_GUARDIAN_REVIEW_THRESHOLD:
        status = "REVIEW"
    else:
        status = "REJECT"

    return BrandScore(
        image_path=candidate_path,
        clip_similarity=round(similarity, 4),
        dominant_color_match=color_match,
        status=status,
        details={
            "clip_threshold": BRAND_GUARDIAN_THRESHOLD,
            "review_threshold": BRAND_GUARDIAN_REVIEW_THRESHOLD,
            "color_checked": brand_spec["primary_color_hex"],
        },
    )

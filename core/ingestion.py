import json
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class CampaignBrief:
    name: str
    campaign_type: str
    global_message: str
    tone_global: str
    target_audience: str
    key_visuals: list[str]
    forbidden_elements: list[str]
    cta: str
    assets_dir: Path
    master_image: Optional[Path] = None
    extra: dict = field(default_factory=dict)


def load_brief(campaign_dir: Path) -> CampaignBrief:
    brief_path = campaign_dir / "brief.json"
    if not brief_path.exists():
        raise FileNotFoundError(f"brief.json introuvable dans {campaign_dir}")

    with open(brief_path) as f:
        data = json.load(f)

    assets_dir = campaign_dir / "assets"
    master_image = None
    if assets_dir.exists():
        for ext in ("*.jpg", "*.jpeg", "*.png", "*.webp"):
            candidates = list(assets_dir.glob(ext))
            if candidates:
                master_image = candidates[0]
                break

    return CampaignBrief(
        name=data["name"],
        campaign_type=data["campaign_type"],
        global_message=data["global_message"],
        tone_global=data["tone_global"],
        target_audience=data["target_audience"],
        key_visuals=data.get("key_visuals", []),
        forbidden_elements=data.get("forbidden_elements", []),
        cta=data["cta"],
        assets_dir=assets_dir,
        master_image=master_image,
        extra=data.get("extra", {}),
    )

from pathlib import Path
from PIL import Image, ImageOps
from config import FORMATS


def resize_to_format(source_path: Path, output_path: Path, format_name: str) -> Path:
    if format_name not in FORMATS:
        raise ValueError(f"Format inconnu : {format_name}. Disponibles : {list(FORMATS.keys())}")

    target_w, target_h = FORMATS[format_name]
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(source_path) as img:
        img = img.convert("RGB")
        img_ratio = img.width / img.height
        target_ratio = target_w / target_h

        if img_ratio > target_ratio:
            new_h = target_h
            new_w = int(new_h * img_ratio)
        else:
            new_w = target_w
            new_h = int(new_w / img_ratio)

        img = img.resize((new_w, new_h), Image.LANCZOS)
        left = (new_w - target_w) // 2
        top = (new_h - target_h) // 2
        img = img.crop((left, top, left + target_w, top + target_h))
        img.save(output_path, "PNG", optimize=True)

    return output_path


def adapt_asset_all_formats(source_path: Path, output_dir: Path, prefix: str = "") -> dict[str, Path]:
    results = {}
    for fmt in FORMATS:
        out_file = output_dir / fmt / f"{prefix}_{fmt}.png"
        out_file.parent.mkdir(parents=True, exist_ok=True)
        results[fmt] = resize_to_format(source_path, out_file, fmt)
    return results

#!/usr/bin/env python3
import click
from pathlib import Path
from datetime import datetime
from tqdm import tqdm

import re
import json
from config import CAMPAIGNS_DIR, OUTPUT_DIR, FORMATS
from core.ingestion import load_brief
from core.cultural_engine import load_country_profile, list_available_countries
from core.copy_generator import generate_copy
from core.format_adapter import adapt_asset_all_formats
from core.compliance import init_db, check_compliance
from core.preview_builder import build_preview, build_zip
from core.image_generator import generate_image, generate_video as gen_video_fn
from core.quota_tracker import QuotaState


def get_next_image_path(directory: Path, country: str, fmt: str) -> Path:
    """Trouve le prochain chemin d'image vX.png disponible pour éviter d'écraser l'ancien visuel."""
    version = 1
    while True:
        path = directory / f"{country}_{fmt}_v{version}.png"
        if not path.exists():
            return path
        version += 1


def parse_preview_html(html_path: Path) -> list[dict]:
    """Parse le fichier preview.html existant pour reconstruire la liste des cartes."""
    if not html_path.exists():
        return []
    content = html_path.read_text(encoding="utf-8")
    
    # Split par exact card container
    blocks = re.split(r'<div class="card\s*[^"]*"\s+id="card-\d+"', content)
    cards = []
    
    for block in blocks[1:]:
        country_match = re.search(r'data-country="([^"]*)"', block[:300])
        format_match = re.search(r'data-format="([^"]*)"', block[:300])
        brand_match = re.search(r'data-brand="([^"]*)"', block[:300])
        legal_match = re.search(r'data-legal="([^"]*)"', block[:300])
        img_match = re.search(r'data-img="([^"]*)"', block[:300])
        
        if not country_match or not format_match:
            continue
            
        country = country_match.group(1)
        fmt = format_match.group(1)
        brand = brand_match.group(1) if brand_match else "N/A"
        legal = legal_match.group(1) if legal_match else "PASS"
        img_path = img_match.group(1) if img_match else ""
        if not img_path:
            img_path = None
            
        # Video path
        video_match = re.search(r'<video src="([^"]*)"', block)
        video_path = video_match.group(1) if video_match else None
        
        # Compliance note
        note_match = re.search(r'<div class="compliance-note">([^<]*)</div>', block)
        compliance_note = note_match.group(1).replace('&#39;', "'").replace('&quot;', '"').strip() if note_match else ""
        if compliance_note.startswith('⚠ '):
            compliance_note = compliance_note[2:]
            
        # Model tag
        model_match = re.search(r'<span class="model-tag">([^<]*)</span>', block)
        model_used = model_match.group(1).strip() if model_match else "gemini-2.5-flash"
        
        # Copy variations
        var_blocks = block.split('class="copy-var"')
        copy_variations = []
        for var_block in var_blocks[1:]:
            h_match = re.search(r'class="copy-headline">([^<]*)</div>', var_block)
            h_en_match = re.search(r'class="copy-headline-en">([^<]*)</div>', var_block)
            b_match = re.search(r'class="copy-body">([^<]*)</div>', var_block)
            b_en_match = re.search(r'class="copy-body-en">([^<]*)</div>', var_block)
            cta_match = re.search(r'class="copy-cta">([^<]*)</div>', var_block)
            
            if h_match and cta_match:
                copy_variations.append({
                    "headline": h_match.group(1).strip(),
                    "headline_en": h_en_match.group(1).strip() if h_en_match else h_match.group(1).strip(),
                    "body": b_match.group(1).strip() if b_match else "",
                    "body_en": b_en_match.group(1).strip() if b_en_match else (b_match.group(1).strip() if b_match else ""),
                    "cta": cta_match.group(1).strip(),
                    "model_used": model_used
                })
        
        cards.append({
            "country": country,
            "format_name": fmt,
            "copy_variations": copy_variations,
            "brand_status": brand,
            "compliance_status": legal,
            "compliance_note": compliance_note,
            "image_path": img_path,
            "video_path": video_path,
            "status": "active"
        })
        
    return cards



@click.group()
def cli():
    """Pipeline GenAI — Génération de campagnes publicitaires localisées"""
    pass


@cli.command()
@click.option("--campaign", required=True, help="Nom du dossier campagne dans campaigns/")
@click.option("--markets", default="FR,US,JP,DE", help="Pays séparés par virgule (ex: FR,US,JP)")
@click.option("--formats", "fmt_list", default="meta_1x1,tiktok_9x16", help="Formats séparés par virgule")
@click.option("--skip-images", is_flag=True, default=False, help="Sauter la génération d'images")
@click.option("--reuse-images-from", "reuse_images_from", default=None, help="Réutiliser les images d'un run précédent (chemin)")
@click.option("--generate-video", "gen_video", is_flag=True, default=False, help="Générer une vidéo Veo3 par marché (1ère variation)")
@click.option("--output", default=None, help="Dossier de sortie personnalisé")
def run(campaign, markets, fmt_list, skip_images, reuse_images_from, gen_video, output):
    """Lance le pipeline complet pour une campagne."""
    campaign_dir = CAMPAIGNS_DIR / campaign
    if not campaign_dir.exists():
        click.echo(f"[ERREUR] Campagne introuvable : {campaign_dir}", err=True)
        raise SystemExit(1)

    countries = [m.strip().upper() for m in markets.split(",")]
    formats = [f.strip() for f in fmt_list.split(",")]

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    run_dir = Path(output) if output else OUTPUT_DIR / f"{campaign}_{timestamp}"
    run_dir.mkdir(parents=True, exist_ok=True)

    reuse_dir = Path(reuse_images_from) if reuse_images_from else None
    if reuse_dir and not reuse_dir.exists():
        click.echo(f"[ERREUR] --reuse-images-from : dossier introuvable : {reuse_dir}", err=True)
        raise SystemExit(1)

    click.echo(f"\n[Pipeline] Campagne : {campaign}")
    click.echo(f"[Pipeline] Marchés  : {', '.join(countries)}")
    click.echo(f"[Pipeline] Formats  : {', '.join(formats)}")
    if reuse_dir:
        click.echo(f"[Pipeline] Images   : réutilisées depuis {reuse_dir.name}")
    click.echo(f"[Pipeline] Sortie   : {run_dir}\n")

    # Init compliance DB
    init_db()

    # Load brief
    brief = load_brief(campaign_dir)
    click.echo(f"[1/5] Brief chargé : {brief.name}")

    # Format adapt master image
    adapted_assets: dict[str, dict[str, Path]] = {}
    if brief.master_image and not skip_images:
        click.echo(f"[2/5] Adaptation formats de l'asset maître...")
        adapted_assets["master"] = adapt_asset_all_formats(
            brief.master_image, run_dir / "_master_assets", prefix="master"
        )
    else:
        click.echo(f"[2/5] Pas d'asset maître (images skippées ou absent)")

    # Copy generation + compliance
    click.echo(f"[3/5] Génération copy + compliance...")
    all_cards = []
    quota = QuotaState()

    for country in tqdm(countries, desc="Marchés"):
        try:
            profile = load_country_profile(country)
        except FileNotFoundError as e:
            click.echo(f"  [SKIP] {country} : {e}")
            continue

        country_dir = run_dir / country
        country_dir.mkdir(exist_ok=True)

        video_path = None

        for fmt in formats:
            copies = generate_copy(brief, profile, fmt)
            quota.llm_calls += 1
            if not copies:
                click.echo(f"  [WARN] Aucun copy généré pour {country}/{fmt}")
                continue

            combined_text = " ".join(
                f"{c.headline} {c.body} {c.cta}" for c in copies
            )
            compliance = check_compliance(country, combined_text)
            quota.llm_calls += 1

            max_retries = 2
            retry = 0
            while compliance.status in ("FLAG", "BLOCK") and retry < max_retries:
                retry += 1
                click.echo(
                    f"  [Compliance] {country}/{fmt} → {compliance.status} "
                    f"(tentative {retry}/{max_retries}) : {compliance.explanation[:80]}"
                )
                copies = generate_copy(brief, profile, fmt, compliance_feedback=compliance.explanation)
                quota.llm_calls += 1
                if not copies:
                    break
                combined_text = " ".join(
                    f"{c.headline} {c.body} {c.cta}" for c in copies
                )
                compliance = check_compliance(country, combined_text)
                quota.llm_calls += 1

            if compliance.status in ("FLAG", "BLOCK"):
                click.echo(
                    f"  [Compliance] {country}/{fmt} → {compliance.status} après {max_retries} tentatives — conservé avec avertissement"
                )

            image_path = None
            import shutil

            if reuse_dir:
                # Copie toutes les images existantes du run précédent pour ce marché/format
                src_fmt_dir = reuse_dir / country / fmt
                dst_fmt_dir = country_dir / fmt
                if src_fmt_dir.exists():
                    dst_fmt_dir.mkdir(parents=True, exist_ok=True)
                    copied = list(src_fmt_dir.glob(f"{country}_{fmt}_v*.png"))
                    for src_img in copied:
                        shutil.copy2(src_img, dst_fmt_dir / src_img.name)
                    if copied:
                        image_path = str((dst_fmt_dir / copied[0].name).relative_to(run_dir))
                        click.echo(f"  [Image] {country}/{fmt} ← réutilisée ({len(copied)} variante(s))")
                        quota.image_calls += 1
                        quota.image_source = "reused"
            elif not skip_images:
                img_result = generate_image(
                    country=country,
                    format_name=fmt,
                    local_context=profile.local_context,
                    preferences=profile.preferences,
                    campaign_message=brief.global_message,
                    output_path=country_dir / fmt / f"{country}_{fmt}_v1.png",
                    product_focus=brief.extra.get("product_focus", "Coca-Cola Original Taste") if brief.extra else "Coca-Cola Original Taste",
                )
                if img_result:
                    click.echo(f"  [Image] {country}/{fmt} ← {img_result.source}")
                    image_path = str(img_result.path.relative_to(run_dir))
                    quota.image_calls += 1
                    quota.image_source = img_result.source
                elif fmt in adapted_assets.get("master", {}):
                    src = adapted_assets["master"][fmt]
                    dst = country_dir / fmt / f"{country}_{fmt}_v1.png"
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(src, dst)
                    image_path = str(dst.relative_to(run_dir))
            elif fmt in adapted_assets.get("master", {}):
                src = adapted_assets["master"][fmt]
                dst = country_dir / fmt / f"{country}_{fmt}_v1.png"
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst)
                image_path = str(dst.relative_to(run_dir))

            all_cards.append({
                "country": country,
                "format_name": fmt,
                "copy_variations": [
                    {
                        "headline": c.headline,
                        "headline_en": c.headline_en,
                        "body": c.body,
                        "body_en": c.body_en,
                        "cta": c.cta,
                        "model_used": c.model_used,
                    }
                    for c in copies
                ],
                "brand_status": "PASS" if image_path else "N/A",
                "compliance_status": compliance.status,
                "compliance_note": compliance.explanation if compliance.status != "PASS" else "",
                "image_path": image_path,
                "video_path": None,
            })

        if gen_video and not skip_images:
            first_copy = next(
                (c for fmt in formats for c in generate_copy(brief, profile, fmt) if c),
                None,
            )
            if first_copy:
                click.echo(f"  [Vidéo] Génération Veo3 pour {country}...")
                vid_result = gen_video_fn(
                    country=country,
                    local_context=profile.local_context,
                    headline=first_copy.headline,
                    campaign_message=brief.global_message,
                    output_path=country_dir / "video" / f"{country}_video",
                )
                if vid_result:
                    video_path = str(vid_result.path.relative_to(run_dir))
                    quota.video_calls += 1
                    click.echo(f"  [Vidéo] {country} → {vid_result.source}")
                    for card in all_cards:
                        if card["country"] == country:
                            card["video_path"] = video_path

    # Preview HTML
    click.echo(f"[4/5] Génération preview HTML...")
    preview_path = build_preview(brief.name, all_cards, run_dir, quota=quota.to_dict())
    click.echo(f"       → {preview_path}")

    # ZIP export
    click.echo(f"[5/5] Export ZIP...")
    zip_path = build_zip(run_dir, campaign)
    click.echo(f"       → {zip_path}")

    click.echo(f"\n✓ Pipeline terminé. {len(all_cards)} variations générées.")
    click.echo(f"  Preview : {preview_path}")
    click.echo(f"  ZIP     : {zip_path}\n")


@cli.command()
def countries():
    """Liste les pays disponibles."""
    available = list_available_countries()
    click.echo("Pays disponibles :")
    for c in sorted(available):
        click.echo(f"  - {c}")


@cli.command()
def formats():
    """Liste les formats disponibles."""
    click.echo("Formats disponibles :")
    for name, (w, h) in FORMATS.items():
        click.echo(f"  - {name} : {w}×{h}px")


@cli.command()
@click.argument("campaign")
def new(campaign):
    """Crée un squelette de campagne."""
    import json
    campaign_dir = CAMPAIGNS_DIR / campaign
    assets_dir = campaign_dir / "assets"
    campaign_dir.mkdir(parents=True, exist_ok=True)
    assets_dir.mkdir(exist_ok=True)

    brief_path = campaign_dir / "brief.json"
    if brief_path.exists():
        click.echo(f"[INFO] brief.json existe déjà dans {campaign_dir}")
        return

    template = {
        "name": campaign,
        "campaign_type": "summer",
        "global_message": "Description du message global de la campagne",
        "tone_global": "energetic, joyful, refreshing",
        "target_audience": "18-35 ans, urban, active lifestyle",
        "key_visuals": ["bouteille iconique", "rouge Coca-Cola", "moment de partage"],
        "forbidden_elements": ["santé", "diététique", "comparaison concurrents"],
        "cta": "Taste the feeling",
        "extra": {}
    }

    brief_path.write_text(json.dumps(template, indent=2, ensure_ascii=False), encoding="utf-8")
    click.echo(f"✓ Campagne créée : {campaign_dir}")
    click.echo(f"  Édite : {brief_path}")
    click.echo(f"  Ajoute tes assets dans : {assets_dir}")


THEMES = {
    "summer": {
        "campaign_type": "summer",
        "global_message": "Savourer la fraîcheur rafraîchissante de Coca-Cola lors des moments de partage estivaux.",
        "tone_global": "refreshing, joyful, energetic, social",
        "cta": "Savourer l'instant",
        "key_visuals": ["bouteille iconique givrée", "rouge Coca-Cola", "soleil", "partage entre amis"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "christmas": {
        "campaign_type": "christmas",
        "global_message": "Partager la magie et la chaleur des fêtes de fin d'année autour d'un Coca-Cola.",
        "tone_global": "magic, warm, nostalgic, family-oriented",
        "cta": "Partager la magie",
        "key_visuals": ["lumières festives", "repas de fête", "moment chaleureux", "rouge Coca-Cola"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "worldcup": {
        "campaign_type": "worldcup",
        "global_message": "Vivre la passion intense du football et célébrer chaque but ensemble avec Coca-Cola.",
        "tone_global": "passionate, thrilling, energetic, united",
        "cta": "Célébrer ensemble",
        "key_visuals": ["stade de foot", "supporters en fête", "drapeaux", "rouge Coca-Cola"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "olympics": {
        "campaign_type": "olympics",
        "global_message": "Célébrer l'excellence, l'unité mondiale et le dépassement de soi avec Coca-Cola.",
        "tone_global": "inspiring, triumphant, proud, global",
        "cta": "Partager la victoire",
        "key_visuals": ["célébration sportive", "moments de triomphe", "drapeaux internationaux", "or et rouge Coca-Cola"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "music": {
        "campaign_type": "music",
        "global_message": "Vibrer au rythme de la musique et des festivals d'été avec Coke Studio.",
        "tone_global": "vibrant, musical, artistic, young",
        "cta": "Entrer dans le rythme",
        "key_visuals": ["scène de concert", "Coke Studio", "instruments de musique", "effets néon rouges"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "gaming": {
        "campaign_type": "gaming",
        "global_message": "Alimenter sa passion pour le jeu et partager des sessions épiques de gaming avec Coca-Cola.",
        "tone_global": "focused, exciting, cyber, youthful",
        "cta": "Lancer la partie",
        "key_visuals": ["gaming room setup", "contrôleur de jeu", "lumières LED rouges", "ambiance e-sports"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "movienight": {
        "campaign_type": "movienight",
        "global_message": "Rendre chaque soirée cinéma ou série mémorable et chaleureuse avec Coca-Cola.",
        "tone_global": "cozy, relaxing, cinematic, intimate",
        "cta": "Lancer le film",
        "key_visuals": ["grand bol de pop-corn", "salon chaleureux", "lumière tamisée de l'écran", "moment de détente"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "springpicnic": {
        "campaign_type": "springpicnic",
        "global_message": "Célébrer le retour du printemps et le plaisir simple d'un pique-nique en plein air avec Coca-Cola.",
        "tone_global": "fresh, peaceful, blooming, casual",
        "cta": "S'évader en plein air",
        "key_visuals": ["couverture de pique-nique", "parc fleuri", "panier en osier", "lumière printanière"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "halloween": {
        "campaign_type": "halloween",
        "global_message": "Frissonner de plaisir et partager des douceurs effrayantes avec Coca-Cola pendant Halloween.",
        "tone_global": "mystical, playful, spooky, fun",
        "cta": "Frissonner de plaisir",
        "key_visuals": ["citrouilles sculptées éclairées", "ambiance de nuit mystique", "décorations d'Halloween", "bougies"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "lunarnewyear": {
        "campaign_type": "lunarnewyear",
        "global_message": "Célébrer la réunion de famille, le renouveau et la prospérité du Nouvel An Lunaire avec Coca-Cola.",
        "tone_global": "traditional, prosperous, festive, respectful",
        "cta": "Partager la prospérité",
        "key_visuals": ["lanternes rouges chinoises", "enveloppes rouges traditionnelles", "décorations dorées", "repas de famille"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "backtoschool": {
        "campaign_type": "backtoschool",
        "global_message": "Célébrer la rentrée, les retrouvailles sur le campus et la reprise des projets avec Coca-Cola.",
        "tone_global": "youthful, motivated, friendly, positive",
        "cta": "Repartir à fond",
        "key_visuals": ["sac à dos", "cour de campus", "retrouvailles d'étudiants", "cahiers et stylos"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    },
    "valentines": {
        "campaign_type": "valentines",
        "global_message": "Déclarer sa flamme et partager un tête-à-tête romantique et complice avec Coca-Cola.",
        "tone_global": "romantic, intimate, elegant, sweet",
        "cta": "Partager l'amour",
        "key_visuals": ["dîner aux chandelles", "pétales de rose", "verres partagés", "lumière intime et douce"],
        "forbidden_elements": ["glaçons dans la bouteille", "santé", "diététique", "comparaison concurrents", "texte sur la bouteille"]
    }
}


def load_cards_state(path: Path, serve_dir: Path) -> tuple[str, list[dict]]:
    """Charge cards.json en gérant la rétrocompatibilité si c'est une liste simple."""
    if not path.exists():
        click.echo("[State] cards.json manquant, reconstruction à partir de preview.html...")
        cards = parse_preview_html(serve_dir / "preview.html")
        theme = "summer"
    else:
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                theme = data.get("theme", "summer")
                cards = data.get("cards", [])
            else:
                theme = "summer"
                cards = data
        except Exception as e:
            click.echo(f"[State] Erreur lecture cards.json ({e}), reconstruction...")
            cards = parse_preview_html(serve_dir / "preview.html")
            theme = "summer"

    updated = False
    for idx, card in enumerate(cards):
        if "id" not in card:
            card["id"] = f"{card['country']}_{card['format_name']}_{idx}"
            updated = True
        if "status" not in card:
            card["status"] = "active"
            updated = True

    if updated or not path.exists():
        save_cards_state(path, theme, cards)

    return theme, cards


def save_cards_state(path: Path, theme: str, cards: list[dict]):
    """Sauvegarde l'état du thème et des cartes dans cards.json."""
    state = {
        "theme": theme,
        "cards": cards
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


@cli.command()
@click.option("--run-dir", default=None, help="Dossier de run à servir (défaut: dernier run)")
@click.option("--port", default=5001, help="Port (défaut: 5001)")
def serve(run_dir, port):
    """Sert le preview et expose les APIs d'état (regen, trash, restore, delete, empty_trash, change_theme)."""
    from flask import Flask, send_from_directory, request, jsonify
    import copy
    import time

    if run_dir:
        serve_dir = Path(run_dir)
    else:
        runs = sorted(OUTPUT_DIR.glob("*/preview.html"))
        if not runs:
            click.echo("[ERREUR] Aucun run trouvé dans output/", err=True)
            raise SystemExit(1)
        serve_dir = runs[-1].parent
        click.echo(f"[Serve] Run détecté : {serve_dir.name}")

    if not serve_dir.exists():
        click.echo(f"[ERREUR] Dossier introuvable : {serve_dir}", err=True)
        raise SystemExit(1)

    campaign_name = serve_dir.name
    for suffix in ["_2026", "_2025", "_2027"]:
        if suffix in campaign_name:
            campaign_name = campaign_name.split(suffix)[0]
            break

    cards_json_path = serve_dir / "cards.json"
    quota_json_path = serve_dir / "quota.json"

    # Load initial state
    active_theme, cards = load_cards_state(cards_json_path, serve_dir)

    # Load or reconstruct quota.json
    if not quota_json_path.exists():
        quota = {
            "llm": {"calls": 0, "limit": 1500, "pct_remaining": 100, "label": "gemini-flash-lite", "remaining": 1500},
            "image": {"calls": 0, "pct": 0, "label": "Hugging Face FLUX", "source": "huggingface"},
            "video": {"calls": 0, "limit": 2, "pct_remaining": 100, "remaining": 2, "label": "Veo3"}
        }
        with open(quota_json_path, "w", encoding="utf-8") as f:
            json.dump(quota, f, indent=2, ensure_ascii=False)
    else:
        with open(quota_json_path, "r", encoding="utf-8") as f:
            quota = json.load(f)

    app = Flask(__name__, static_folder=None)

    @app.route("/")
    def index():
        return send_from_directory(serve_dir, "preview.html")

    @app.route("/<path:filename>")
    def static_files(filename):
        return send_from_directory(serve_dir, filename)

    @app.route("/api/trash", methods=["POST"])
    def api_trash():
        data = request.get_json() or {}
        card_id = data.get("card_id")
        if not card_id:
            return jsonify({"error": "card_id requis"}), 400

        theme_curr, current_cards = load_cards_state(cards_json_path, serve_dir)

        found = False
        for card in current_cards:
            if card.get("id") == card_id:
                card["status"] = "trashed"
                found = True
                break

        if not found:
            return jsonify({"error": f"Carte non trouvée : {card_id}"}), 404

        save_cards_state(cards_json_path, theme_curr, current_cards)
        build_preview(campaign_name, current_cards, serve_dir, quota=quota, theme=theme_curr)
        build_zip(serve_dir, campaign_name)
        return jsonify({"success": True})

    @app.route("/api/restore", methods=["POST"])
    def api_restore():
        data = request.get_json() or {}
        card_id = data.get("card_id")
        if not card_id:
            return jsonify({"error": "card_id requis"}), 400

        theme_curr, current_cards = load_cards_state(cards_json_path, serve_dir)

        found = False
        for card in current_cards:
            if card.get("id") == card_id:
                card["status"] = "active"
                found = True
                break

        if not found:
            return jsonify({"error": f"Carte non trouvée : {card_id}"}), 404

        save_cards_state(cards_json_path, theme_curr, current_cards)
        build_preview(campaign_name, current_cards, serve_dir, quota=quota, theme=theme_curr)
        build_zip(serve_dir, campaign_name)
        return jsonify({"success": True})

    @app.route("/api/delete", methods=["POST"])
    def api_delete():
        data = request.get_json() or {}
        card_id = data.get("card_id")
        if not card_id:
            return jsonify({"error": "card_id requis"}), 400

        theme_curr, current_cards = load_cards_state(cards_json_path, serve_dir)

        card_to_delete = None
        for card in current_cards:
            if card.get("id") == card_id:
                card_to_delete = card
                break

        if not card_to_delete:
            return jsonify({"error": f"Carte non trouvée : {card_id}"}), 404

        current_cards.remove(card_to_delete)

        # Delete image file if not referenced elsewhere
        image_path_str = card_to_delete.get("image_path")
        if image_path_str:
            is_referenced = any(c.get("image_path") == image_path_str for c in current_cards)
            if not is_referenced:
                img_file = serve_dir / image_path_str
                if img_file.exists():
                    img_file.unlink()
                    try:
                        img_file.parent.rmdir()
                    except OSError:
                        pass

        save_cards_state(cards_json_path, theme_curr, current_cards)
        build_preview(campaign_name, current_cards, serve_dir, quota=quota, theme=theme_curr)
        build_zip(serve_dir, campaign_name)
        return jsonify({"success": True})

    @app.route("/api/empty_trash", methods=["POST"])
    def api_empty_trash():
        theme_curr, current_cards = load_cards_state(cards_json_path, serve_dir)

        trashed_cards = [c for c in current_cards if c.get("status") == "trashed"]
        active_cards = [c for c in current_cards if c.get("status", "active") == "active"]

        # Delete images on disk
        for card in trashed_cards:
            image_path_str = card.get("image_path")
            if image_path_str:
                is_referenced = any(c.get("image_path") == image_path_str for c in active_cards)
                if not is_referenced:
                    img_file = serve_dir / image_path_str
                    if img_file.exists():
                        img_file.unlink()
                        try:
                            img_file.parent.rmdir()
                        except OSError:
                            pass

        save_cards_state(cards_json_path, theme_curr, active_cards)
        build_preview(campaign_name, active_cards, serve_dir, quota=quota, theme=theme_curr)
        build_zip(serve_dir, campaign_name)
        return jsonify({"success": True})

    @app.route("/api/regen", methods=["POST"])
    def regen():
        data = request.get_json() or {}
        card_id = data.get("card_id", "")

        if not card_id:
            return jsonify({"error": "card_id requis"}), 400

        theme_curr, current_cards = load_cards_state(cards_json_path, serve_dir)

        # Find target card
        target_card = None
        for card in current_cards:
            if card.get("id") == card_id:
                target_card = card
                break

        if not target_card:
            return jsonify({"error": f"Carte non trouvée : {card_id}"}), 404

        country = target_card["country"]
        fmt = target_card["format_name"]

        try:
            profile = load_country_profile(country)
        except FileNotFoundError:
            return jsonify({"error": f"Pays inconnu : {country}"}), 404

        product_focus = "Coca-Cola Original Taste"
        campaign_message = "Campagne été — fraîcheur et partage"
        
        try:
            brief = load_brief(CAMPAIGNS_DIR / campaign_name)
            if brief.extra:
                product_focus = brief.extra.get("product_focus", "Coca-Cola Original Taste")
            
            if theme_curr in THEMES:
                campaign_message = THEMES[theme_curr]["global_message"]
            else:
                campaign_message = brief.global_message
        except Exception as e:
            print(f"[Serve] Impossible de charger le brief pour {campaign_name} : {e}")
            if theme_curr in THEMES:
                campaign_message = THEMES[theme_curr]["global_message"]

        # Compute next version filename
        country_dir = serve_dir / country / fmt
        country_dir.mkdir(parents=True, exist_ok=True)
        out_path = get_next_image_path(country_dir, country, fmt)

        result = generate_image(
            country=country,
            format_name=fmt,
            local_context=profile.local_context,
            preferences=profile.preferences,
            campaign_message=campaign_message,
            output_path=out_path,
            product_focus=product_focus,
            theme=theme_curr
        )

        if not result:
            return jsonify({"error": "Génération image échouée"}), 500

        rel_path = str(result.path.relative_to(serve_dir))

        # Handle status logic
        if target_card.get("status", "active") == "active":
            # Clone card and set it as trashed (option supplémentaire)
            cloned_card = copy.deepcopy(target_card)
            cloned_card["id"] = f"{country}_{fmt}_{int(time.time())}"
            cloned_card["status"] = "trashed"
            current_cards.append(cloned_card)

            # Update the active card
            target_card["image_path"] = rel_path
        else: # trashed card
            # Update image path and restore it
            target_card["image_path"] = rel_path
            target_card["status"] = "active"

        # Update quota
        with open(quota_json_path, "r", encoding="utf-8") as f:
            current_quota = json.load(f)
        current_quota["image"]["calls"] = current_quota["image"].get("calls", 0) + 1
        with open(quota_json_path, "w", encoding="utf-8") as f:
            json.dump(current_quota, f, indent=2, ensure_ascii=False)

        save_cards_state(cards_json_path, theme_curr, current_cards)
        build_preview(campaign_name, current_cards, serve_dir, quota=current_quota, theme=theme_curr)
        build_zip(serve_dir, campaign_name)

        return jsonify({
            "image_path": rel_path,
            "source": result.source,
            "card_id": card_id,
        })

    @app.route("/api/change_theme", methods=["POST"])
    def api_change_theme():
        data = request.get_json() or {}
        new_theme = data.get("theme")
        if not new_theme or new_theme not in THEMES:
            return jsonify({"error": f"Thématique invalide ou manquante : {new_theme}"}), 400

        # Load current state
        theme_curr, current_cards = load_cards_state(cards_json_path, serve_dir)

        # Clone and archive current active cards to 'trashed' as options supplémentaires
        timestamp = int(time.time())
        archived_clones = []
        for card in current_cards:
            if card.get("status", "active") == "active":
                clone = copy.deepcopy(card)
                clone["id"] = f"{card['country']}_{card['format_name']}_{timestamp}_archived"
                clone["status"] = "trashed"
                archived_clones.append(clone)

        # Add archived clones to current_cards
        current_cards.extend(archived_clones)

        # Filter active cards to regenerate them
        active_cards = [c for c in current_cards if c.get("status", "active") == "active"]
        
        # Load theme config
        theme_config = THEMES[new_theme]
        
        # Load brief and override with the new theme
        try:
            brief = load_brief(CAMPAIGNS_DIR / campaign_name)
        except Exception as e:
            # Fallback if brief loading fails
            print(f"[ChangeTheme] Brief introuvable, création d'un brief fictif : {e}")
            from core.ingestion import CampaignBrief
            brief = CampaignBrief(
                name=campaign_name,
                campaign_type=new_theme,
                global_message=theme_config["global_message"],
                tone_global=theme_config["tone_global"],
                target_audience="18-35 ans, urban, active lifestyle",
                key_visuals=theme_config["key_visuals"],
                forbidden_elements=theme_config["forbidden_elements"],
                cta=theme_config["cta"],
                master_image=None,
                extra={}
            )

        # Apply override
        brief.campaign_type = new_theme
        brief.global_message = theme_config["global_message"]
        brief.tone_global = theme_config["tone_global"]
        brief.cta = theme_config["cta"]
        brief.key_visuals = theme_config["key_visuals"]
        brief.forbidden_elements = theme_config["forbidden_elements"]
        
        product_focus = brief.extra.get("product_focus", "Coca-Cola Original Taste") if brief.extra else "Coca-Cola Original Taste"

        # Track resource usage
        llm_calls_made = 0
        images_generated = 0

        # For each active card, regenerate copy and image
        for card in active_cards:
            country = card["country"]
            fmt = card["format_name"]

            try:
                profile = load_country_profile(country)
            except FileNotFoundError:
                print(f"[ChangeTheme] Profil pays introuvable pour {country}, skip")
                continue

            # 1. Regenerate Copy
            copies = generate_copy(brief, profile, fmt)
            llm_calls_made += 1
            if not copies:
                print(f"[ChangeTheme] Aucun copy généré pour {country}/{fmt}")
                continue

            combined_text = " ".join(f"{c.headline} {c.body} {c.cta}" for c in copies)
            compliance = check_compliance(country, combined_text)
            llm_calls_made += 1

            max_retries = 2
            retry = 0
            while compliance.status in ("FLAG", "BLOCK") and retry < max_retries:
                retry += 1
                copies = generate_copy(brief, profile, fmt, compliance_feedback=compliance.explanation)
                llm_calls_made += 1
                if not copies:
                    break
                combined_text = " ".join(f"{c.headline} {c.body} {c.cta}" for c in copies)
                compliance = check_compliance(country, combined_text)
                llm_calls_made += 1

            # Update card copy and compliance
            card["copy_variations"] = [
                {
                    "headline": c.headline,
                    "headline_en": c.headline_en,
                    "body": c.body,
                    "body_en": c.body_en,
                    "cta": c.cta,
                    "model_used": c.model_used,
                }
                for c in copies
            ]
            card["compliance_status"] = compliance.status
            card["compliance_note"] = compliance.explanation if compliance.status != "PASS" else ""

            # 2. Regenerate Image
            country_dir = serve_dir / country / fmt
            country_dir.mkdir(parents=True, exist_ok=True)
            out_path = get_next_image_path(country_dir, country, fmt)

            img_result = generate_image(
                country=country,
                format_name=fmt,
                local_context=profile.local_context,
                preferences=profile.preferences,
                campaign_message=brief.global_message,
                output_path=out_path,
                product_focus=product_focus,
                theme=new_theme
            )

            if img_result:
                card["image_path"] = str(img_result.path.relative_to(serve_dir))
                card["brand_status"] = "PASS"
                images_generated += 1
            else:
                card["brand_status"] = "N/A"
            
            # Reset video path as the theme changed
            card["video_path"] = None

        # Update quota
        with open(quota_json_path, "r", encoding="utf-8") as f:
            current_quota = json.load(f)
        current_quota["llm"]["calls"] = current_quota["llm"].get("calls", 0) + llm_calls_made
        if current_quota["llm"].get("remaining") is not None:
            current_quota["llm"]["remaining"] = max(0, current_quota["llm"]["remaining"] - llm_calls_made)
            current_quota["llm"]["pct_remaining"] = int((current_quota["llm"]["remaining"] / current_quota["llm"].get("limit", 1500)) * 100)
        
        current_quota["image"]["calls"] = current_quota["image"].get("calls", 0) + images_generated
        
        with open(quota_json_path, "w", encoding="utf-8") as f:
            json.dump(current_quota, f, indent=2, ensure_ascii=False)

        # Save card state and rebuild preview/zip
        save_cards_state(cards_json_path, new_theme, current_cards)
        build_preview(campaign_name, current_cards, serve_dir, quota=current_quota, theme=new_theme)
        build_zip(serve_dir, campaign_name)

        return jsonify({"success": True, "theme": new_theme})

    click.echo(f"[Serve] http://localhost:{port}/")
    click.echo(f"[Serve] API serve : http://localhost:{port}/")
    click.echo(f"[Serve] Ctrl+C pour arrêter\n")
    app.run(host="0.0.0.0", port=port, debug=False)


if __name__ == "__main__":
    cli()

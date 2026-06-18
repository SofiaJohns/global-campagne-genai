"""
Prépare le déploiement Vercel :
1. Upload toutes les images PNG vers Vercel Blob
2. Met à jour cards.json avec les URLs Blob
3. Pousse l'état (cards + quota + theme) dans Vercel KV

Utilisation :
    cd ~/pipeline-genai
    source venv/bin/activate
    pip install upstash-redis requests
    python scripts/prepare_deploy.py --run output/campagne_ete_20260618_0947

Variables d'environnement requises (copier depuis .env.vercel.example) :
    BLOB_READ_WRITE_TOKEN   → Settings > Storage > Blob dans le dashboard Vercel
    KV_REST_API_URL         → Settings > Storage > KV dans le dashboard Vercel
    KV_REST_API_TOKEN       → Settings > Storage > KV dans le dashboard Vercel
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

import requests

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))


def upload_blob(image_path: Path, token: str, project_prefix: str = "pulse") -> str:
    """Upload une image vers Vercel Blob. Retourne l'URL publique."""
    blob_name = f"{project_prefix}/{image_path.parent.parent.name}/{image_path.parent.name}/{image_path.name}"
    url = f"https://blob.vercel-storage.com/{blob_name}"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "image/png",
        "x-content-type": "image/png",
        "x-allow-overwrite": "1",
    }
    resp = requests.put(url, headers=headers, data=image_path.read_bytes(), timeout=60)
    resp.raise_for_status()
    return resp.json()["url"]


def push_state_to_blob(state: dict, token: str) -> None:
    """Pousse state.json dans Vercel Blob."""
    body = json.dumps(state, ensure_ascii=False).encode()
    resp = requests.put(
        "https://blob.vercel-storage.com/pulse/state.json",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "x-allow-overwrite": "1",
        },
        data=body,
        timeout=30,
    )
    resp.raise_for_status()
    print(f"[Blob] state.json → {resp.json().get('url', 'OK')}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", required=True, help="Chemin du dossier de run (ex: output/campagne_ete_20260618_0947)")
    args = parser.parse_args()

    blob_token = os.environ.get("BLOB_READ_WRITE_TOKEN")

    if not blob_token:
        print("ERREUR : BLOB_READ_WRITE_TOKEN manquant.")
        sys.exit(1)

    run_dir = Path(args.run)
    cards_json_path = run_dir / "cards.json"
    quota_json_path = run_dir / "quota.json"

    if not cards_json_path.exists():
        print(f"ERREUR : {cards_json_path} introuvable")
        sys.exit(1)

    raw = json.loads(cards_json_path.read_text())
    theme = raw.get("theme", "summer") if isinstance(raw, dict) else "summer"
    cards = raw.get("cards", raw) if isinstance(raw, dict) else raw
    quota = json.loads(quota_json_path.read_text()) if quota_json_path.exists() else None

    # Upload images vers Vercel Blob
    images = list(run_dir.rglob("*.png"))
    print(f"[Blob] {len(images)} images à uploader...")

    url_map: dict[str, str] = {}
    for i, img_path in enumerate(images, 1):
        local_key = str(img_path)
        print(f"  [{i}/{len(images)}] {img_path.relative_to(run_dir)}", end="", flush=True)
        try:
            blob_url = upload_blob(img_path, blob_token)
            url_map[local_key] = blob_url
            print(f" → OK")
        except Exception as e:
            print(f" → ERREUR : {e}")
        time.sleep(0.1)  # rate limit

    # Mise à jour des chemins dans les cards
    updated = 0
    for card in cards:
        local_path = card.get("image_path", "")
        if local_path and local_path in url_map:
            card["image_path"] = url_map[local_path]
            updated += 1
        elif local_path and Path(local_path).exists():
            # Chemin absolu → chercher dans url_map
            for k, v in url_map.items():
                if k.endswith(Path(local_path).name):
                    card["image_path"] = v
                    updated += 1
                    break

    print(f"[Cards] {updated}/{len(cards)} image_path mis à jour avec URLs Blob")

    # Push dans KV
    state = {"theme": theme, "cards": cards}
    if quota:
        state["quota"] = quota

    push_state_to_blob(state, blob_token)

    # Sauvegarde locale du cards.json mis à jour
    cards_json_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[Local] cards.json mis à jour avec URLs Blob")
    print("\nDéploiement prêt. Lance maintenant :")
    print("  vercel --prod")


if __name__ == "__main__":
    main()

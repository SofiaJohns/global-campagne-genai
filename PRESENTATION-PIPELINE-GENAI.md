# Pipeline GenAI — Campagnes Localisées à Grande Échelle
**Client :** Coca-Cola Company  
**Projet :** Pipeline de génération automatique de contenus publicitaires localisés  
**Document :** Support de présentation technique et business  

---

## 1. Problématique d'origine

Coca-Cola déploie des campagnes globales. Les marchés, eux, sont locaux.

Aujourd'hui, localiser une campagne publicitaire passe par des agences créatives. Ce modèle a trois limites structurelles :

**Le temps.** Il faut 6 à 8 semaines par marché pour qu'une agence produise des variations localisées. Sur 50 marchés, cela représente plusieurs mois de décalage entre la campagne globale et son déploiement local réel.

**Le coût.** Chaque variation créative coûte entre 500 et 3 000 euros. Une campagne standard couvrant 20 marchés avec 5 formats et 2 langues par marché revient à environ 780 000 euros en coûts agence.

**La couverture.** Ce coût oblige à prioriser : 10 à 20 marchés sont couverts, les autres sont ignorés ou reçoivent des adaptations superficielles. La personnalisation culturelle profonde — qui booste le CTR de +20 à +40% — reste l'exception.

**La question :** peut-on produire 1 500 variations publicitaires (visuels, copies, vidéos courts), localisées pour 50+ marchés, en 48 à 72 heures, à un coût de 20 000 euros par campagne ?

---

## 2. Le choix de l'automatisation

### Pourquoi un pipeline, pas un outil

La tentation évidente est un outil de traduction automatique ou un éditeur de templates. Ce n'est pas ce qui a été construit, pour une raison précise : la localisation publicitaire n'est pas de la traduction. C'est une adaptation culturelle, réglementaire et créative simultanée.

Un post Meta pour le Japon en été n'utilise pas les mêmes images, le même ton, les mêmes références ni le même cadre légal qu'un post pour le Brésil ou l'Allemagne. La localisation touche le fond, pas seulement la forme.

Le choix a donc été un **pipeline orchestré en couches**, où chaque étape enrichit le contenu précédent : ingestion du brief global → adaptation culturelle → génération créative → vérification brand → contrôle compliance → prévisualisation.

### Ce que le pipeline remplace — et ce qu'il ne remplace pas

Le pipeline remplace la production mécanique : générer les variations, adapter les formats, traduire, vérifier la conformité légale de base. C'est 80 à 90% du temps agence sur une campagne standard.

Il ne remplace pas la stratégie créative (toujours en agence), la validation finale brand (réduite à 5-10% des outputs), ni les décisions média et budget. Le positionnement est celui d'un **outil d'amplification**, pas de remplacement.

---

## 4. Fonctionnement du pipeline

### 4.1 Vue d'ensemble

```
[Brief campagne JSON + Assets maîtres]
        ↓
[1] Ingestion & Brand Guardian    → verrouille charte graphique
        ↓
[2] Cultural Engine               → adapte message par pays
        ↓
[3] Copy Generator                → copy multilingue + compliance
        ↓
[4] Image Generator               → visuels + logo officiel
        ↓
[5] Format Adapter                → resize tous formats pub
        ↓
[6] Preview Builder               → HTML navigable + export ZIP
```

### 4.2 Entrée : le brief campagne

Le pipeline part d'un fichier `brief.json` structuré :

```json
{
  "name": "Campagne Été 2026",
  "objective": "awareness + reach",
  "tone": "joyeux, énergique, estival",
  "target_audience": "18-35 ans",
  "key_message": "Partagez la fraîcheur",
  "markets": ["FR", "JP", "US", "DE", "ZA"],
  "formats": ["meta_1x1", "tiktok_9x16"]
}
```

### 4.3 Étape 1 — Cultural Engine

Pour chaque marché, le pipeline charge une **fiche pays JSON** qui encode le contexte culturel, les sensibilités à éviter, les références locales et les contraintes réglementaires. Exemple pour le Japon :

```json
{
  "country": "JP",
  "language": "ja",
  "tone": "harmonieux, collectif, subtil",
  "avoid": ["références directes à la compétition", "humour sarcastique"],
  "preferences": ["nature", "saisons", "groupe"],
  "regulatory": ["pas de claims santé implicites"],
  "local_context": "été = matsuri, feux d'artifice, yukata"
}
```

52 fiches pays sont actuellement en production. Cette fiche est injectée dans tous les prompts de génération qui suivent.

### 4.4 Étape 2 — Génération copy

**Modèle :** Gemini Flash Lite (production : Claude Sonnet)  
**Fallback :** Ollama local (gpt-oss:20b) si quota Gemini atteint  
**Output :** 3 variations copy par marché × format, avec traduction anglaise si langue différente

Le modèle reçoit : brief global + fiche pays + format cible + contraintes longueur. Il génère des variations en langue locale avec `headline` et `body`, plus `headline_en` / `body_en` pour les marchés non anglophones.

### 4.5 Étape 3 — Compliance check

Un checker LLM vérifie chaque variation copy contre une base SQLite de règles réglementaires par pays. Résultats possibles :

- `PASS` → variation validée automatiquement
- `FLAG` → remontée en queue de révision humaine
- `BLOCK` → suppression automatique

Exemples de règles actives :

| Pays | Règle |
|---|---|
| UK | HFSS — restriction pub <18 ans pour produits sucrés |
| FR | Loi Evin adaptée — pas de claims bien-être sur boissons sucrées |
| DE | UWG — interdiction comparaison directe concurrents |
| AU | ARPA — restrictions marketing enfants |
| JP | JFSA — pas d'allégations nutritionnelles implicites |

### 4.6 Étape 4 — Génération image

Chaîne de fallback en 3 niveaux :

1. **Imagen 4.0 Fast** (Google API) — meilleure qualité, plan payant requis → circuit-breaker si erreur 400
2. **diffusers SDXL + MPS** (local) — ~50s/image sur M4 Pro, illimité, qualité POC satisfaisante
3. **Asset maître** (fallback dernier recours) — reformaté sans génération

Logo officiel Coca-Cola appliqué en overlay sur chaque image générée via `_apply_official_logo()`.

### 4.7 Étape 5 — Format Adapter

Pillow (Python) resize et adapte chaque image générée en tous les formats pub cibles :

| Plateforme | Format | Dimensions |
|---|---|---|
| Meta Feed | 1:1 | 1080×1080px |
| Meta Stories/Reels | 9:16 | 1080×1920px |
| TikTok | 9:16 | 1080×1920px |
| Google Display | 16:9 | 1200×628px |

Safe zones gérées automatiquement (texte jamais tronqué par les interfaces des plateformes).

### 4.8 Sortie : preview HTML + ZIP

Chaque run génère un dossier `output/campagne_ete_{YYYYMMDD_HHMM}/` avec :

```
output/campagne_ete_20260618_0947/
├── AU/
│   ├── meta_1x1/     → image + copy JSON
│   └── tiktok_9x16/  → image + copy JSON
├── FR/
│   ├── meta_1x1/
│   └── tiktok_9x16/
├── ...
├── preview.html      → interface navigable Pulse Design System
└── export.zip        → livrable client
```

La preview HTML permet de parcourir tous les marchés, vérifier les visuels et copies, supprimer (soft delete), restaurer ou régénérer une variation individuelle via `POST /api/regen`.

### 4.9 Commandes principales

```bash
# Run complet (images + copy)
python main.py run --campaign campagne_ete --markets FR,JP,US,DE --formats meta_1x1,tiktok_9x16

# Copy + compliance uniquement (rapide, sans images)
python main.py run --campaign campagne_ete --markets FR,US,JP --formats meta_1x1 --skip-images

# Réutiliser les images d'un run précédent
python main.py run --campaign campagne_ete --markets FR --reuse-images-from output/campagne_ete_20260617_1650

# Serveur de preview interactif
python main.py serve
```

### 4.10 Performance observée (M4 Pro, RAM propre)

| Métrique | Valeur |
|---|---|
| Génération copy (Gemini Flash Lite) | ~3s/marché |
| Génération image (SDXL MPS, 40 steps) | ~50s/image |
| Run complet 49 marchés × 2 formats | ~80-90 min |
| RAM requise propre | 3+ GB libre recommandé |

---

## 5. Comparaison business

| Métrique | Modèle agence | Pipeline GenAI |
|---|---|---|
| Time-to-market | 6-8 semaines | **48-72h** |
| Nombre de variations | 200 | **1 500+** |
| Coût par variation | 500-3 000€ | **25-50€** |
| Marchés couverts | 10-20 | **50+** |
| Cohérence brand | Variable | **95%+ automatisé** |
| A/B testing | Limité budget | **Massif, natif** |

**Coût par campagne :** ~20 000€ (vs 780 000€ agence) — réduction de 97%.  
**Breakeven :** dès la première campagne complète.  
**ROI sur 3 ans (4 campagnes/an) :** +8,3M€ de savings cumulés.

---

## 6. Recommandations pour le futur

### 6.1 Court terme — Débloquer les limitations API

**Passer sur un compte Gemini payant.** Imagen 4.0 est bloqué sur le plan gratuit. C'est le principal levier qualité image : Imagen 4.0 produit des visuels nettement supérieurs à SDXL sans configuration locale. Coût estimé : ~3 600€ par campagne à pleine échelle (1 200 images).

**Augmenter le quota Veo3.** La génération vidéo est aujourd'hui limitée à 2 vidéos/jour. Pour couvrir 52 marchés, un plan payant ou un contrat d'entreprise avec Google est nécessaire. Alternative : évaluer RunwayML Gen-3 qui propose des tarifs volumiques.

### 6.2 Moyen terme — Solidifier la stack

**Remplacer le CLI Python par Temporal.io.** L'orchestration actuelle (Click CLI) n'a pas de gestion de pannes durables : si le process est interrompu, il faut repartir de zéro. Temporal.io offre la reprise automatique au dernier checkpoint, le retry natif par étape, et le monitoring des workflows. Sur 52 marchés, une interruption à 30 marchés est coûteuse.

**Activer le Brand Guardian.** Le module CLIP est codé (`core/brand_guardian.py`) mais désactivé en POC. L'activer permettrait de scorer automatiquement la conformité visuelle (score 0-100) et de filtrer les images non conformes avant la queue humaine — réduisant encore la charge de review.

**Étendre les fiches pays.** 52 fiches pays existent. Les prochaines campagnes identifieront les marchés manquants. Chaque fiche devrait inclure une date de dernière mise à jour : les contextes culturels et réglementaires évoluent.

**Industrialiser la compliance DB.** La base SQLite des règles réglementaires fonctionne pour le POC. En production, migrer vers PostgreSQL avec un process de mise à jour (HFSS UK, DSA EU, et équivalents évoluent régulièrement) et alertes automatiques quand un pays n'est pas couvert.

### 6.3 Long terme — Vers la production

**Migrer sur GPU cloud CUDA.** MPS (Apple Silicon) est une contrainte prototype. En production, un cluster 4× A100 80 GB réduit le temps d'inférence SDXL de 50s à 3-5s/image, permettant de traiter 52 marchés × 2 formats en moins de 20 minutes. Coût estimé : 6 000-12 000€/mois selon usage.

**Boucler sur les données de performance.** Le pipeline produit des variations massives — la prochaine étape logique est d'alimenter la génération avec les données de performance réelles (CTR, ROAS par marché/format/variation). Cela permettrait d'identifier automatiquement quels types de scènes culturelles, quels tons et quels formats performent le mieux par pays, et d'orienter les générations suivantes.

**Push direct aux plateformes publicitaires.** L'output actuel est un ZIP + HTML. Les APIs Meta Marketing, Google Ads et TikTok Marketing permettent le chargement programmatique d'assets et la création de campagnes. Câbler cette étape finale transforme le pipeline en boucle complète : brief → déploiement en production sans intervention manuelle sur les plateformes.

**Fine-tuning LoRA sur assets Coca-Cola.** SDXL sans fine-tuning génère des visuels génériques. Entraîner un LoRA sur 500-1 000 assets Coca-Cola validés renforcerait la cohérence visuelle brand (bouteilles, rouge, ambiance) sans dépendre d'Imagen 4.0 pour chaque run.

---

## Synthèse

Le pipeline est fonctionnel en prototype sur 52 marchés. Les contraintes actuelles (Imagen bloqué, SDXL lent sur M4 Pro, Veo3 limité) sont des contraintes de plan tarifaire et d'environnement local — pas des limitations architecturales. La stack est conçue pour absorber une migration GPU cloud et des plans API payants sans refonte majeure.

L'enjeu suivant est de passer du POC à un pilote sur 3 à 5 marchés réels, avec validation des outputs par les équipes marketing client, pour mesurer la qualité créative perçue — le seul critère qui compte pour un Go/No-Go à l'échelle.

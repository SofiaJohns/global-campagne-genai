"""
Preview builder — Pulse by Coca-Cola design system.
Charte : rouge #F40009 · cream #F7F1E8 · slate #1A1A1A · gold #D4AF37
80% neutre · 15% rouge · 5% doré
"""
import base64
import shutil
from pathlib import Path
from datetime import datetime
from jinja2 import Template

_LOGO_PATH = Path(__file__).parent.parent / "data" / "coca-cola-logo.png"


def _logo_data_uri() -> str:
    if _LOGO_PATH.exists():
        data = base64.b64encode(_LOGO_PATH.read_bytes()).decode()
        return f"data:image/png;base64,{data}"
    return ""

LEGAL_MENTION = (
    "Projet pédagogique réalisé dans le cadre d'une formation Growth / IA. "
    "Aucun lien officiel avec The Coca-Cola Company. "
    "Données de ventes simulées — variables exogènes (météo, événements) réelles."
)

TEMPLATE = """<!DOCTYPE html>
<html lang="fr">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Global Campagne GenAI — Pulse Studio</title>
<style>
/* ── Pulse by Coca-Cola Design System ── */
:root {
  --coca-red: #F40009;
  --coca-red-dark: #C5000A;
  --coca-white: #FFFFFF;
  --coca-cream: #F7F1E8;
  --coca-gold: #D4AF37;
  --coca-slate: #1A1A1A;
  --coca-gray: #6B6B6B;
  --coca-gray-light: #E5E5E5;
  --success: #047857;
  --font-display: Georgia, "Times New Roman", serif;
  --font-body: -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, sans-serif;
  --font-mono: ui-monospace, "JetBrains Mono", "SF Mono", Menlo, monospace;
}
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: var(--font-body); background: var(--coca-cream); color: var(--coca-slate); -webkit-font-smoothing: antialiased; }

/* ── Navbar ── */
.nav {
  background: white;
  border-bottom: 1px solid var(--coca-gray-light);
  position: sticky; top: 0; z-index: 100;
  padding: 0 40px;
  height: 68px;
  display: flex; align-items: center; justify-content: space-between;
  box-shadow: 0 1px 6px rgba(0,0,0,0.06);
}
.nav-brand { display: flex; align-items: center; gap: 20px; }
.nav-logo { height: 64px; width: auto; display: block; }
.nav-divider { width: 1px; height: 34px; background: var(--coca-gray-light); }
.nav-title {
  font-family: var(--font-display);
  font-style: italic;
  font-size: 1.9rem;
  font-weight: 700;
  color: var(--coca-red);
  line-height: 1;
}
.nav-right { display: flex; align-items: center; gap: 10px; }
.nav-right label { font-family: var(--font-mono); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--coca-gray); font-weight: 600; }
.nav-right select { padding: 6px 12px; border: 1px solid var(--coca-red); border-radius: 8px; font-size: 0.82rem; color: var(--coca-red); font-weight: 600; background: white; cursor: pointer; outline: none; }
.nav-right select:focus { box-shadow: 0 0 0 2px rgba(244,0,9,0.15); }

/* ── KPI strip ── */
.kpi-strip {
  background: var(--coca-red);
  border-bottom: none;
  padding: 32px 40px;
  display: flex; gap: 0; flex-wrap: wrap; align-items: stretch;
  position: relative; overflow: hidden;
}
.kpi-bubble {
  position: absolute; border-radius: 50%;
  background: rgba(255,255,255,0.18);
  animation: bubble-rise var(--dur,3s) var(--delay,0s) infinite ease-in;
  bottom: -20px;
}
@keyframes bubble-rise {
  0%   { transform: translateY(0) scale(1); opacity: 0; }
  15%  { opacity: 1; }
  85%  { opacity: 0.4; }
  100% { transform: translateY(-130px) scale(0.4); opacity: 0; }
}
.kpi-item {
  display: flex; flex-direction: column; align-items: flex-start; gap: 4px;
  padding: 0 44px 0 0;
  margin-right: 44px;
  border-right: 1px solid rgba(255,255,255,0.25);
  position: relative; z-index: 1;
}
.kpi-item:last-child { border-right: none; padding-right: 0; margin-right: 0; }
.kpi-num {
  font-family: var(--font-display);
  font-style: italic;
  font-size: 2.8rem;
  font-weight: 700;
  color: white;
  line-height: 1;
}
.kpi-lbl {
  font-family: var(--font-mono);
  font-size: 0.65rem;
  text-transform: uppercase;
  letter-spacing: 0.12em;
  color: rgba(255,255,255,0.75);
}

/* ── Quota bar ── */
.quota-bar {
  background: var(--coca-cream);
  border-bottom: 1px solid rgba(0,0,0,0.06);
  padding: 24px 40px;
  display: flex; gap: 20px; flex-wrap: wrap; align-items: stretch; justify-content: center;
}
.quota-item {
  display: flex; flex-direction: column; gap: 8px;
  flex: 1; min-width: 200px; max-width: 280px;
  background: white;
  border-radius: 14px;
  padding: 18px 20px;
  box-shadow: 0 2px 8px rgba(0,0,0,0.06), 0 8px 24px rgba(0,0,0,0.04);
  border: 1px solid rgba(0,0,0,0.05);
}
.quota-label { font-family: var(--font-mono); font-size: 0.62rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--coca-gray); display: flex; justify-content: space-between; align-items: center; }
.quota-label-icon { font-size: 1rem; }
.quota-track { height: 5px; background: var(--coca-gray-light); border-radius: 99px; overflow: hidden; }
.quota-fill { height: 100%; border-radius: 99px; transition: width .4s ease; }
.qf-llm   { background: linear-gradient(90deg, var(--coca-red), #ff4d53); }
.qf-image { background: linear-gradient(90deg, #b8860b, var(--coca-gold)); }
.qf-video { background: linear-gradient(90deg, #6366f1, #818cf8); }
.qf-zero  { background: var(--coca-gray-light); }
.quota-sub { font-family: var(--font-mono); font-size: 0.6rem; color: var(--coca-gray); }
.quota-sep { display: none; }

/* ── Filters ── */
.filters { background: white; padding: 12px 40px; border-bottom: 1px solid var(--coca-gray-light); display: flex; gap: 16px; flex-wrap: wrap; align-items: center; }
.filter-group { display: flex; align-items: center; gap: 8px; }
.filter-group label { font-family: var(--font-mono); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--coca-gray); font-weight: 600; }
select { padding: 6px 12px; border: 1px solid var(--coca-gray-light); border-radius: 8px; font-size: 0.82rem; color: var(--coca-slate); background: white; cursor: pointer; outline: none; }
select:focus { border-color: var(--coca-red); }
.filter-sep { width: 1px; height: 20px; background: var(--coca-gray-light); }

/* ── Grid ── */
.grid-container { padding: 32px 40px; }
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(300px, 1fr));
  gap: 16px;
}

/* ── Cards ── */
.card {
  background: white; border-radius: 16px;
  border: 1px solid rgba(0,0,0,0.06);
  box-shadow: 0 1px 3px rgba(0,0,0,0.04), 0 8px 24px rgba(0,0,0,0.04);
  overflow: hidden; transition: transform .2s ease, box-shadow .2s ease;
  position: relative;
}
.card:hover { transform: translateY(-3px); box-shadow: 0 6px 16px rgba(0,0,0,0.08), 0 24px 48px rgba(0,0,0,0.06); }

.card-visual {
  position: relative; aspect-ratio: 1;
  background: linear-gradient(135deg, #f0ede8 0%, #e8dfd4 100%);
  display: flex; align-items: center; justify-content: center; overflow: hidden;
}
.card-visual.fmt-portrait { aspect-ratio: 9 / 16; max-height: 360px; }
.card-visual img { width: 100%; height: 100%; object-fit: cover; cursor: zoom-in; transition: transform .3s ease; }
.card-visual img:hover { transform: scale(1.02); }
.card-visual-placeholder {
  text-align: center; color: var(--coca-gray); padding: 32px;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px;
}
.placeholder-icon {
  width: 48px; height: 48px; opacity: 0.25;
  background: var(--coca-red); border-radius: 12px;
  display: flex; align-items: center; justify-content: center;
}
.placeholder-icon svg { width: 24px; height: 24px; fill: white; }
.placeholder-fmt { font-family: var(--font-mono); font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--coca-gray); }

.card-body { padding: 20px 20px 14px; }
.card-meta { display: flex; gap: 6px; flex-wrap: wrap; margin-bottom: 12px; }

/* ── Badges ── */
.badge { padding: 3px 9px; border-radius: 6px; font-family: var(--font-mono); font-size: 0.67rem; font-weight: 700; text-transform: uppercase; letter-spacing: 0.05em; }
.b-country { background: var(--coca-red); color: white; }
.b-format  { background: var(--coca-slate); color: white; }
.b-pass    { background: #d1fae5; color: #065f46; }
.b-review  { background: #fef3c7; color: #92400e; }
.b-reject  { background: #fee2e2; color: #991b1b; }
.b-block   { background: #fee2e2; color: #991b1b; }
.b-flag    { background: #fef3c7; color: #92400e; }
.b-na      { background: var(--coca-gray-light); color: var(--coca-gray); }

/* ── Copy ── */
.copy-var {
  background: var(--coca-cream); border-radius: 10px; border: 1px solid rgba(0,0,0,0.04);
  padding: 12px 14px; margin-bottom: 8px;
}
.copy-var:last-child { margin-bottom: 0; }
.var-num { font-family: var(--font-mono); font-size: 0.62rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--coca-red); font-weight: 700; margin-bottom: 6px; }
.copy-headline { font-family: var(--font-display); font-style: italic; font-size: 1.05rem; font-weight: 700; color: var(--coca-slate); line-height: 1.3; margin-bottom: 4px; }
.copy-headline-en { font-size: 0.75rem; font-style: italic; color: var(--coca-gray); margin-bottom: 6px; line-height: 1.3; }
.copy-body { font-size: 0.82rem; color: var(--coca-gray); line-height: 1.6; margin-bottom: 6px; }
.copy-body-en { font-size: 0.72rem; color: rgba(107,107,107,0.7); font-style: italic; line-height: 1.4; margin-bottom: 8px; }
.copy-cta {
  display: inline-block; margin-top: 2px;
  font-size: 0.72rem; font-weight: 700; color: white;
  background: var(--coca-red); border-radius: 9999px;
  padding: 4px 12px; letter-spacing: 0.02em;
}
.copy-cta::after { content: ' →'; }

.card-footer { padding: 10px 20px 14px; display: flex; align-items: center; justify-content: space-between; }
.model-tag { font-family: var(--font-mono); font-size: 0.65rem; color: var(--coca-gray); background: var(--coca-gray-light); padding: 3px 8px; border-radius: 4px; }
.char-count { font-family: var(--font-mono); font-size: 0.65rem; color: var(--coca-gray); }

.compliance-note { margin: 0 20px 10px; font-size: 0.72rem; color: #92400e; background: #fef3c7; border: 1px solid #fde68a; padding: 8px 12px; border-radius: 8px; line-height: 1.4; }
.compliance-note::before { content: '⚠ '; }

/* ── Video card ── */
.video-card { border: 2px solid var(--coca-gold); }
.video-badge { position: absolute; top: 10px; right: 10px; background: var(--coca-gold); color: var(--coca-slate); font-family: var(--font-mono); font-size: 0.65rem; font-weight: 700; text-transform: uppercase; padding: 3px 8px; border-radius: 4px; }

/* ── Card actions overlay ── */
.card-actions {
  position: absolute; top: 8px; right: 8px; z-index: 10;
  display: flex; gap: 6px;
  opacity: 0; transition: opacity .15s ease;
}
.card:hover .card-actions { opacity: 1; }
.btn-icon {
  width: 32px; height: 32px; border-radius: 8px; border: none; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  font-size: 0.85rem; transition: transform .15s ease;
}
.btn-icon:hover { transform: scale(1.1); }
.btn-delete { background: rgba(244,0,9,0.9); color: white; }
.btn-delete:hover { background: var(--coca-red); }
.btn-regen-active { background: rgba(26,26,26,0.85); color: white; }
.btn-regen-active:hover { background: var(--coca-slate); }

/* ── Trash ── */
.trash-toggle {
  display: inline-flex; align-items: center; gap: 8px; cursor: pointer;
  background: none; border: 1px solid var(--coca-gray-light); border-radius: 8px;
  padding: 6px 14px; font-family: var(--font-mono); font-size: 0.72rem;
  color: var(--coca-gray); margin: 0 40px 16px; transition: border-color .15s;
}
.trash-toggle:hover { border-color: var(--coca-red); color: var(--coca-red); }
.trash-count { background: var(--coca-red); color: white; border-radius: 99px; padding: 1px 6px; font-size: 0.6rem; font-weight: 700; }
.trash-section { padding: 0 40px 40px; }
.trash-header {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 16px; padding-bottom: 12px;
  border-bottom: 2px solid var(--coca-gray-light);
}
.trash-title { font-family: var(--font-mono); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--coca-gray); }
.btn-empty-trash {
  font-family: var(--font-mono); font-size: 0.65rem; color: var(--coca-gray);
  background: none; border: 1px solid var(--coca-gray-light); border-radius: 6px;
  padding: 4px 10px; cursor: pointer;
}
.btn-empty-trash:hover { border-color: var(--coca-red); color: var(--coca-red); }
.card-trashed { opacity: 0.7; }
.card-trashed::after { content: ''; position: absolute; inset: 0; border-radius: 16px; border: 2px dashed var(--coca-gray-light); pointer-events: none; }
.trash-card-actions { padding: 10px 18px; display: flex; gap: 8px; border-top: 1px solid var(--coca-gray-light); }
.btn-restore { flex: 1; padding: 7px; border-radius: 8px; border: 1px solid var(--coca-gray-light); background: white; color: var(--coca-slate); font-size: 0.75rem; font-weight: 600; cursor: pointer; transition: border-color .15s; }
.btn-restore:hover { border-color: var(--success); color: var(--success); }
.btn-regen { flex: 1; padding: 7px 14px; border-radius: 9999px; border: none; background: var(--coca-red); color: white; font-size: 0.75rem; font-weight: 700; cursor: pointer; transition: transform .15s ease, box-shadow .15s ease; }
.btn-regen:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgba(244,0,9,0.35); }
.btn-regen:disabled { opacity: 0.5; cursor: not-allowed; transform: none; box-shadow: none; }
.regen-hint { font-family: var(--font-mono); font-size: 0.62rem; color: var(--coca-gray); padding: 4px 18px 10px; display: none; background: #f9f9f6; border-top: 1px solid var(--coca-gray-light); }

/* ── Lightbox ── */
.lightbox { display: none; position: fixed; inset: 0; z-index: 1000; background: rgba(26,26,26,0.92); backdrop-filter: blur(6px); align-items: center; justify-content: center; padding: 24px; }
.lightbox.open { display: flex; }
.lightbox-inner { position: relative; max-width: 90vw; max-height: 90vh; }
.lightbox-inner img { max-width: 90vw; max-height: 85vh; object-fit: contain; border-radius: 16px; box-shadow: 0 32px 80px rgba(0,0,0,0.5); }
.lightbox-meta { position: absolute; bottom: -36px; left: 0; right: 0; text-align: center; font-family: var(--font-mono); font-size: 0.68rem; text-transform: uppercase; letter-spacing: 0.1em; color: rgba(255,255,255,0.5); }
.lightbox-close { position: absolute; top: -44px; right: 0; width: 36px; height: 36px; border-radius: 9999px; border: none; background: rgba(255,255,255,0.15); color: white; font-size: 1.1rem; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: background .15s; }
.lightbox-close:hover { background: var(--coca-red); }

/* ── No results / Footer ── */
.no-results { text-align: center; padding: 60px 20px; color: var(--coca-gray); display: none; }
footer { border-top: 1px solid var(--coca-gray-light); margin-top: 20px; padding: 20px 40px; display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 12px; }
.footer-brand { font-family: var(--font-display); font-style: italic; font-weight: 700; color: var(--coca-red); font-size: 1rem; }
.footer-legal { font-size: 0.7rem; color: var(--coca-gray); max-width: 600px; line-height: 1.5; }

/* ── Loading overlay ── */
.loading-overlay { position: fixed; inset: 0; z-index: 10000; background: rgba(26,26,26,0.9); backdrop-filter: blur(6px); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 20px; color: white; }
.loading-spinner { width: 50px; height: 50px; border: 5px solid rgba(255,255,255,0.15); border-top-color: var(--coca-red); border-radius: 50%; animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.loading-text { font-family: var(--font-display); font-style: italic; font-size: 1.2rem; font-weight: 700; color: var(--coca-cream); }
</style>
</head>
<body>

<!-- NAVBAR -->
<nav class="nav">
  <div class="nav-brand">
    {% if logo_uri %}<img class="nav-logo" src="{{ logo_uri }}" alt="Coca-Cola">{% else %}<span style="font-family:Georgia,serif;font-style:italic;font-weight:700;font-size:1.8rem;color:var(--coca-red)">Coca-Cola</span>{% endif %}
    <div class="nav-divider"></div>
    <span class="nav-title">Pulse Studio</span>
  </div>
</nav>

<!-- KPI STRIP -->
<div class="kpi-strip">
  <!-- bulles de carbonatation -->
  <span class="kpi-bubble" style="--dur:2.8s;--delay:0s;  left:5%;  width:10px;height:10px;"></span>
  <span class="kpi-bubble" style="--dur:3.5s;--delay:0.4s;left:10%; width:6px; height:6px;"></span>
  <span class="kpi-bubble" style="--dur:2.2s;--delay:1.1s;left:18%; width:14px;height:14px;"></span>
  <span class="kpi-bubble" style="--dur:4.0s;--delay:0.7s;left:25%; width:7px; height:7px;"></span>
  <span class="kpi-bubble" style="--dur:3.1s;--delay:1.8s;left:33%; width:11px;height:11px;"></span>
  <span class="kpi-bubble" style="--dur:2.6s;--delay:0.3s;left:42%; width:5px; height:5px;"></span>
  <span class="kpi-bubble" style="--dur:3.8s;--delay:1.3s;left:50%; width:9px; height:9px;"></span>
  <span class="kpi-bubble" style="--dur:2.9s;--delay:0.9s;left:58%; width:13px;height:13px;"></span>
  <span class="kpi-bubble" style="--dur:3.3s;--delay:2.1s;left:66%; width:6px; height:6px;"></span>
  <span class="kpi-bubble" style="--dur:2.4s;--delay:0.6s;left:74%; width:8px; height:8px;"></span>
  <span class="kpi-bubble" style="--dur:4.2s;--delay:1.5s;left:82%; width:12px;height:12px;"></span>
  <span class="kpi-bubble" style="--dur:3.0s;--delay:0.2s;left:90%; width:7px; height:7px;"></span>
  <span class="kpi-bubble" style="--dur:2.7s;--delay:2.4s;left:96%; width:10px;height:10px;"></span>
  <!-- stats -->
  <div class="kpi-item">
    <span class="kpi-num">{{ total_cards }}</span>
    <span class="kpi-lbl">Variations</span>
  </div>
  <div class="kpi-item">
    <span class="kpi-num">{{ countries|length }}</span>
    <span class="kpi-lbl">Marchés</span>
  </div>
  <div class="kpi-item">
    <span class="kpi-num">{{ formats|length }}</span>
    <span class="kpi-lbl">Formats</span>
  </div>
  <div class="kpi-item">
    <span class="kpi-num">{{ pass_count }}</span>
    <span class="kpi-lbl">Brand PASS</span>
  </div>
  {% if block_count > 0 %}
  <div class="kpi-item">
    <span class="kpi-num" style="color:rgba(255,255,100,0.9)">{{ block_count }}</span>
    <span class="kpi-lbl">Compliance BLOCK</span>
  </div>
  {% endif %}
  <!-- thématique -->
  <div class="kpi-item" style="border-right:none;margin-left:auto;padding-right:0;align-items:flex-end;">
    <span class="kpi-lbl" style="margin-bottom:4px;">Thématique</span>
    <select id="campaignTheme" onchange="changeTheme(this.value)" style="background:rgba(255,255,255,0.15);border:1px solid rgba(255,255,255,0.35);border-radius:8px;color:white;font-weight:700;font-size:0.82rem;padding:5px 10px;cursor:pointer;backdrop-filter:blur(4px);">
      <option value="summer" {% if current_theme == 'summer' %}selected{% endif %} style="color:#1A1A1A">☀️ Estivale (Été)</option>
      <option value="christmas" {% if current_theme == 'christmas' %}selected{% endif %} style="color:#1A1A1A">🎄 Noël & Hiver</option>
      <option value="worldcup" {% if current_theme == 'worldcup' %}selected{% endif %} style="color:#1A1A1A">⚽ Coupe du Monde</option>
      <option value="olympics" {% if current_theme == 'olympics' %}selected{% endif %} style="color:#1A1A1A">🏅 Jeux Olympiques</option>
      <option value="music" {% if current_theme == 'music' %}selected{% endif %} style="color:#1A1A1A">🎵 Coke Studio & Festivals</option>
      <option value="gaming" {% if current_theme == 'gaming' %}selected{% endif %} style="color:#1A1A1A">🎮 Coke Gaming & E-Sports</option>
      <option value="movienight" {% if current_theme == 'movienight' %}selected{% endif %} style="color:#1A1A1A">🍿 Soirée Cinéma</option>
      <option value="springpicnic" {% if current_theme == 'springpicnic' %}selected{% endif %} style="color:#1A1A1A">🌸 Pique-Nique de Printemps</option>
      <option value="halloween" {% if current_theme == 'halloween' %}selected{% endif %} style="color:#1A1A1A">🎃 Halloween & Frissons</option>
      <option value="lunarnewyear" {% if current_theme == 'lunarnewyear' %}selected{% endif %} style="color:#1A1A1A">🏮 Nouvel An Lunaire</option>
      <option value="backtoschool" {% if current_theme == 'backtoschool' %}selected{% endif %} style="color:#1A1A1A">🎒 Rentrée & Retrouvailles</option>
      <option value="valentines" {% if current_theme == 'valentines' %}selected{% endif %} style="color:#1A1A1A">💖 Saint-Valentin & Partage</option>
    </select>
  </div>
</div>

<!-- FILTERS (sous la KPI bar) -->
<div class="filters">
  <div class="filter-group">
    <label>Pays</label>
    <select id="fCountry" onchange="filter()">
      <option value="">Tous</option>
      {% for c in countries %}<option>{{ c }}</option>{% endfor %}
    </select>
  </div>
  <div class="filter-sep"></div>
  <div class="filter-group">
    <label>Format</label>
    <select id="fFormat" onchange="filter()">
      <option value="">Tous</option>
      {% for f in formats %}<option>{{ f }}</option>{% endfor %}
    </select>
  </div>
  <div class="filter-sep"></div>
  <div class="filter-group">
    <label>Brand</label>
    <select id="fBrand" onchange="filter()">
      <option value="">Tous</option>
      <option>PASS</option><option>REVIEW</option><option>REJECT</option><option>N/A</option>
    </select>
  </div>
  <div class="filter-sep"></div>
  <div class="filter-group">
    <label>Legal</label>
    <select id="fLegal" onchange="filter()">
      <option value="">Tous</option>
      <option>PASS</option><option>FLAG</option><option>BLOCK</option>
    </select>
  </div>
</div>

<!-- QUOTA BAR -->
<div class="quota-bar">
  <div class="quota-item">
    <div class="quota-label">
      <span>✍️ Texte · {{ quota.llm.label }}</span>
      <span style="color:var(--coca-red);font-weight:700;">{{ quota.llm.remaining }} restantes</span>
    </div>
    <div class="quota-track">
      <div class="quota-fill {% if quota.llm.pct_remaining > 0 %}qf-llm{% else %}qf-zero{% endif %}" style="width:{{ quota.llm.pct_remaining }}%"></div>
    </div>
    <div class="quota-sub">{{ quota.llm.calls }} appels · {{ quota.llm.pct_remaining }}% restant</div>
  </div>
  <div class="quota-item">
    <div class="quota-label">
      <span>🖼 Image · {{ quota.image.label }}</span>
      <span style="color:var(--coca-gold);font-weight:700;">{% if quota.image.source == 'diffusers_mps' %}∞ local{% elif quota.image.source == 'imagen4' %}{{ quota.image.calls }} générées{% else %}Payant{% endif %}</span>
    </div>
    <div class="quota-track">
      <div class="quota-fill {% if quota.image.pct > 0 %}qf-image{% else %}qf-zero{% endif %}" style="width:{{ quota.image.pct }}%"></div>
    </div>
    <div class="quota-sub">{{ quota.image.calls }} image(s) · {{ quota.image.source }}</div>
  </div>
  <div class="quota-item">
    <div class="quota-label">
      <span>🎬 Vidéo · {{ quota.video.label }}</span>
      <span style="color:#6366f1;font-weight:700;">{{ quota.video.remaining }}/{{ quota.video.limit }} restantes</span>
    </div>
    <div class="quota-track">
      <div class="quota-fill {% if quota.video.pct_remaining > 0 %}qf-video{% else %}qf-zero{% endif %}" style="width:{{ quota.video.pct_remaining }}%"></div>
    </div>
    <div class="quota-sub">{{ quota.video.calls }} vidéo(s) · {{ quota.video.pct_remaining }}% restant</div>
  </div>
</div>

<!-- GRID -->
<div class="grid-container">
<div class="grid" id="grid">
  {% for card in active_cards %}
      <div class="card {% if card.video_path %}video-card{% endif %}"
        id="card-{{ card.id }}"
        data-country="{{ card.country }}"
        data-format="{{ card.format_name }}"
        data-brand="{{ card.brand_status }}"
        data-legal="{{ card.compliance_status }}"
        data-img="{{ card.image_path or '' }}">

        <div class="card-actions">
          <button class="btn-icon btn-regen-active" title="Régénérer" onclick="event.stopPropagation(); regenCard('{{ card.id }}', '{{ card.country }}', '{{ card.format_name }}')">⟳</button>
          <button class="btn-icon btn-delete" title="Corbeille" onclick="event.stopPropagation(); trashCard('{{ card.id }}')">🗑</button>
        </div>

        <div class="card-visual {% if 'tiktok' in card.format_name or '9x16' in card.format_name %}fmt-portrait{% endif %}">
          {% if card.image_path %}
            <img id="img-card-{{ card.id }}" src="{{ card.image_path }}" alt="{{ card.country }} {{ card.format_name }}" loading="lazy"
                 onclick="openLightbox(this.src, '{{ card.country }}', '{{ card.format_name }}')">
          {% elif card.video_path %}
            <video src="{{ card.video_path }}" autoplay muted loop playsinline style="width:100%;height:100%;object-fit:cover"></video>
            <div class="video-badge">Veo3 · 8s</div>
          {% else %}
            <div class="card-visual-placeholder" id="placeholder-card-{{ card.id }}">
              <div class="placeholder-icon"><svg viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg"><path d="M15.232 5.232l3.536 3.536M9 11l6.536-6.536a2 2 0 012.828 0l.172.172a2 2 0 010 2.828L12 14H9v-3z"/></svg></div>
              <div class="placeholder-fmt">{{ card.format_name }}</div>
            </div>
          {% endif %}
        </div>

        <div class="card-body">
          <div class="card-meta">
            <span class="badge b-format">{{ card.format_name }}</span>
            <span class="badge b-{{ card.brand_status|lower }}">Brand: {{ card.brand_status }}</span>
            <span class="badge b-{{ card.compliance_status|lower }}">Legal: {{ card.compliance_status }}</span>
          </div>
          {% for v in card.copy_variations %}
          <div class="copy-var">
            <div class="var-num">Variation {{ loop.index }}</div>
            <div class="copy-headline">{{ v.headline }}</div>
            {% if v.headline_en and v.headline_en != v.headline %}<div class="copy-headline-en">{{ v.headline_en }}</div>{% endif %}
            {% if v.body %}<div class="copy-body">{{ v.body }}</div>{% if v.body_en and v.body_en != v.body %}<div class="copy-body-en">{{ v.body_en }}</div>{% endif %}{% endif %}
            <div class="copy-cta">{{ v.cta }}</div>
          </div>
          {% endfor %}
        </div>

        {% if card.compliance_note %}<div class="compliance-note">{{ card.compliance_note }}</div>{% endif %}

        <div class="card-footer">
          {% if card.copy_variations %}
          <span class="model-tag">{{ card.copy_variations[0].model_used }}</span>
          <span class="char-count">{{ card.copy_variations[0].char_count }}c</span>
          {% endif %}
        </div>
      </div>
  {% endfor %}
</div>
<div class="no-results" id="noResults">Aucune variation ne correspond aux filtres.</div>
</div>

<!-- TRASH -->
<button class="trash-toggle" id="trashToggle" onclick="toggleTrash()" {% if trashed_cards|length == 0 %}style="display:none"{% endif %}>
  🗑 Corbeille <span class="trash-count" id="trashCount">{{ trashed_cards|length }}</span>
</button>

<div class="trash-section" id="trashSection" style="display:none">
  <div class="trash-header">
    <div class="trash-title">Corbeille — <span id="trashLabel">{{ trashed_cards|length }}</span> élément(s)</div>
    <button class="btn-empty-trash" onclick="emptyTrash()">Vider la corbeille</button>
  </div>
  <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(300px,1fr));gap:16px;" id="trashGrid">
    {% for card in trashed_cards %}
    <div class="card card-trashed {% if card.video_path %}video-card{% endif %}"
      id="card-{{ card.id }}"
      data-country="{{ card.country }}"
      data-format="{{ card.format_name }}"
      data-brand="{{ card.brand_status }}"
      data-legal="{{ card.compliance_status }}">

      <div class="card-visual {% if 'tiktok' in card.format_name or '9x16' in card.format_name %}fmt-portrait{% endif %}">
        {% if card.image_path %}
          <img src="{{ card.image_path }}" alt="{{ card.country }} {{ card.format_name }}" loading="lazy" onclick="openLightbox(this.src, '{{ card.country }}', '{{ card.format_name }}')">
        {% elif card.video_path %}
          <video src="{{ card.video_path }}" autoplay muted loop playsinline style="width:100%;height:100%;object-fit:cover"></video>
        {% else %}
          <div class="card-visual-placeholder"><div class="placeholder-fmt">{{ card.format_name }}</div></div>
        {% endif %}
      </div>

      <div class="card-body">
        <div class="card-meta">
          <span class="badge b-country">{{ card.country }}</span>
          <span class="badge b-format">{{ card.format_name }}</span>
          <span class="badge b-{{ card.brand_status|lower }}">Brand: {{ card.brand_status }}</span>
          <span class="badge b-{{ card.compliance_status|lower }}">Legal: {{ card.compliance_status }}</span>
        </div>
        {% for v in card.copy_variations %}
        <div class="copy-var">
          <div class="var-num">Variation {{ loop.index }}</div>
          <div class="copy-headline">{{ v.headline }}</div>
          {% if v.body %}<div class="copy-body">{{ v.body }}</div>{% endif %}
          <div class="copy-cta">{{ v.cta }}</div>
        </div>
        {% endfor %}
      </div>

      <div class="trash-card-actions">
        <button class="btn-restore" onclick="restoreCard('{{ card.id }}')">↩ Restaurer</button>
        <button class="btn-regen" id="regen-{{ card.id }}" onclick="regenCard('{{ card.id }}','{{ card.country }}','{{ card.format_name }}')">⟳ Régénérer</button>
      </div>
      <div class="regen-hint" id="hint-{{ card.id }}"></div>
    </div>
    {% endfor %}
  </div>
</div>

<!-- LIGHTBOX -->
<div class="lightbox" id="lightbox" onclick="closeLightbox(event)">
  <div class="lightbox-inner">
    <button class="lightbox-close" onclick="closeLightbox()">×</button>
    <img id="lightbox-img" src="" alt="">
    <div class="lightbox-meta" id="lightbox-meta"></div>
  </div>
</div>

<footer>
  <div class="footer-brand">Pulse Studio</div>
  <div class="footer-legal">{{ legal_mention }}</div>
</footer>

<script>
function openLightbox(src, country, fmt) {
  document.getElementById('lightbox-img').src = src;
  document.getElementById('lightbox-meta').textContent = country + ' · ' + fmt;
  document.getElementById('lightbox').classList.add('open');
  document.body.style.overflow = 'hidden';
}
function closeLightbox(e) {
  if (e && e.target !== document.getElementById('lightbox') && !e.target.classList.contains('lightbox-close')) return;
  document.getElementById('lightbox').classList.remove('open');
  document.body.style.overflow = '';
}
document.addEventListener('keydown', e => { if (e.key === 'Escape') closeLightbox({target: document.getElementById('lightbox')}); });

function filter() {
  const c = document.getElementById('fCountry').value;
  const f = document.getElementById('fFormat').value;
  const b = document.getElementById('fBrand').value;
  const l = document.getElementById('fLegal').value;
  let visible = 0;
  document.querySelectorAll('#grid .card').forEach(card => {
    const show = (!c || card.dataset.country === c) && (!f || card.dataset.format === f) && (!b || card.dataset.brand === b) && (!l || card.dataset.legal === l);
    card.style.display = show ? '' : 'none';
    if (show) visible++;
  });
  document.getElementById('noResults').style.display = visible === 0 ? 'block' : 'none';
}

function toggleTrash() {
  const sec = document.getElementById('trashSection');
  sec.style.display = sec.style.display === 'none' ? '' : 'none';
}

async function trashCard(id) {
  try {
    const r = await fetch('/api/trash', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({card_id:id})});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    window.location.reload();
  } catch(e) { alert('Erreur : ' + e.message); }
}

async function restoreCard(id) {
  try {
    const r = await fetch('/api/restore', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({card_id:id})});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    window.location.reload();
  } catch(e) { alert('Erreur : ' + e.message); }
}

async function emptyTrash() {
  if (!confirm('Vider la corbeille ? Action irréversible.')) return;
  try {
    const r = await fetch('/api/empty_trash', {method:'POST'});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    window.location.reload();
  } catch(e) { alert('Erreur : ' + e.message); }
}

async function regenCard(id, country, format) {
  const btn = document.getElementById('regen-' + id) || document.querySelector('#card-' + id + ' .btn-regen-active');
  const hint = document.getElementById('hint-' + id);
  if (btn) { btn.disabled = true; btn.textContent = '⟳ Génération...'; }
  if (hint) hint.style.display = 'none';
  try {
    const r = await fetch('/api/regen', {
      method:'POST', headers:{'Content-Type':'application/json'},
      body:JSON.stringify({card_id:id, country, format}),
      signal:AbortSignal.timeout(120000)
    });
    if (!r.ok) { const d = await r.json().catch(()=>({})); throw new Error(d.error||('HTTP '+r.status)); }
    window.location.reload();
  } catch(e) {
    if (hint) { hint.style.display=''; hint.textContent='Erreur : '+e.message; }
    else alert('Erreur : ' + e.message);
    if (btn) { btn.disabled=false; btn.textContent=btn.classList.contains('btn-regen-active')?'⟳':'⟳ Régénérer'; }
  }
}

async function changeTheme(newTheme) {
  const names = {summer:'Estivale (Été)',christmas:'Noël & Hiver',worldcup:'Coupe du Monde',olympics:'Jeux Olympiques',music:'Coke Studio & Festivals',gaming:'Coke Gaming & E-Sports',movienight:'Soirée Cinéma',springpicnic:'Pique-Nique de Printemps',halloween:'Halloween & Frissons',lunarnewyear:'Nouvel An Lunaire',backtoschool:'Rentrée & Retrouvailles',valentines:'Saint-Valentin & Partage'};
  if (!confirm('Changer la thématique vers "' + (names[newTheme]||newTheme) + '" ? Cela va relancer la génération de tous les visuels et textes.')) {
    document.getElementById('campaignTheme').value = "{{ current_theme }}"; return;
  }
  const overlay = document.getElementById('loadingOverlay');
  const txt = document.getElementById('loadingText');
  if (overlay) overlay.style.display = 'flex';
  if (txt) txt.textContent = 'Changement de thématique en cours...';
  try {
    const r = await fetch('/api/change_theme', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({theme:newTheme}),signal:AbortSignal.timeout(300000)});
    if (!r.ok) { const d = await r.json().catch(()=>({})); throw new Error(d.error||('HTTP '+r.status)); }
    window.location.reload();
  } catch(e) {
    if (overlay) overlay.style.display = 'none';
    alert('Erreur : ' + e.message);
    document.getElementById('campaignTheme').value = "{{ current_theme }}";
  }
}
</script>

<div class="loading-overlay" id="loadingOverlay" style="display:none">
  <div class="loading-spinner"></div>
  <div class="loading-text" id="loadingText">Régénération de la campagne...</div>
</div>

</body>
</html>"""


_DEFAULT_QUOTA = {
    "llm":   {"calls": 0, "limit": 1500, "pct_remaining": 100, "label": "gemini-flash-lite", "remaining": 1500},
    "image": {"calls": 0, "pct": 0, "label": "Non disponible", "source": "none"},
    "video": {"calls": 0, "limit": 2, "pct_remaining": 100, "remaining": 2, "label": "Veo3"},
}


def build_preview(campaign_name: str, cards: list[dict], output_dir: Path, quota: dict | None = None, theme: str = "summer") -> Path:
    for idx, card in enumerate(cards):
        if "id" not in card:
            card["id"] = f"{card['country']}_{card['format_name']}_{idx}"
        if "status" not in card:
            card["status"] = "active"

    active_cards = [c for c in cards if c.get("status", "active") == "active"]
    trashed_cards = [c for c in cards if c.get("status") == "trashed"]

    countries = sorted(set(c["country"] for c in active_cards))
    formats = sorted(set(c["format_name"] for c in active_cards))
    pass_count = sum(1 for c in active_cards if c.get("brand_status") == "PASS")
    block_count = sum(1 for c in active_cards if c.get("compliance_status") == "BLOCK")

    import json
    cards_json_path = output_dir / "cards.json"
    state = {"theme": theme, "cards": cards}
    cards_json_path.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")

    if quota:
        quota_json_path = output_dir / "quota.json"
        quota_json_path.write_text(json.dumps(quota, indent=2, ensure_ascii=False), encoding="utf-8")

    html = Template(TEMPLATE).render(
        campaign_name=campaign_name,
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M"),
        active_cards=active_cards,
        trashed_cards=trashed_cards,
        countries=countries,
        formats=formats,
        total_cards=len(active_cards),
        pass_count=pass_count,
        block_count=block_count,
        legal_mention=LEGAL_MENTION,
        quota=quota or _DEFAULT_QUOTA,
        logo_uri=_logo_data_uri(),
        current_theme=theme,
    )

    preview_path = output_dir / "preview.html"
    preview_path.write_text(html, encoding="utf-8")
    return preview_path


def build_zip(output_dir: Path, campaign_name: str) -> Path:
    zip_path = output_dir.parent / f"{campaign_name}_export"
    shutil.make_archive(str(zip_path), "zip", output_dir)
    return Path(str(zip_path) + ".zip")

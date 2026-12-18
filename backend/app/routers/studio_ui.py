"""Tomey General Company, LLC — Qwen Book Studio Web UI (Flat Tomey General Crimson + Turquoise AENEAS standard)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

STUDIO_HTML = r"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Tomey General Company — Qwen Book Studio</title>
  <link rel="icon" href="/brand/logo.png" type="image/png" />
  <meta name="theme-color" content="#d8001b" />
  <style>
    :root {
      --crimson: #d8001b;
      --crimson-btn: #c9031e;
      --crimson-hover: #ad0219;
      --crimson-dark: #9e0217;
      --teal: #00c2be;
      --teal-sub: rgba(0, 0, 0, 0.08);
      --teal-console: rgba(0, 0, 0, 0.20);
      --teal-input: #ffffff;
      --white: #ffffff;
      --ink: #0f172a;
      --muted: rgba(255, 255, 255, 0.90);
      --line: rgba(255, 255, 255, 0.35);
      --line-strong: rgba(255, 255, 255, 0.72);
      --accent: #ffffff;
      --ok: #eafff5;
      --radius: 9px;
    }

    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      min-height: 100%;
      background: var(--crimson);
      color: var(--white);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
      font-size: 15px;
      line-height: 1.45;
      -webkit-font-smoothing: antialiased;
    }

    /* AENEAS Full-Width Page Shell on Crimson Canvas */
    .page {
      max-width: 1440px;
      margin: 0 auto;
      padding: 14px 24px 36px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    /* Top Bar on Crimson (AENEAS exact header structure) */
    .topbar {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      padding: 4px 0;
    }
    .brand {
      display: flex;
      align-items: center;
      gap: 14px;
      border: 0;
      background: transparent;
      color: #ffffff;
      cursor: pointer;
      text-align: left;
      padding: 0;
    }
    .brand img {
      width: 84px;
      height: 84px;
      border-radius: 50%;
      background: #ffffff;
      padding: 5px;
      object-fit: contain;
      display: block;
      flex-shrink: 0;
    }
    .brand-name {
      font-size: 32px;
      font-weight: 800;
      line-height: 1;
      letter-spacing: 0.01em;
    }
    .brand-sub {
      font-size: 13.5px;
      font-weight: 600;
      opacity: 0.92;
      margin-top: 4px;
    }

    .topnav {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
    }
    .nav-btn {
      border: 0;
      border-left: 1px solid var(--line);
      background: transparent;
      color: rgba(255, 255, 255, 0.88);
      padding: 10px 16px;
      font-size: 14.5px;
      font-weight: 700;
      cursor: pointer;
      white-space: nowrap;
      transition: color 0.14s ease;
    }
    .nav-btn:first-child { border-left: 0; }
    .nav-btn:hover,
    .nav-btn.active { color: #ffffff; }
    .nav-btn.active {
      text-decoration: underline;
      text-underline-offset: 7px;
      text-decoration-thickness: 2px;
    }

    /* Flat Turquoise Cards (AENEAS exact card geometry) */
    .card,
    .panel {
      background: var(--teal);
      border-radius: var(--radius);
      padding: 16px 20px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .status-strip {
      flex-direction: row;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
    }
    .status-left {
      display: flex;
      flex-direction: column;
      gap: 4px;
      min-width: 260px;
      flex: 1;
    }
    .status-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 10px;
    }
    .status-title {
      font-size: 17px;
      font-weight: 800;
      display: inline-flex;
      align-items: center;
      gap: 8px;
      text-transform: uppercase;
      letter-spacing: 0.02em;
    }
    .dot {
      width: 10px;
      height: 10px;
      border-radius: 50%;
      display: inline-block;
      background: #ffffff;
      box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.35);
      flex-shrink: 0;
    }
    .dot.paused {
      background: var(--crimson-btn);
      box-shadow: 0 0 0 2px #ffffff;
    }
    .dot.busy {
      background: #ffe066;
      box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.55);
    }

    .status-kv {
      font-size: 13px;
      line-height: 1.45;
      color: var(--white);
      background: rgba(0, 0, 0, 0.12);
      border: 1px solid var(--line);
      border-radius: 7px;
      padding: 8px 11px;
      word-break: break-word;
      font-variant-numeric: tabular-nums;
    }
    .status-strip .status-kv {
      background: transparent;
      border: 0;
      padding: 0;
      font-size: 13.5px;
      opacity: 0.96;
    }
    .status-kv strong { font-weight: 800; }

    .clearance-pill {
      display: inline-flex;
      align-items: center;
      padding: 3px 10px;
      border-radius: 6px;
      font-size: 11.5px;
      font-weight: 800;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      border: 1px solid var(--line-strong);
      background: rgba(0, 0, 0, 0.14);
      color: #ffffff;
    }
    .clearance-pill.passed { background: #007d59; border-color: #ffffff; }
    .clearance-pill.pending { background: rgba(0, 0, 0, 0.16); }
    .clearance-pill.rejected { background: var(--crimson-btn); border-color: #ffffff; }

    .seal-inline {
      width: 50px;
      height: 50px;
      object-fit: contain;
      display: block;
      flex-shrink: 0;
    }

    /* Live Streaming Banner & Toast Notice (AENEAS .banner) */
    .live-banner {
      display: none;
      background: var(--teal);
      border: 2px solid #ffffff;
      border-radius: var(--radius);
      padding: 12px 16px;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      font-size: 14px;
      font-weight: 800;
      font-variant-numeric: tabular-nums;
    }
    .live-banner.visible { display: flex; }

    .toast {
      display: none;
      background: var(--teal);
      border: 2px solid #ffffff;
      border-radius: var(--radius);
      padding: 12px 16px;
      font-size: 14px;
      font-weight: 700;
    }
    .toast.visible { display: block; }
    .toast.err { background: var(--crimson-btn); }

    /* Workspace & Tabs */
    .workspace {
      display: flex;
      flex-direction: column;
      gap: 14px;
      min-width: 0;
    }
    .tab-pane { display: none; flex-direction: column; gap: 14px; }
    .tab-pane.active { display: flex; }

    .panel-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      border-bottom: 1px solid var(--line);
      padding-bottom: 10px;
    }
    .panel-head h2 {
      margin: 0;
      font-size: 19px;
      font-weight: 800;
      letter-spacing: 0.02em;
      text-transform: uppercase;
    }
    .panel-sub {
      font-size: 13.5px;
      color: var(--muted);
      margin: 2px 0 0;
    }

    /* Framed Inner Box inside Turquoise (AENEAS .inner-box) */
    .subcard {
      background: var(--teal-sub);
      border: 1px solid var(--line-strong);
      border-radius: 8px;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      gap: 11px;
    }
    .subcard h3 {
      margin: 0;
      font-size: 15px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.02em;
    }
    .subcard h4 {
      margin: 2px 0;
      font-size: 14px;
      font-weight: 800;
    }

    .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
    .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
    .grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
    .row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

    /* Form Controls — AENEAS crisp white inputs with dark slate text */
    label.field {
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 12.5px;
      font-weight: 800;
      letter-spacing: 0.02em;
    }
    input[type="text"],
    input[type="number"],
    input[type="url"],
    input[type="search"],
    input[type="file"],
    select,
    textarea {
      width: 100%;
      background: #ffffff;
      border: 0;
      border-radius: 6px;
      color: var(--ink);
      padding: 9px 11px;
      font-size: 14px;
      font-weight: 600;
      font-family: inherit;
      outline: none;
    }
    input[type="file"] {
      padding: 7px 9px;
      font-size: 13px;
    }
    input::placeholder,
    textarea::placeholder {
      color: rgba(15, 23, 42, 0.50);
      font-weight: 500;
    }
    input:focus,
    select:focus,
    textarea:focus {
      box-shadow: 0 0 0 2px #ffffff, 0 0 0 4px var(--crimson-btn);
    }
    textarea {
      min-height: 92px;
      resize: vertical;
      line-height: 1.5;
      font-weight: 500;
    }

    label.check {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13px;
      font-weight: 700;
      cursor: pointer;
      background: rgba(255, 255, 255, 0.12);
      border: 1px solid var(--line-strong);
      border-radius: 6px;
      padding: 7px 10px;
      color: #ffffff;
    }
    label.check input[type="checkbox"] {
      width: 16px;
      height: 16px;
      accent-color: var(--crimson-btn);
      cursor: pointer;
      flex-shrink: 0;
    }

    /* Buttons — AENEAS Crimson Primary + Transparent White-Outline Secondary */
    .btn {
      background: var(--crimson-btn);
      color: #ffffff;
      border: 0;
      border-radius: 7px;
      padding: 10px 16px;
      font-size: 13.5px;
      font-weight: 800;
      cursor: pointer;
      transition: background 0.12s ease, transform 0.08s ease;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
      white-space: nowrap;
    }
    .btn:hover { background: var(--crimson-hover); }
    .btn:active { transform: translateY(1px); }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }
    .btn.primary { background: var(--crimson-btn); color: #ffffff; border: 0; }
    .btn.primary:hover { background: var(--crimson-hover); }
    .btn.secondary {
      background: transparent;
      color: #ffffff;
      border: 1px solid var(--line-strong);
    }
    .btn.secondary:hover { background: rgba(255, 255, 255, 0.16); }
    .btn.danger {
      background: var(--crimson-btn);
      color: #ffffff;
      border: 1px solid rgba(255, 255, 255, 0.85);
    }
    .btn.danger:hover { background: var(--crimson-dark); }
    .btn.small { padding: 6px 12px; font-size: 12.5px; }

    /* Stage Stepper — AENEAS White Progress Pill Style */
    .stage-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 10px;
    }
    .stage-box {
      background: rgba(255, 255, 255, 0.08);
      border: 1px solid var(--line);
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .stage-box::before {
      content: "";
      display: block;
      height: 8px;
      border-radius: 999px;
      background: rgba(255, 255, 255, 0.35);
      width: 100%;
    }
    .stage-box.passed {
      background: rgba(255, 255, 255, 0.14);
      border-color: #ffffff;
    }
    .stage-box.passed::before {
      background: #ffffff;
    }
    .stage-name {
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.03em;
    }
    .stage-meta {
      font-size: 11.5px;
      color: var(--muted);
    }

    /* Console & Prose Reading Boxes */
    .console-box {
      background: var(--teal-console);
      border: 1px solid var(--line-strong);
      border-radius: 8px;
      padding: 14px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 12.5px;
      line-height: 1.55;
      white-space: pre-wrap;
      word-break: break-word;
      max-height: 440px;
      overflow-y: auto;
      font-variant-numeric: tabular-nums;
    }
    .prose-box {
      background: var(--teal-console);
      border: 1px solid var(--line-strong);
      border-radius: 8px;
      padding: 18px;
      font-size: 15.5px;
      line-height: 1.72;
      white-space: pre-wrap;
      max-height: 520px;
      overflow-y: auto;
    }

    /* Tables — AENEAS clean hairline rows */
    .table-wrap { overflow-x: auto; }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
      font-variant-numeric: tabular-nums;
    }
    th, td {
      text-align: left;
      padding: 9px 10px;
      border-bottom: 1px solid var(--line);
      vertical-align: top;
    }
    th {
      font-size: 11.5px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      background: rgba(0, 0, 0, 0.14);
    }
    tr:hover td { background: rgba(255, 255, 255, 0.12); }

    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 5px;
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      border: 1px solid var(--line-strong);
      background: rgba(0, 0, 0, 0.14);
      color: #ffffff;
    }
    .badge.ok { background: #007d59; border-color: #ffffff; }
    .badge.bad { background: var(--crimson-btn); border-color: #ffffff; }

    /* Wizard Steps (AENEAS pill bars) */
    .wizard-steps {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .wizard-step-pill {
      padding: 9px 12px;
      border-radius: 7px;
      border: 1px solid var(--line-strong);
      background: rgba(255, 255, 255, 0.12);
      font-size: 12.5px;
      font-weight: 800;
      letter-spacing: 0.03em;
      text-transform: uppercase;
      opacity: 0.78;
    }
    .wizard-step-pill.active {
      background: var(--crimson-btn);
      border-color: #ffffff;
      opacity: 1;
    }
    .wizard-step-pill.done {
      background: #007d59;
      border-color: #ffffff;
      opacity: 1;
    }

    /* Preset Chips (AENEAS .chip) */
    .preset-row {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 4px;
    }
    .preset-btn {
      padding: 4px 10px;
      border-radius: 6px;
      border: 1px solid var(--line-strong);
      background: transparent;
      color: #ffffff;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }
    .preset-btn:hover { background: rgba(255, 255, 255, 0.16); }
    .preset-btn.active {
      background: var(--crimson-btn);
      border-color: #ffffff;
    }

    .locked-banner {
      background: rgba(0, 0, 0, 0.16);
      border: 1px solid #ffffff;
      border-radius: 8px;
      padding: 12px 14px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      flex-wrap: wrap;
      font-size: 13px;
    }

    .diff-item {
      background: rgba(0, 0, 0, 0.14);
      border: 1px solid var(--line);
      border-radius: 7px;
      padding: 10px 12px;
      font-size: 13px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .diff-old { color: #ffd4d8; text-decoration: line-through; }
    .diff-new { color: #eafff5; font-weight: 700; }

    /* Beat & Item Lists (AENEAS .row-item clean dividers) */
    .beat-list {
      display: flex;
      flex-direction: column;
      gap: 0;
      border-top: 1px solid var(--line);
      max-height: 360px;
      overflow-y: auto;
    }
    .beat-row {
      background: transparent;
      border: 0;
      border-bottom: 1px solid var(--line);
      border-radius: 0;
      padding: 10px 8px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      cursor: pointer;
      transition: background 0.12s ease;
    }
    .beat-row:hover,
    .beat-row.selected {
      background: rgba(255, 255, 255, 0.16);
    }

    /* Category Flip (AENEAS .prov-btn style) */
    .cat-flip {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }
    .cat-flip.triple {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .cat-btn {
      background: rgba(255, 255, 255, 0.10);
      color: #ffffff;
      border: 2px solid var(--line-strong);
      border-radius: 8px;
      padding: 9px 10px;
      font-size: 13px;
      font-weight: 800;
      letter-spacing: 0.03em;
      text-transform: uppercase;
      cursor: pointer;
      transition: background 0.12s ease;
    }
    .cat-btn:hover { background: rgba(255, 255, 255, 0.18); }
    .cat-btn.active {
      background: var(--crimson-btn);
      border-color: #ffffff;
    }

    .module-spec-box {
      background: var(--teal-console);
      border: 1px solid var(--line-strong);
      border-radius: 8px;
      padding: 12px 14px;
      font-size: 12.5px;
      line-height: 1.5;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .module-spec-box strong { text-transform: uppercase; letter-spacing: 0.02em; }

    .footer-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      flex-wrap: wrap;
      gap: 10px;
      padding: 6px 2px 0;
      font-size: 12.5px;
      opacity: 0.88;
    }

    @media (max-width: 960px) {
      .page { padding: 12px 14px 28px; }
      .brand-name { font-size: 26px; }
      .nav-btn { border-left: 0; padding: 8px 10px; font-size: 13.5px; }
      .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="page">
    <!-- AENEAS TOP BAR ON CRIMSON -->
    <header class="topbar">
      <button type="button" class="brand" onclick="switchTab('start')">
        <img src="/brand/logo.png" alt="Tomey General Company, LLC" />
        <div>
          <div class="brand-name">BOOK STUDIO</div>
          <div class="brand-sub">Tomey General Company, LLC &bull; Local Offline Qwen Book Writer</div>
        </div>
      </button>
      <nav class="topnav">
        <button type="button" class="nav-btn active" data-tab="start" onclick="switchTab('start')">Start Wizard</button>
        <button type="button" class="nav-btn" data-tab="books" onclick="switchTab('books')">Book Pipeline</button>
        <button type="button" class="nav-btn" data-tab="style" onclick="switchTab('style')">Style Gates &amp; Guides</button>
        <button type="button" class="nav-btn" data-tab="clearance" onclick="switchTab('clearance')">Clearance Gate</button>
        <button type="button" class="nav-btn" data-tab="ledger" onclick="switchTab('ledger')">Rolling Ledger</button>
        <button type="button" class="nav-btn" data-tab="controller" onclick="switchTab('controller')">Controller &amp; Voice</button>
        <button type="button" class="nav-btn" data-tab="receipts" onclick="switchTab('receipts')">Receipts &amp; Audit</button>
      </nav>
    </header>

    <!-- AENEAS STATUS HERO CARD -->
    <section class="card status-strip">
      <div class="status-left">
        <div class="status-head">
          <div class="status-title">
            <span id="sysDot" class="dot"></span>
            <span>Local Controller Ready</span>
          </div>
          <span id="clearanceBadge" class="clearance-pill pending">CLEARANCE: NOT RUN</span>
        </div>
        <div id="sysSummary" class="status-kv">Connecting to local Qwen controller on 127.0.0.1...</div>
      </div>
      <div class="row">
        <button type="button" class="btn secondary small" onclick="refreshAll()">Refresh</button>
        <button type="button" id="btnKillSwitch" class="btn danger small" onclick="togglePause()">Kill Switch (Pause)</button>
        <img class="seal-inline" src="/brand/seal.png" alt="Official Seal of Quality — Tomey General Company, LLC" />
      </div>
    </section>

    <div id="liveBanner" class="live-banner">
      <span id="liveBannerText">Qwen generating...</span>
      <span id="liveBannerStats">0 words &middot; 0.0s</span>
    </div>

    <div id="toast" class="toast"></div>

    <!-- MAIN WORKSPACE -->
    <main class="workspace">
      <!-- TAB 0: START SETUP WIZARD ("GO WILD" LAUNCHER) -->
      <section id="tab-start" class="tab-pane active">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Start Setup Wizard &mdash; Configure &amp; Go Wild</h2>
              <p class="panel-sub">Set your topic, writing field, numbered-paragraph or chapter structure, style profile, and optional sources in 3 steps&mdash;then launch unattended local Autopilot straight through to a print-ready PDF.</p>
            </div>
            <button type="button" class="btn secondary small" onclick="switchTab('books')">Open Existing Books</button>
          </div>

          <div class="grid-3">
            <button type="button" id="swPill1" class="wizard-step-pill active" onclick="setStartWizardStep(1)" style="cursor:pointer;text-align:left;">1. Topic, Field &amp; Structure</button>
            <button type="button" id="swPill2" class="wizard-step-pill" onclick="setStartWizardStep(2)" style="cursor:pointer;text-align:left;">2. Style, Guides &amp; Sources</button>
            <button type="button" id="swPill3" class="wizard-step-pill" onclick="setStartWizardStep(3)" style="cursor:pointer;text-align:left;">3. Review &amp; Launch (Go Wild)</button>
          </div>

          <!-- STEP 1 -->
          <div id="startStep1" class="subcard">
            <h3>Step 1: What Are You Writing?</h3>
            <div class="grid-2">
              <label class="field">
                <span>Book / Treatise Title</span>
                <input id="swTitle" type="text" placeholder="e.g., A Defense of Institutional Credit and Sound Law" />
              </label>
              <label class="field">
                <span>Author Name (printed on PDF title page)</span>
                <input id="swAuthor" type="text" value="Isaiz James Tomey" />
              </label>
            </div>
            <label class="field">
              <span>Thesis, Premise &amp; Scope</span>
              <textarea id="swBrief" style="min-height:90px;" placeholder="Describe your core thesis, historical/theological/economic scope, key thinkers or characters, and overall arc..."></textarea>
            </label>
            <div class="grid-2">
              <div class="field">
                <span>Broad Category</span>
                <div class="cat-flip">
                  <button type="button" id="swCatNonfiction" class="cat-btn active" onclick="setStartWizardCategory('nonfiction')">Nonfiction</button>
                  <button type="button" id="swCatFiction" class="cat-btn" onclick="setStartWizardCategory('fiction')">Fiction</button>
                </div>
              </div>
              <label class="field">
                <span>Writing Field (32 Locked Modules)</span>
                <select id="swModuleSelect" onchange="updateStartWizardMatchedGuides()"></select>
              </label>
            </div>
            <div class="grid-2">
              <label class="field">
                <span>Target Book Length (Words)</span>
                <input id="swTargetWords" type="number" min="2000" max="250000" step="1000" value="30000" />
                <div class="preset-row">
                  <button type="button" class="preset-btn" onclick="setStartWords(10000)">10k Pamphlet</button>
                  <button type="button" class="preset-btn active" onclick="setStartWords(30000)">30k Short Treatise</button>
                  <button type="button" class="preset-btn" onclick="setStartWords(60000)">60k Book</button>
                  <button type="button" class="preset-btn" onclick="setStartWords(100000)">100k Full Treatise</button>
                </div>
              </label>
              <label class="field">
                <span>Manuscript Structure (Threaded into Style)</span>
                <select id="swStructureMode">
                  <option value="">Inherit from Style Profile (Owner Default: Numbered Paragraphs [1], [2], [3]...)</option>
                  <option value="numbered_paragraphs">Continuous Numbered Paragraphs ([1], [2], [3]... &mdash; No Chapters)</option>
                  <option value="chapters">Traditional Chapters (Chapter 1, Chapter 2...)</option>
                </select>
              </label>
            </div>
            <div class="row" style="justify-content:flex-end;">
              <button type="button" class="btn" onclick="setStartWizardStep(2)">Next: Style &amp; Sources &rarr;</button>
            </div>
          </div>

          <!-- STEP 2 -->
          <div id="startStep2" class="subcard" style="display:none;">
            <h3>Step 2: Author Voice, Field Style Guides &amp; Optional Sources</h3>
            <div class="grid-2">
              <label class="field">
                <span>Author Style Profile</span>
                <select id="swStyleProfile" onchange="updateStartWizardMatchedGuides()"></select>
              </label>
              <label class="field">
                <span>Research Grounding Mode</span>
                <select id="swResearchMode">
                  <option value="assisted_research" selected>Assisted Research (LOTUS citations if sources attached)</option>
                  <option value="strict_source_grounded">Strict Source-Grounded (require verified source quotes)</option>
                  <option value="zero_source">Zero-Source Original Argument / Narrative</option>
                </select>
              </label>
            </div>
            <div id="swMatchedGuidesBox" class="status-kv">Checking matching Field-Scoped Style Guides...</div>
            <div class="grid-2">
              <label class="field">
                <span>Attach Source Documents (.txt, .md, .pdf &mdash; optional, multiple allowed)</span>
                <input id="swSourceFiles" type="file" multiple accept=".txt,.md,.pdf,text/plain,text/markdown,application/pdf" />
              </label>
              <label class="field">
                <span>Book-Specific Style Notes (optional)</span>
                <input id="swStyleNotes" type="text" placeholder="e.g., Cite Richard Hooker and Calvin directly; keep transitions crisp." />
              </label>
            </div>
            <label class="field">
              <span>Or Paste Primary Source Excerpts / Notes (optional)</span>
              <textarea id="swSourcePaste" style="min-height:75px;" placeholder="Optional pasted primary texts, quotes, or reference notes to ground citations..."></textarea>
            </label>
            <div class="row" style="justify-content:space-between;">
              <button type="button" class="btn secondary" onclick="setStartWizardStep(1)">&larr; Back</button>
              <button type="button" class="btn" onclick="setStartWizardStep(3)">Next: Review &amp; Launch &rarr;</button>
            </div>
          </div>

          <!-- STEP 3 -->
          <div id="startStep3" class="subcard" style="display:none;">
            <h3>Step 3: Review &amp; Unleash Autopilot</h3>
            <div id="swSummaryBox" class="status-kv">Review your setup before launching...</div>
            <label class="check">
              <input id="swAutoApprove" type="checkbox" checked />
              <span>Hands-Free Go-Wild Mode &mdash; auto-approve Concept, Outline &amp; Beat Plan and run continuously through drafting, polish &amp; citation compilation</span>
            </label>
            <div class="row" style="justify-content:space-between;">
              <button type="button" class="btn secondary" onclick="setStartWizardStep(2)">&larr; Back</button>
              <div class="row">
                <button type="button" class="btn secondary" onclick="launchStartWizard(false)">Create Book (Manual)</button>
                <button type="button" id="btnGoWildLaunch" class="btn primary" onclick="launchStartWizard(true)">Launch Book &amp; Go Wild</button>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB 1: 500-1000 WORD RANDOM-TOPIC CLEARANCE GATE -->
      <section id="tab-clearance" class="tab-pane">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Random-Topic Clearance Gate Test (500 &ndash; 1,000 Words)</h2>
              <p class="panel-sub">To clear this controller build, local Qwen must produce sustained, clean prose on a random topic that passes the Anti-LLM Style Gate and sentence-by-sentence review.</p>
            </div>
            <div class="row">
              <button id="btnClear500" class="btn" onclick="runClearanceTest(500, true)">Run 500w Random Clearance</button>
              <button id="btnClear1000" class="btn danger" onclick="runClearanceTest(1000, true)">Run 1,000w Random Clearance</button>
            </div>
          </div>

          <div class="subcard">
            <div class="grid-3">
              <label class="field" style="grid-column: span 2;">
                <span>Topic (leave blank to pick a random topic)</span>
                <input id="qtTopic" type="text" placeholder="Leave empty for random topic, or enter your own..." />
              </label>
              <label class="field">
                <span>Word Floor (200 &ndash; 1,200)</span>
                <input id="qtMinWords" type="number" min="200" max="1200" value="500" />
              </label>
            </div>
            <div class="grid-2">
              <div class="field">
                <span>Optional Writing Module Lock</span>
                <div class="cat-flip triple">
                  <button type="button" id="qtCatNone" class="cat-btn active" onclick="setQtCategory('')">General</button>
                  <button type="button" id="qtCatFiction" class="cat-btn" onclick="setQtCategory('fiction')">Fiction</button>
                  <button type="button" id="qtCatNonfiction" class="cat-btn" onclick="setQtCategory('nonfiction')">Nonfiction</button>
                </div>
              </div>
              <label class="field">
                <span>Locked Subgenre Module (No Free-Text)</span>
                <select id="qtModuleSelect" disabled>
                  <option value="">(General Clearance Mode — No Module Filter)</option>
                </select>
              </label>
            </div>
            <div class="row">
              <button id="btnClearCustom" class="btn secondary" onclick="runClearanceTest(null, false)">Run Custom Clearance Test</button>
              <button class="btn secondary" onclick="pickRandomTopic()">Roll Random Topic</button>
              <span id="qtMeta" style="font-size:13px;font-weight:700;"></span>
            </div>
          </div>

          <div class="subcard">
            <div class="row" style="justify-content:space-between;">
              <h3>Clearance Output &amp; Style Gate Verdict</h3>
              <span id="qtVerdictBadge" class="badge">READY</span>
            </div>
            <div id="qtProse" class="prose-box">Click "Run 500w Random Clearance" or "Run 1,000w Random Clearance" to verify local Qwen end-to-end through the controller, sentence reviewer, and deterministic Anti-LLM Style Gate.</div>
            <div id="qtLintReport" class="console-box" style="display:none;"></div>
            <div id="qtRewrites" style="display:none;flex-direction:column;gap:8px;"></div>
          </div>
        </div>
      </section>

      <!-- TAB 2: BOOK PIPELINE & BEATS -->
      <section id="tab-books" class="tab-pane">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Create Book Project &mdash; Pre-Prompt Configuration</h2>
              <p class="panel-sub">Step 1 locks genre module, total target word count, beat sizing, and research grounding mode BEFORE entering the brief or prompt.</p>
            </div>
            <div class="row">
              <span id="wizardStatusBadge" class="badge">Step 1 of 2: Configure Spec</span>
            </div>
          </div>

          <div class="wizard-steps">
            <div id="wizPill1" class="wizard-step-pill active">1. Lock Genre, Word Count &amp; Research Mode</div>
            <div id="wizPill2" class="wizard-step-pill">2. Enter Book Brief, Voice &amp; Research Sources</div>
          </div>

          <!-- STEP 1: LOCK SPEC BEFORE PROMPT -->
          <div id="wizardStep1" style="display:flex;flex-direction:column;gap:12px;">
            <div class="grid-2">
              <div class="field">
                <span>Broad Category (Selection Required &mdash; No Free-Text)</span>
                <div class="cat-flip">
                  <button type="button" id="newCatFiction" class="cat-btn" onclick="setNewCategory('fiction')">Fiction</button>
                  <button type="button" id="newCatNonfiction" class="cat-btn active" onclick="setNewCategory('nonfiction')">Nonfiction</button>
                </div>
              </div>
              <label class="field">
                <span>Locked Subgenre Writing Module (32 Modules)</span>
                <select id="newModuleSelect" onchange="onNewModuleChange(true)"></select>
              </label>
            </div>

            <div class="grid-2">
              <div class="field">
                <span>Total Target Book Word Count (2,000 &ndash; 250,000 words)</span>
                <input id="newTotalTargetWords" type="number" min="2000" max="250000" step="1000" value="150000" oninput="recomputeSizingFromTotal()" />
                <div class="preset-row">
                  <button type="button" class="preset-btn" data-words="10000" onclick="setTotalWordsPreset(10000)">10k Novella</button>
                  <button type="button" class="preset-btn" data-words="50000" onclick="setTotalWordsPreset(50000)">50k Standard</button>
                  <button type="button" class="preset-btn" data-words="100000" onclick="setTotalWordsPreset(100000)">100k Book</button>
                  <button type="button" class="preset-btn active" data-words="150000" onclick="setTotalWordsPreset(150000)">150k Treatise</button>
                  <button type="button" class="preset-btn" data-words="200000" onclick="setTotalWordsPreset(200000)">200k Epic</button>
                </div>
              </div>
              <label class="field">
                <span>Research &amp; Anti-Hallucination Grounding Mode</span>
                <select id="newResearchMode" onchange="updateSizingPreview()">
                  <option value="source_locked">Source-Locked Nonfiction (Requires Dossier &mdash; Blocks Ungrounded Quotes &amp; Figures)</option>
                  <option value="assisted_research">Assisted Research (SHA-256 Evidence Archive + Direct Quote Verification)</option>
                  <option value="creative_fiction">Creative / Fiction (Canon &amp; Timeline Locked via Ledger)</option>
                </select>
              </label>
            </div>

            <div class="grid-3">
              <label class="field">
                <span>Auto-Computed Target Beats (8 &ndash; 300)</span>
                <input id="newTargetBeats" type="number" min="8" max="300" value="180" oninput="updateSizingPreview()" />
              </label>
              <label class="field">
                <span>Min Words / Beat (100 &ndash; 1,000)</span>
                <input id="newMinWords" type="number" min="100" max="1000" value="750" oninput="updateSizingPreview()" />
              </label>
              <label class="field">
                <span>Target Words / Beat (100 &ndash; 1,200)</span>
                <input id="newTargetWords" type="number" min="100" max="1200" value="850" oninput="updateSizingPreview()" />
              </label>
            </div>

            <div id="newModuleSpec" class="module-spec-box">Loading locked module constraints...</div>

            <div class="row" style="justify-content:flex-end;">
              <button type="button" id="btnLockSpec" class="btn" onclick="lockProjectSpec()">Lock Spec &amp; Unlock Prompt Step &rarr;</button>
            </div>
          </div>

          <!-- STEP 2: BRIEF, VOICE & INITIAL SOURCE DOC (UNLOCKED AFTER STEP 1) -->
          <div id="wizardStep2" style="display:none;flex-direction:column;gap:12px;">
            <div id="lockedSpecBanner" class="locked-banner"></div>
            <div class="grid-2">
              <label class="field">
                <span>Book Title</span>
                <input id="newTitle" type="text" placeholder="e.g., Iron Over Huron" />
              </label>
              <label class="field">
                <span>Style Guide</span>
                <input id="newStyleGuide" type="text" value="Grounded, concrete, human-cadenced prose. Zero AI filler." />
              </label>
            </div>
            <div class="grid-2">
              <label class="field">
                <span>Book Brief / Prompt</span>
                <textarea id="newBrief" placeholder="Describe the book thesis, scope, core arguments, or narrative arc..."></textarea>
              </label>
              <label class="field">
                <span>Per-Book Voice Sample (Optional &mdash; overrides global voice)</span>
                <textarea id="newVoiceSample" placeholder="Paste 1-3 paragraphs of the exact voice and cadence you want this book to match..."></textarea>
              </label>
            </div>
            <div class="grid-2">
              <label class="field">
                <span>Attach Initial Research Source File (.txt, .md, .csv, .json, .pdf)</span>
                <input id="newSourceFile" type="file" accept=".txt,.md,.csv,.json,.pdf,text/plain,text/markdown,application/json,application/pdf" />
              </label>
              <label class="field">
                <span>Or Paste Initial Source Research Text (Chunked READ Stage)</span>
                <textarea id="newSourceText" placeholder="Paste source notes, primary text, or research dossier to freeze with SHA-256..."></textarea>
              </label>
            </div>
            <div class="row" style="justify-content:space-between;">
              <button type="button" class="btn secondary" onclick="unlockProjectSpec()">&larr; Edit Locked Spec</button>
              <button type="button" id="btnCreateBook" class="btn" onclick="createBookProject()">Create Book Project</button>
            </div>
          </div>
        </div>

        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Active Book Workspace</h2>
              <p class="panel-sub">Select a book to run sequential stage gates, overnight autopilot, beat drafting, manual edits, or export.</p>
            </div>
            <div class="row">
              <select id="bookSelect" style="width:280px;" onchange="loadSelectedBook()"></select>
              <button class="btn secondary small" onclick="loadBooks()">Reload</button>
              <button id="btnDeleteBook" class="btn danger small" onclick="deleteSelectedBook()">Delete Book</button>
            </div>
          </div>

          <div id="bookWorkspace" style="display:none;flex-direction:column;gap:14px;">
            <div class="subcard">
              <div class="row" style="justify-content:space-between;">
                <h3 id="activeBookTitle">Book</h3>
                <div class="row">
                  <button class="btn small" onclick="startAutopilot()">Start Overnight Autopilot</button>
                  <button class="btn danger small" onclick="stopAutopilot()">Stop Autopilot</button>
                  <a id="btnExportPdf" class="btn primary small" target="_blank" href="#">Export Print-Ready PDF</a>
                  <a id="btnExportMd" class="btn secondary small" target="_blank" href="#">Export .md</a>
                  <a id="btnExportHtml" class="btn secondary small" target="_blank" href="#">Export .html</a>
                </div>
              </div>
              <div id="activeBookMeta" class="status-kv"></div>
              <div id="polishReportBox" class="status-kv" style="display:none;"></div>
            </div>

            <div class="subcard">
              <h3>Sequential Stage Gates</h3>
              <div id="stageStepper" class="stage-grid"></div>
              <div class="row">
                <button class="btn small" onclick="runStage('read')">Run READ Chunks</button>
                <button class="btn small" onclick="runStage('concept')">Run Concept Gate</button>
                <button class="btn small" onclick="runStage('outline')">Run Outline Gate</button>
                <button class="btn small" onclick="runStage('beat-plan')">Run Beat Plan Gate</button>
                <button class="btn small" onclick="draftNextBeat()">Draft Next Beat</button>
                <button class="btn secondary small" onclick="runContinuity()">Run Continuity Audit</button>
                <button class="btn small" onclick="runManuscriptPolish()">Polish &amp; Compile Citations</button>
              </div>
            </div>

            <div class="subcard">
              <div class="row" style="justify-content:space-between;">
                <h3>Locked Writing Module &amp; Controller Constraints</h3>
                <button class="btn small" onclick="saveBookModule()">Save Locked Module</button>
              </div>
              <div class="grid-2">
                <div class="field">
                  <span>Broad Category</span>
                  <div class="cat-flip">
                    <button type="button" id="bookCatFiction" class="cat-btn" onclick="setBookCategory('fiction')">Fiction</button>
                    <button type="button" id="bookCatNonfiction" class="cat-btn active" onclick="setBookCategory('nonfiction')">Nonfiction</button>
                  </div>
                </div>
                <label class="field">
                  <span>Locked Subgenre Module</span>
                  <select id="bookModuleSelect" onchange="renderBookModulePreview()"></select>
                </label>
              </div>
              <div id="bookModuleSpec" class="module-spec-box"></div>
              <div class="grid-3" style="margin-top:10px;align-items:end;">
                <label class="field">
                  <span>Book Author Style Profile (Default: Owner Voice)</span>
                  <select id="bookStyleProfileSelect"></select>
                </label>
                <label class="field">
                  <span>Manuscript Structure</span>
                  <select id="bookStructureSelect">
                    <option value="">Inherit from Style Profile</option>
                    <option value="numbered_paragraphs">Numbered Paragraphs ([1], [2]...)</option>
                    <option value="chapters">Chapters (Chapter 1, 2...)</option>
                  </select>
                </label>
                <div class="row" style="justify-content:flex-end;">
                  <button type="button" class="btn small secondary" onclick="saveBookStyleAndStructure()">Apply Style &amp; Structure</button>
                  <button type="button" class="btn small secondary" onclick="switchTab('style')">Manage Guides</button>
                </div>
              </div>
              <div id="bookActiveStyleGuides" class="status-kv" style="margin-top:6px;"></div>
            </div>

            <div class="subcard">
              <div class="row" style="justify-content:space-between;">
                <h3>LOTUS Research Dossier, Source Coverage &amp; SHA-256 Evidence Archive</h3>
                <button class="btn small" onclick="runStage('read')">Run Multi-Doc READ Coverage</button>
              </div>
              <div id="sourceCoverageMeta" class="status-kv">No source documents attached yet.</div>
              <div class="grid-2">
                <div class="field">
                  <span>Upload Source File (.txt, .md, .csv, .json, .pdf)</span>
                  <div class="row">
                    <input id="dossierFileInput" type="file" accept=".txt,.md,.csv,.json,.pdf,text/plain,text/markdown,application/json,application/pdf" style="flex:1;" />
                    <button type="button" class="btn small" onclick="uploadDossierFile()">Upload File</button>
                  </div>
                </div>
                <div class="field">
                  <span>Attach Named Pasted Source</span>
                  <div class="row">
                    <input id="dossierDocName" type="text" placeholder="e.g., fed_minutes_2008.txt" style="flex:1;" />
                    <button type="button" class="btn small secondary" onclick="attachPastedSource()">Attach Text</button>
                  </div>
                </div>
              </div>
              <textarea id="dossierDocContent" style="min-height:70px;" placeholder="Paste named source document text here and click Attach Text..."></textarea>
              <div id="sourceDocsList" style="display:flex;flex-direction:column;gap:6px;"></div>
              <div class="table-wrap" style="max-height:220px;overflow-y:auto;">
                <table>
                  <thead>
                    <tr>
                      <th>Evidence ID</th>
                      <th>Source Doc</th>
                      <th>Category</th>
                      <th>Verified Claim &amp; Verbatim Quote</th>
                    </tr>
                  </thead>
                  <tbody id="evidenceArchiveBody">
                    <tr><td colspan="4" style="color:var(--muted);">No SHA-256 evidence records extracted yet.</td></tr>
                  </tbody>
                </table>
              </div>
            </div>

            <div class="subcard">
              <div class="row" style="justify-content:space-between;">
                <h3>Per-Book Voice Sample</h3>
                <button class="btn small" onclick="saveBookVoice()">Save Book Voice Sample</button>
              </div>
              <textarea id="bookVoiceSample" placeholder="Leave blank to inherit global voice sample from Controller & Voice tab..."></textarea>
            </div>

            <div class="grid-2">
              <div class="subcard">
                <div class="row" style="justify-content:space-between;">
                  <h3>Beats (<span id="beatCountLabel">0</span>)</h3>
                </div>
                <div id="beatList" class="beat-list"></div>
              </div>

              <div class="subcard">
                <div class="row" style="justify-content:space-between;">
                  <h3 id="beatInspectorTitle">Beat Inspector</h3>
                  <div class="row">
                    <button class="btn small" onclick="draftSelectedBeat()">Draft Beat</button>
                    <button class="btn secondary small" onclick="inspectSelectedBeatPacket()">Inspect Beat Packet</button>
                    <button class="btn secondary small" onclick="aiEditSelectedBeat()">Qwen Edit</button>
                    <button class="btn small" onclick="saveManualBeat()">Save Manual Edit</button>
                    <button class="btn danger small" onclick="resetSelectedBeat()">Reset Beat</button>
                  </div>
                </div>
                <div id="beatInspectorMeta" style="font-size:12.5px;color:var(--muted);">Select a beat on the left to inspect, draft, edit, or reset.</div>
                <textarea id="beatProseEditor" style="min-height:240px;" placeholder="Beat prose will appear here..."></textarea>
                <div id="beatPacketBox" class="console-box" style="display:none;max-height:240px;"></div>
                <div id="beatRewrites" style="display:none;flex-direction:column;gap:6px;"></div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB 3: ROLLING LEDGER -->
      <section id="tab-ledger" class="tab-pane">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Rolling State Ledger &amp; Locked Canon</h2>
              <p class="panel-sub">Locked definitions, timelines, argument dependencies, and terminology injected verbatim into every beat prompt.</p>
            </div>
            <button class="btn small" onclick="loadLedger()">Refresh Ledger</button>
          </div>

          <div class="subcard">
            <h3>Add / Lock Canon Entry (Active Book)</h3>
            <div class="grid-3">
              <label class="field">
                <span>Category</span>
                <select id="ledCat">
                  <option value="definition">definition</option>
                  <option value="timeline">timeline</option>
                  <option value="argument_dependency">argument_dependency</option>
                  <option value="terminology">terminology</option>
                  <option value="character">character</option>
                  <option value="source_fact">source_fact</option>
                </select>
              </label>
              <label class="field">
                <span>Key</span>
                <input id="ledKey" type="text" placeholder="e.g., Core Thesis" />
              </label>
              <label class="field">
                <span>Value / Rule</span>
                <input id="ledVal" type="text" placeholder="Exact fact or locked rule..." />
              </label>
            </div>
            <div class="row">
              <button class="btn small" onclick="addLedgerEntry()">Lock Entry in SQLite Ledger</button>
            </div>
          </div>

          <div class="subcard">
            <div class="table-wrap">
              <table>
                <thead>
                  <tr><th>Category</th><th>Key</th><th>Value</th><th>Beat</th><th>Locked</th><th>Action</th></tr>
                </thead>
                <tbody id="ledgerBody"></tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <!-- TAB 4: CONTROLLER & VOICE -->
      <section id="tab-controller" class="tab-pane">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Local Qwen Controller &amp; Voice Configuration</h2>
              <p class="panel-sub">Zero terminal commands. Every limit, gate rule, timeout, and voice sample persists directly to SQLite.</p>
            </div>
            <div class="row">
              <button class="btn secondary" onclick="refreshLocalModels()">Scan Local Qwen Models</button>
              <button class="btn" onclick="saveControllerConfig()">Save Controller Config</button>
            </div>
          </div>

          <div class="subcard">
            <h3>Local Ollama &amp; Model Settings (100% Local Qwen Only)</h3>
            <div class="grid-3">
              <label class="field">
                <span>Local Ollama URL</span>
                <input id="cfgOllamaUrl" type="url" />
              </label>
              <label class="field">
                <span>Active Qwen Model</span>
                <select id="cfgModel"></select>
              </label>
              <label class="field">
                <span>Context Window (num_ctx)</span>
                <input id="cfgNumCtx" type="number" min="2048" max="65536" step="1024" />
              </label>
            </div>
            <div class="grid-4">
              <label class="field">
                <span>CPU Threads</span>
                <input id="cfgThreads" type="number" min="1" max="64" />
              </label>
              <label class="field">
                <span>Request Timeout (sec)</span>
                <input id="cfgTimeout" type="number" min="60" max="3600" />
              </label>
              <label class="field">
                <span>Max Concurrent</span>
                <input id="cfgMaxConc" type="number" min="1" max="4" />
              </label>
              <label class="field">
                <span>Max Beat Retries</span>
                <input id="cfgMaxRetries" type="number" min="1" max="6" />
              </label>
            </div>
          </div>

          <div class="subcard">
            <h3>Beat Chunking, Prose Anchor &amp; Autopilot Defaults</h3>
            <div class="grid-4">
              <label class="field">
                <span>Default Target Beats (8&ndash;300)</span>
                <input id="cfgTargetBeats" type="number" min="8" max="300" />
              </label>
              <label class="field">
                <span>Default Min Words (100&ndash;1000)</span>
                <input id="cfgMinWords" type="number" min="100" max="1000" />
              </label>
              <label class="field">
                <span>Default Target Words (100&ndash;1200)</span>
                <input id="cfgTargetWords" type="number" min="100" max="1200" />
              </label>
              <label class="field">
                <span>Prose Anchor Words</span>
                <input id="cfgAnchorWords" type="number" min="300" max="3000" />
              </label>
            </div>
            <div class="grid-3">
              <label class="check"><input id="cfgSentenceReview" type="checkbox" /> Sentence-by-Sentence Review &amp; Polish</label>
              <label class="check"><input id="cfgStripThink" type="checkbox" /> Strip &lt;think&gt; Tags &amp; Disable Think</label>
              <label class="check"><input id="cfgRequireApprovals" type="checkbox" /> Require Manual Stage Approvals</label>
              <label class="check"><input id="cfgAutoLedger" type="checkbox" /> Auto-Extract Locked Canon Ledger</label>
              <label class="check"><input id="cfgBanEmDash" type="checkbox" /> Ban Em Dashes (&mdash; / --)</label>
              <label class="check"><input id="cfgBanSignpost" type="checkbox" /> Ban Discipline Signposting</label>
              <label class="check"><input id="cfgBanFillers" type="checkbox" /> Ban AI Filler Openers</label>
              <label class="check"><input id="cfgBanBullets" type="checkbox" /> Ban Bullets in Narrative</label>
              <label class="check"><input id="cfgBanWrapup" type="checkbox" /> Strict No Wrap-Up (Non-Final Beats)</label>
              <label class="check"><input id="cfgEnforceAuthorStyle" type="checkbox" /> Enforce Author Style &amp; Field Style-Guide Gate</label>
            </div>
          </div>

          <div class="subcard">
            <h3>Global Human Voice Sample</h3>
            <p class="panel-sub">Used by Clearance Gate Tests and as the fallback voice for any book without its own per-book voice sample.</p>
            <textarea id="cfgVoiceSample" style="min-height:130px;" placeholder="Paste 1-3 paragraphs of natural human prose whose cadence and rhythm Qwen should match..."></textarea>
          </div>
        </div>
      </section>

      <!-- TAB 5: RECEIPTS & AUDIT -->
      <section id="tab-receipts" class="tab-pane">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>SHA-256 Gate Receipts &amp; Controller Log</h2>
              <p class="panel-sub">Tamper-evident SQLite receipts for every Clearance Test, READ chunk, Beat Review, Sentence Review, and Auto-Resume.</p>
            </div>
            <button class="btn small" onclick="loadReceipts()">Refresh Receipts</button>
          </div>

          <div class="subcard">
            <div class="table-wrap">
              <table>
                <thead>
                  <tr><th>Time</th><th>Stage</th><th>Event</th><th>Detail</th><th>SHA-256</th></tr>
                </thead>
                <tbody id="receiptsBody"></tbody>
              </table>
            </div>
          </div>

          <div class="subcard">
            <h3>Live Activity Console</h3>
            <div id="liveConsole" class="console-box">Tomey General Company — Qwen Book Studio initialized.</div>
          </div>
        </div>
      </section>

      <!-- TAB 6: STYLE GATES & FIELD-SCOPED GUIDES -->
      <section id="tab-style" class="tab-pane">
        <div class="panel">
          <div class="panel-head">
            <div>
              <h2>Author Style Profiles &amp; Field-Scoped Style Guides</h2>
              <p class="panel-sub">Owner voice is calibrated and active by default. Other authors can extract a custom profile from their own works, and you can attach deterministic Style Guides scoped to any combination of the 32 writing fields.</p>
            </div>
            <button class="btn small" onclick="loadStyleStudio()">Refresh Style Gate</button>
          </div>

          <div class="subcard">
            <h3>1. Author Style Profiles</h3>
            <p class="panel-sub">The active Author Style Profile sets the default cadence, register, contraction/exclamation ceilings, and voice anchor for every book unless overridden per book.</p>
            <div id="styleProfilesList" style="display:flex;flex-direction:column;gap:8px;"></div>
            <hr style="border:none;border-top:1px solid var(--line);margin:10px 0;" />
            <h4>Extract Custom Author Style from Works (Paste or Upload .txt / .md / .pdf)</h4>
            <div class="grid-3">
              <label class="field">
                <span>Author / Profile Name</span>
                <input id="extProfName" type="text" placeholder="e.g., Buyer House Voice" />
              </label>
              <label class="field">
                <span>Short Description</span>
                <input id="extProfDesc" type="text" placeholder="e.g., Crisp historical essays with formal cadence" />
              </label>
              <label class="field">
                <span>Upload Sample Work (.txt, .md, .pdf)</span>
                <input id="extProfFile" type="file" accept=".txt,.md,.pdf,text/plain,text/markdown,application/pdf" />
              </label>
            </div>
            <label class="field">
              <span>Or Paste Author Sample Prose (minimum 80 words; more works = sharper calibration)</span>
              <textarea id="extProfText" style="min-height:105px;" placeholder="Paste representative chapters, essays, or pages from the author's own published works..."></textarea>
            </label>
            <div class="grid-3">
              <label class="field">
                <span>Extra Style Directives (optional)</span>
                <input id="extProfDirectives" type="text" placeholder="e.g., Maintain dry institutional tone; avoid slang." />
              </label>
              <label class="field">
                <span>Forbidden Phrases (comma-separated)</span>
                <input id="extProfForbidden" type="text" placeholder="e.g., buckle up, game-changer" />
              </label>
              <label class="field">
                <span>Preferred Terms (comma-separated)</span>
                <input id="extProfPreferred" type="text" placeholder="e.g., covenant, institutional, ledger" />
              </label>
            </div>
            <div class="row" style="justify-content:space-between;margin-top:6px;">
              <label class="check"><input id="extProfActivate" type="checkbox" checked /> Activate extracted profile immediately as global default</label>
              <button type="button" class="btn primary small" onclick="extractStyleProfile()">Extract &amp; Save Author Profile</button>
            </div>
          </div>

          <div class="subcard">
            <h3>2. Field-Scoped Style Guides</h3>
            <p class="panel-sub">Attach custom Style Guides and choose the exact writing fields they govern. Guides are enforced deterministically during drafting, editing, and clearance tests whenever a book matches their selected fields.</p>
            <div id="styleGuidesList" style="display:flex;flex-direction:column;gap:8px;margin-bottom:12px;"></div>
            <hr style="border:none;border-top:1px solid var(--line);margin:10px 0;" />
            <h4>Add or Upload a Field-Scoped Style Guide</h4>
            <div class="grid-3">
              <label class="field">
                <span>Style Guide Name</span>
                <input id="sgName" type="text" placeholder="e.g., Reformed &amp; Austrian Treatise Guide" />
              </label>
              <label class="field">
                <span>Scope Mode</span>
                <select id="sgScopeMode" onchange="toggleGuideFieldPicker()">
                  <option value="fields" selected>Selected Writing Fields Only</option>
                  <option value="nonfiction">All 16 Nonfiction Fields</option>
                  <option value="fiction">All 16 Fiction Fields</option>
                  <option value="all">All 32 Writing Fields (Global)</option>
                </select>
              </label>
              <label class="field">
                <span>Priority (lower runs first)</span>
                <input id="sgPriority" type="number" min="0" max="1000" value="10" />
              </label>
            </div>
            <div class="grid-2">
              <label class="field">
                <span>Description</span>
                <input id="sgDesc" type="text" placeholder="Short summary of what this style guide governs..." />
              </label>
              <label class="field">
                <span>Optional Style Guide File (.txt, .md, .pdf)</span>
                <input id="sgFileInput" type="file" accept=".txt,.md,.pdf,text/plain,text/markdown,application/pdf" />
              </label>
            </div>
            <div class="grid-2">
              <label class="field">
                <span>Manuscript Structure Override (optional)</span>
                <select id="sgStructureMode">
                  <option value="">Inherit from Author Style Profile</option>
                  <option value="numbered_paragraphs">Force Numbered Paragraphs (No Chapters)</option>
                  <option value="chapters">Force Traditional Chapters</option>
                </select>
              </label>
              <label class="field">
                <span>Paragraph Number Format (optional)</span>
                <select id="sgParaNumFmt">
                  <option value="">Inherit from Author Style Profile</option>
                  <option value="bracket">Bracketed ([1], [2], [3]...)</option>
                  <option value="plain_dot">Plain Numbered (1., 2., 3....)</option>
                  <option value="section_sign">Section Sign (§1., §2., §3....)</option>
                </select>
              </label>
            </div>
            <div id="sgFieldsWrap" style="border:1px solid var(--line);border-radius:10px;padding:10px;background:rgba(255,255,255,0.02);">
              <div class="row" style="justify-content:space-between;margin-bottom:8px;">
                <span style="font-size:12px;font-weight:700;text-transform:uppercase;letter-spacing:0.04em;color:var(--muted);">Select Writing Fields This Style Guide Applies To</span>
                <div class="row">
                  <button type="button" class="btn small secondary" onclick="selectGuideFields('nonfiction')">All Nonfiction</button>
                  <button type="button" class="btn small secondary" onclick="selectGuideFields('fiction')">All Fiction</button>
                  <button type="button" class="btn small secondary" onclick="selectGuideFields('none')">Clear</button>
                </div>
              </div>
              <div class="grid-2">
                <div>
                  <div style="font-size:12px;font-weight:700;margin-bottom:6px;color:var(--accent);">Nonfiction Fields (16)</div>
                  <div id="sgFieldsNonfiction" style="display:grid;grid-template-columns:1fr;gap:4px;max-height:220px;overflow-y:auto;"></div>
                </div>
                <div>
                  <div style="font-size:12px;font-weight:700;margin-bottom:6px;color:var(--accent);">Fiction Fields (16)</div>
                  <div id="sgFieldsFiction" style="display:grid;grid-template-columns:1fr;gap:4px;max-height:220px;overflow-y:auto;"></div>
                </div>
              </div>
            </div>
            <label class="field">
              <span>Style Guide Rules &amp; Editorial Directives</span>
              <textarea id="sgRulesText" style="min-height:95px;" placeholder="Write or paste explicit rules for diction, framing, argument structure, citations, tone, or house style..."></textarea>
            </label>
            <div class="grid-2">
              <label class="field">
                <span>Forbidden Phrases (comma-separated, hard gate)</span>
                <input id="sgForbidden" type="text" placeholder="e.g., lived experience, late-stage capitalism, buckle up" />
              </label>
              <label class="field">
                <span>Required Terms (comma-separated, at least one required if set)</span>
                <input id="sgRequired" type="text" placeholder="e.g., institution, capital" />
              </label>
            </div>
            <div class="grid-3">
              <label class="field">
                <span>Max Contractions / 1k words (optional)</span>
                <input id="sgMaxContractions" type="number" step="0.5" min="0" max="100" placeholder="leave blank to inherit" />
              </label>
              <label class="field">
                <span>Max Exclamations / 1k words (optional)</span>
                <input id="sgMaxExclamations" type="number" step="0.5" min="0" max="100" placeholder="leave blank to inherit" />
              </label>
              <label class="field">
                <span>Min Sentence Burstiness CV (optional, e.g. 0.25)</span>
                <input id="sgMinSentCv" type="number" step="0.05" min="0" max="1" placeholder="leave blank to inherit" />
              </label>
            </div>
            <div class="grid-3">
              <label class="field">
                <span>Min Avg Sentence Words (optional)</span>
                <input id="sgMinSentWords" type="number" step="1" min="5" max="45" placeholder="inherit" />
              </label>
              <label class="field">
                <span>Max Avg Sentence Words (optional)</span>
                <input id="sgMaxSentWords" type="number" step="1" min="10" max="60" placeholder="inherit" />
              </label>
              <div style="display:flex;flex-direction:column;gap:6px;justify-content:center;">
                <label class="check"><input id="sgForbidFirstPerson" type="checkbox" /> Forbid First-Person Narration (I / my / we)</label>
                <label class="check"><input id="sgForbidSecondPerson" type="checkbox" /> Forbid Second-Person Address (you / your)</label>
              </div>
            </div>
            <div class="row" style="justify-content:flex-end;margin-top:8px;">
              <button type="button" class="btn primary small" onclick="saveStyleGuide()">Save Field-Scoped Style Guide</button>
            </div>
          </div>

          <div class="subcard">
            <h3>3. Live Style Gate Evaluator</h3>
            <p class="panel-sub">Test any prose excerpt against the active Author Style Profile plus all enabled Style Guides matching a chosen writing field.</p>
            <div class="grid-2">
              <label class="field">
                <span>Writing Field to Test</span>
                <select id="evalStyleField"></select>
              </label>
              <label class="field">
                <span>Author Style Profile</span>
                <select id="evalStyleProfile"></select>
              </label>
            </div>
            <label class="field">
              <span>Prose Sample to Evaluate</span>
              <textarea id="evalStyleText" style="min-height:110px;" placeholder="Paste a beat or paragraph to score and run through the deterministic Author Style &amp; Field Style-Guide Gate..."></textarea>
            </label>
            <div class="row" style="justify-content:flex-end;">
              <button type="button" class="btn primary small" onclick="runStyleGateEval()">Evaluate Style Gate</button>
            </div>
            <div id="evalStyleOutput" class="status-kv" style="margin-top:8px;">Run an evaluation to see Style Match Score, applied field guides, stylometric metrics, and any violations.</div>
          </div>
        </div>
      </section>
    </main>
    <footer class="footer-bar">
      <span>Tomey General Company, LLC &bull; 100% Local &amp; Offline (Zero Cloud API Keys)</span>
      <span>Local Ollama Runtime &middot; SQLite WAL Ledger</span>
    </footer>
  </div>

<script>
const state = {
  status: null,
  ollamaReachable: null,
  installedModelsCount: 0,
  modules: { fiction: [], nonfiction: [], default_category: "nonfiction", default_module: "economics_political_economy" },
  newCategory: "nonfiction",
  wizardStep: 1,
  specLocked: false,
  bookCategory: "nonfiction",
  qtCategory: "",
  books: [],
  activeBook: null,
  activeBeatIndex: null,
  deleteArmedId: null,
  pollTick: 0,
  styleProfiles: [],
  styleGuides: [],
  styleFields: { nonfiction: [], fiction: [] },
  activeStyleProfileId: 'tomey_owner_default',
  logs: [],
};

function logLine(msg) {
  const ts = new Date().toLocaleTimeString();
  state.logs.unshift(`[${ts}] ${msg}`);
  state.logs = state.logs.slice(0, 120);
  const el = document.getElementById("liveConsole");
  if (el) el.textContent = state.logs.join("\n");
}

function showToast(msg, isErr = false) {
  const el = document.getElementById("toast");
  el.textContent = msg;
  el.className = "toast visible" + (isErr ? " err" : "");
  logLine((isErr ? "ERROR: " : "") + msg);
  clearTimeout(window._toastTimer);
  window._toastTimer = setTimeout(() => { el.className = "toast"; }, 6500);
}

function switchTab(name) {
  document.querySelectorAll(".tab-pane").forEach(p => p.classList.remove("active"));
  document.querySelectorAll(".nav-btn").forEach(b => b.classList.remove("active"));
  const pane = document.getElementById("tab-" + name);
  const btn = document.querySelector(`.nav-btn[data-tab="${name}"]`);
  if (pane) pane.classList.add("active");
  if (btn) btn.classList.add("active");
  if (name === "ledger") loadLedger();
  if (name === "receipts") loadReceipts();
  if (name === "books") loadBooks();
  if (name === "style") loadStyleStudio();
}

async function api(url, opts = {}) {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
    ...opts,
  });
  let data = null;
  try { data = await res.json(); } catch (_) {}
  if (!res.ok) {
    let detail = (data && (data.detail || data.error)) || `HTTP ${res.status}`;
    if (Array.isArray(detail)) {
      detail = detail.map(d => {
        const loc = Array.isArray(d.loc) ? d.loc.slice(1).join(".") : "";
        return (loc ? loc + ": " : "") + (d.msg || JSON.stringify(d));
      }).join("; ");
    } else if (typeof detail === "object" && detail !== null) {
      detail = JSON.stringify(detail);
    }
    throw new Error(String(detail));
  }
  return data;
}

function escapeHtml(s) {
  return String(s || "").replace(/[&<>"']/g, c => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  }[c]));
}

async function loadStatus() {
  try {
    const st = await api("/api/v1/controller/status");
    state.status = st;

    const dot = document.getElementById("sysDot");
    const paused = !!st.paused;
    const busy = !!st.live_progress || (st.active_calls || 0) > 0;
    dot.className = "dot" + (paused ? " paused" : (busy ? " busy" : ""));

    const killBtn = document.getElementById("btnKillSwitch");
    killBtn.textContent = paused ? "Resume Controller" : "Kill Switch (Pause)";
    killBtn.className = paused ? "btn small" : "btn danger small";

    const clr = st.clearance || {};
    const clrBadge = document.getElementById("clearanceBadge");
    if (clr.passed) {
      clrBadge.className = "clearance-pill passed";
      clrBadge.textContent = "CLEARANCE: PASSED";
    } else if (clr.status === "REJECTED") {
      clrBadge.className = "clearance-pill rejected";
      clrBadge.textContent = "CLEARANCE: REJECTED";
    } else {
      clrBadge.className = "clearance-pill pending";
      clrBadge.textContent = "CLEARANCE: NOT RUN";
    }

    const ollamaText = state.ollamaReachable === true
      ? `ONLINE (${state.installedModelsCount} Qwen)`
      : (state.ollamaReachable === false ? "OFFLINE" : "checking...");
    const summary = document.getElementById("sysSummary");
    summary.innerHTML =
      `<div><strong>Ollama:</strong> ${escapeHtml(ollamaText)}</div>` +
      `<div><strong>Model:</strong> ${escapeHtml(st.default_model)}</div>` +
      `<div><strong>State:</strong> ${paused ? "PAUSED" : (busy ? "GENERATING" : "READY")}</div>` +
      `<div><strong>Context:</strong> ${st.limits?.num_ctx || 8192} &middot; <strong>Timeout:</strong> ${st.limits?.request_timeout_s || 900}s</div>` +
      `<div><strong>Autopilots:</strong> ${(st.running_autopilots || []).length} active</div>`;

    state.pollTick += 1;
    if (
      state.activeBook &&
      (st.running_autopilots || []).includes(state.activeBook.id) &&
      state.pollTick % 2 === 0
    ) {
      loadSelectedBook();
    }

    const banner = document.getElementById("liveBanner");
    if (st.live_progress) {
      banner.classList.add("visible");
      document.getElementById("liveBannerText").textContent =
        `Live Qwen Stream [${st.live_progress.stage}] on ${st.live_progress.model}...`;
      document.getElementById("liveBannerStats").textContent =
        `~${st.live_progress.words_est || 0} words (${st.live_progress.chars || 0} chars) · ${st.live_progress.elapsed_s || 0}s`;
    } else {
      banner.classList.remove("visible");
    }
  } catch (err) {
    document.getElementById("sysSummary").textContent = "Controller unreachable: " + err.message;
  }
}

async function loadConfigForm() {
  try {
    const [{ config }, modelsRes] = await Promise.all([
      api("/api/v1/controller/config"),
      api("/api/v1/controller/models").catch(() => ({ ollama_reachable: false, installed_qwen_models: [], allowed_models: [] })),
    ]);

    state.ollamaReachable = !!modelsRes.ollama_reachable;
    const sel = document.getElementById("cfgModel");
    const installed = modelsRes.installed_qwen_models || [];
    state.installedModelsCount = installed.length;
    const allowed = modelsRes.allowed_models || [];
    const allModels = Array.from(new Set([config.default_model, ...installed, ...allowed].filter(Boolean)));
    sel.innerHTML = allModels.map(m => {
      const tag = installed.includes(m) ? " (installed)" : "";
      return `<option value="${escapeHtml(m)}">${escapeHtml(m + tag)}</option>`;
    }).join("");
    sel.value = config.default_model || "";

    document.getElementById("cfgOllamaUrl").value = config.ollama_url || "http://127.0.0.1:11434";
    document.getElementById("cfgNumCtx").value = config.num_ctx || 8192;
    document.getElementById("cfgThreads").value = config.num_threads || 6;
    document.getElementById("cfgTimeout").value = config.request_timeout_s || 900;
    document.getElementById("cfgMaxConc").value = config.max_concurrent || 1;
    document.getElementById("cfgMaxRetries").value = config.max_beat_retries || 3;
    document.getElementById("cfgTargetBeats").value = config.target_beats || 180;
    document.getElementById("cfgMinWords").value = config.min_words || 750;
    document.getElementById("cfgTargetWords").value = config.target_words || 850;
    document.getElementById("cfgAnchorWords").value = config.prose_anchor_words || 1500;

    document.getElementById("cfgSentenceReview").checked = config.sentence_review_enabled !== false;
    document.getElementById("cfgStripThink").checked = config.strip_think_tags !== false;
    document.getElementById("cfgRequireApprovals").checked = !!config.require_stage_approvals;
    document.getElementById("cfgAutoLedger").checked = config.auto_extract_ledger !== false;
    document.getElementById("cfgBanEmDash").checked = config.ban_em_dashes !== false;
    document.getElementById("cfgBanSignpost").checked = config.ban_discipline_signposting !== false;
    document.getElementById("cfgBanFillers").checked = config.ban_filler_openers !== false;
    document.getElementById("cfgBanBullets").checked = config.ban_narrative_bullets !== false;
    document.getElementById("cfgBanWrapup").checked = config.ban_nonfinal_wrapup !== false;
    const enfEl = document.getElementById("cfgEnforceAuthorStyle");
    if (enfEl) enfEl.checked = config.enforce_author_style_gate !== false;
    document.getElementById("cfgVoiceSample").value = config.voice_sample || "";
  } catch (err) {
    showToast("Failed to load config: " + err.message, true);
  }
}

async function refreshLocalModels() {
  await loadConfigForm();
  showToast("Scanned local Ollama for installed Qwen models.");
}

async function saveControllerConfig() {
  const payload = {
    ollama_url: document.getElementById("cfgOllamaUrl").value.trim(),
    default_model: document.getElementById("cfgModel").value.trim(),
    num_ctx: Number(document.getElementById("cfgNumCtx").value),
    num_threads: Number(document.getElementById("cfgThreads").value),
    request_timeout_s: Number(document.getElementById("cfgTimeout").value),
    max_concurrent: Number(document.getElementById("cfgMaxConc").value),
    max_beat_retries: Number(document.getElementById("cfgMaxRetries").value),
    target_beats: Number(document.getElementById("cfgTargetBeats").value),
    min_words: Number(document.getElementById("cfgMinWords").value),
    target_words: Number(document.getElementById("cfgTargetWords").value),
    prose_anchor_words: Number(document.getElementById("cfgAnchorWords").value),
    sentence_review_enabled: document.getElementById("cfgSentenceReview").checked,
    strip_think_tags: document.getElementById("cfgStripThink").checked,
    require_stage_approvals: document.getElementById("cfgRequireApprovals").checked,
    auto_extract_ledger: document.getElementById("cfgAutoLedger").checked,
    ban_em_dashes: document.getElementById("cfgBanEmDash").checked,
    ban_discipline_signposting: document.getElementById("cfgBanSignpost").checked,
    ban_filler_openers: document.getElementById("cfgBanFillers").checked,
    ban_narrative_bullets: document.getElementById("cfgBanBullets").checked,
    ban_nonfinal_wrapup: document.getElementById("cfgBanWrapup").checked,
    enforce_author_style_gate: document.getElementById("cfgEnforceAuthorStyle") ? document.getElementById("cfgEnforceAuthorStyle").checked : true,
    voice_sample: document.getElementById("cfgVoiceSample").value,
  };
  try {
    await api("/api/v1/controller/config", { method: "POST", body: JSON.stringify(payload) });
    showToast("Controller configuration & voice sample saved to SQLite.");
    await loadStatus();
  } catch (err) {
    showToast("Save config failed: " + err.message, true);
  }
}

async function togglePause() {
  try {
    const isPaused = state.status && state.status.paused;
    await api(isPaused ? "/api/v1/controller/resume" : "/api/v1/controller/pause", { method: "POST" });
    showToast(isPaused ? "Controller resumed." : "Kill switch engaged — controller PAUSED.");
    await loadStatus();
  } catch (err) {
    showToast(err.message, true);
  }
}

/* CLEARANCE GATE TEST */
async function pickRandomTopic() {
  try {
    const res = await api("/api/v1/controller/quick-test/topics");
    const list = res.topics || [];
    if (list.length) {
      document.getElementById("qtTopic").value = list[Math.floor(Math.random() * list.length)];
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

function getModuleById(cat, id) {
  const list = (state.modules && state.modules[cat]) || [];
  return list.find(m => m.id === id) || list[0] || null;
}

function renderModuleSpecHtml(mod) {
  if (!mod) return "Select a locked Fiction or Nonfiction writing module.";
  const bullets = mod.ban_narrative_bullets ? "Bullets BANNED (continuous prose)" : "Procedural step lists allowed";
  return (
    `<div><strong>Locked Profile:</strong> ${escapeHtml(mod.category.toUpperCase())} &rarr; ${escapeHtml(mod.label)} ` +
    `<span class="badge">${mod.default_target_beats} beats · ${mod.default_min_words}-${mod.default_target_words}w</span></div>` +
    `<div><strong>Register Mandate:</strong> ${escapeHtml(mod.register_directive)}</div>` +
    `<div><strong>Anti-Drift Guardrails:</strong> ${escapeHtml(mod.anti_drift_rules)}</div>` +
    `<div><strong>Style Gate Filter:</strong> ${escapeHtml(bullets)} &middot; <strong>Ledger Focus:</strong> ${escapeHtml((mod.ledger_priority || []).join(", "))}</div>`
  );
}

function populateModuleDropdown(selectId, cat, selectedId) {
  const sel = document.getElementById(selectId);
  if (!sel) return null;
  const list = (state.modules && state.modules[cat]) || [];
  sel.innerHTML = list.map(m =>
    `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)} — ${escapeHtml(m.description)}</option>`
  ).join("");
  if (selectedId && list.some(m => m.id === selectedId)) {
    sel.value = selectedId;
  } else if (list.length) {
    sel.value = list[0].id;
  }
  return getModuleById(cat, sel.value);
}

function setNewCategory(cat, preferredModuleId = null, applyDefaults = true) {
  state.newCategory = cat === "fiction" ? "fiction" : "nonfiction";
  document.getElementById("newCatFiction").classList.toggle("active", state.newCategory === "fiction");
  document.getElementById("newCatNonfiction").classList.toggle("active", state.newCategory === "nonfiction");
  populateModuleDropdown("newModuleSelect", state.newCategory, preferredModuleId);
  onNewModuleChange(applyDefaults);
}

function defaultResearchModeFor(mod) {
  if (!mod) return "assisted_research";
  if (mod.category === "fiction") return "creative_fiction";
  const strictIds = new Set([
    "economics_political_economy", "history_nonfiction", "science_engineering",
    "legal_policy_governance", "military_strategy", "business_finance_investing",
    "medicine_health_science", "biography_narrative_nonfiction"
  ]);
  return strictIds.has(mod.id) ? "source_locked" : "assisted_research";
}

function setTotalWordsPreset(words) {
  const inp = document.getElementById("newTotalTargetWords");
  if (inp) inp.value = String(words);
  document.querySelectorAll(".preset-btn").forEach(btn => {
    btn.classList.toggle("active", Number(btn.getAttribute("data-words")) === Number(words));
  });
  recomputeSizingFromTotal();
}

function recomputeSizingFromTotal() {
  const total = Math.max(2000, Math.min(250000, Number(document.getElementById("newTotalTargetWords").value || 150000)));
  const sel = document.getElementById("newModuleSelect");
  const mod = getModuleById(state.newCategory, sel ? sel.value : "");
  let targetW = mod ? Number(mod.default_target_words || 850) : 850;
  let minW = mod ? Number(mod.default_min_words || 750) : 750;
  if (total < 15000) {
    targetW = Math.min(targetW, 550);
    minW = Math.min(minW, Math.max(200, targetW - 100));
  }
  let beats = Math.round(total / Math.max(100, targetW));
  if (beats > 300) {
    beats = 300;
    targetW = Math.min(1200, Math.max(250, Math.round(total / beats)));
    minW = Math.min(1000, Math.max(100, targetW - 100));
  } else if (beats < 8) {
    beats = 8;
    targetW = Math.min(1200, Math.max(250, Math.round(total / beats)));
    minW = Math.min(1000, Math.max(100, targetW - 100));
  }
  document.getElementById("newTargetBeats").value = String(beats);
  document.getElementById("newMinWords").value = String(minW);
  document.getElementById("newTargetWords").value = String(targetW);
  updateSizingPreview();
}

function updateSizingPreview() {
  const sel = document.getElementById("newModuleSelect");
  const mod = getModuleById(state.newCategory, sel ? sel.value : "");
  const box = document.getElementById("newModuleSpec");
  if (!box) return;
  const total = Number(document.getElementById("newTotalTargetWords").value || 150000);
  const beats = Number(document.getElementById("newTargetBeats").value || 180);
  const minW = Number(document.getElementById("newMinWords").value || 750);
  const tgtW = Number(document.getElementById("newTargetWords").value || 850);
  const modeEl = document.getElementById("newResearchMode");
  const modeVal = modeEl ? modeEl.value : "assisted_research";
  box.innerHTML =
    renderModuleSpecHtml(mod) +
    `<div style="margin-top:6px;padding-top:6px;border-top:1px solid rgba(255,255,255,0.35);">` +
    `<strong>Sizing Plan:</strong> ${total.toLocaleString()} target words &rarr; ${beats} beats &times; ${minW}&ndash;${tgtW}w/beat ` +
    `&middot; <strong>Research Mode:</strong> <span class="badge">${escapeHtml(modeVal)}</span></div>`;
}

function onNewModuleChange(applyDefaults = false) {
  const sel = document.getElementById("newModuleSelect");
  const mod = getModuleById(state.newCategory, sel ? sel.value : "");
  if (applyDefaults && mod) {
    const modeEl = document.getElementById("newResearchMode");
    if (modeEl) modeEl.value = defaultResearchModeFor(mod);
    recomputeSizingFromTotal();
  } else {
    updateSizingPreview();
  }
}

function lockProjectSpec() {
  const sel = document.getElementById("newModuleSelect");
  const mod = getModuleById(state.newCategory, sel ? sel.value : "");
  if (!mod) {
    showToast("Select a locked Fiction or Nonfiction subgenre module first.", true);
    return;
  }
  const total = Number(document.getElementById("newTotalTargetWords").value || 150000);
  const beats = Number(document.getElementById("newTargetBeats").value || 180);
  const minW = Number(document.getElementById("newMinWords").value || 750);
  const tgtW = Number(document.getElementById("newTargetWords").value || 850);
  const modeVal = document.getElementById("newResearchMode").value;
  state.specLocked = true;
  state.wizardStep = 2;
  document.getElementById("wizardStep1").style.display = "none";
  document.getElementById("wizardStep2").style.display = "flex";
  document.getElementById("wizPill1").classList.remove("active");
  document.getElementById("wizPill1").classList.add("done");
  document.getElementById("wizPill2").classList.add("active");
  document.getElementById("wizardStatusBadge").textContent = "Step 2 of 2: Spec Locked";
  document.getElementById("lockedSpecBanner").innerHTML =
    `<div><strong>LOCKED SPEC:</strong> ${escapeHtml(mod.category.toUpperCase())} &rarr; ${escapeHtml(mod.label)} ` +
    `&middot; <strong>${total.toLocaleString()}w</strong> (${beats} beats @ ${minW}&ndash;${tgtW}w) ` +
    `&middot; Mode: <span class="badge ok">${escapeHtml(modeVal)}</span></div>`;
  document.getElementById("newTitle").focus();
}

function unlockProjectSpec() {
  state.specLocked = false;
  state.wizardStep = 1;
  document.getElementById("wizardStep1").style.display = "flex";
  document.getElementById("wizardStep2").style.display = "none";
  document.getElementById("wizPill1").classList.add("active");
  document.getElementById("wizPill1").classList.remove("done");
  document.getElementById("wizPill2").classList.remove("active");
  document.getElementById("wizardStatusBadge").textContent = "Step 1 of 2: Configure Spec";
}

function readFileAsBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const raw = String(reader.result || "");
      const idx = raw.indexOf(",");
      resolve(idx >= 0 ? raw.slice(idx + 1) : raw);
    };
    reader.onerror = () => reject(new Error("Failed to read file"));
    reader.readAsDataURL(file);
  });
}

function setBookCategory(cat, preferredModuleId = null) {
  state.bookCategory = cat === "fiction" ? "fiction" : "nonfiction";
  document.getElementById("bookCatFiction").classList.toggle("active", state.bookCategory === "fiction");
  document.getElementById("bookCatNonfiction").classList.toggle("active", state.bookCategory === "nonfiction");
  populateModuleDropdown("bookModuleSelect", state.bookCategory, preferredModuleId);
  renderBookModulePreview();
}

function renderBookModulePreview() {
  const sel = document.getElementById("bookModuleSelect");
  const mod = getModuleById(state.bookCategory, sel ? sel.value : "");
  const box = document.getElementById("bookModuleSpec");
  if (box) box.innerHTML = renderModuleSpecHtml(mod);
}

function setQtCategory(cat) {
  state.qtCategory = (cat === "fiction" || cat === "nonfiction") ? cat : "";
  document.getElementById("qtCatNone").classList.toggle("active", state.qtCategory === "");
  document.getElementById("qtCatFiction").classList.toggle("active", state.qtCategory === "fiction");
  document.getElementById("qtCatNonfiction").classList.toggle("active", state.qtCategory === "nonfiction");
  const sel = document.getElementById("qtModuleSelect");
  if (!state.qtCategory) {
    sel.disabled = true;
    sel.innerHTML = `<option value="">(General Clearance Mode — No Module Filter)</option>`;
  } else {
    sel.disabled = false;
    populateModuleDropdown("qtModuleSelect", state.qtCategory, null);
  }
}

async function loadModules() {
  try {
    const res = await api("/api/v1/controller/modules");
    state.modules = res;
    setNewCategory(res.default_category || "nonfiction", res.default_module || null, true);
    if (state.activeBook) {
      setBookCategory(state.activeBook.book_category || "nonfiction", state.activeBook.genre_module || null);
    } else {
      setBookCategory(res.default_category || "nonfiction", res.default_module || null);
    }
    setQtCategory(state.qtCategory);
  } catch (err) {
    showToast("Failed to load writing modules: " + err.message, true);
  }
}

async function runClearanceTest(presetWords, forceRandom) {
  const topicInput = document.getElementById("qtTopic");
  const minInput = document.getElementById("qtMinWords");
  if (presetWords) minInput.value = presetWords;
  const minWords = Number(minInput.value || 500);
  const topic = forceRandom ? null : (topicInput.value.trim() || null);
  const qtCat = state.qtCategory || null;
  const qtMod = qtCat ? (document.getElementById("qtModuleSelect").value || null) : null;

  const btns = ["btnClear500", "btnClear1000", "btnClearCustom"].map(id => document.getElementById(id));
  btns.forEach(b => b.disabled = true);
  document.getElementById("qtVerdictBadge").className = "badge";
  document.getElementById("qtVerdictBadge").textContent = "RUNNING...";
  document.getElementById("qtProse").textContent = `Running ${minWords}-word Clearance Gate Test with local Qwen...`;
  document.getElementById("qtLintReport").style.display = "none";
  document.getElementById("qtRewrites").style.display = "none";
  logLine(`Started ${minWords}w Clearance Gate Test (topic=${topic || "RANDOM"})`);

  try {
    const res = await api("/api/v1/controller/quick-test", {
      method: "POST",
      body: JSON.stringify({ topic, min_words: minWords, book_category: qtCat, genre_module: qtMod }),
    });
    if (res.topic) topicInput.value = res.topic;
    document.getElementById("qtMeta").textContent =
      `Topic: "${res.topic}" · ${res.word_count}w (floor ${res.min_words}w) · ${res.attempts} attempt(s) · ${res.model}`;
    document.getElementById("qtProse").textContent = res.prose || "(no output)";

    const badge = document.getElementById("qtVerdictBadge");
    if (res.passed) {
      badge.className = "badge ok";
      badge.textContent = "CLEARANCE PASSED";
      showToast(`Clearance Gate PASSED (${res.word_count} words on attempt ${res.attempts}).`);
    } else {
      badge.className = "badge bad";
      badge.textContent = "CLEARANCE REJECTED";
      showToast(res.error || "Clearance test rejected by Anti-LLM Style Gate.", true);
    }

    const lintBox = document.getElementById("qtLintReport");
    lintBox.style.display = "block";
    lintBox.textContent = JSON.stringify({
      clearance_status: res.clearance_status || (res.passed ? "PASSED" : "REJECTED"),
      word_count: res.word_count,
      min_words: res.min_words,
      attempts: res.attempts,
      violations: (res.lint_report && res.lint_report.violations) || [],
      sentence_review: res.sentence_review ? {
        sentence_count: res.sentence_review.sentence_count,
        flagged_count: res.sentence_review.flagged_count,
        rewritten_count: res.sentence_review.rewritten_count,
      } : null,
    }, null, 2);

    renderRewriteDiffs("qtRewrites", res.sentence_review && res.sentence_review.rewrites);
    await loadStatus();
  } catch (err) {
    document.getElementById("qtVerdictBadge").className = "badge bad";
    document.getElementById("qtVerdictBadge").textContent = "ERROR";
    document.getElementById("qtProse").textContent = "Error: " + err.message;
    showToast("Clearance test error: " + err.message, true);
  } finally {
    btns.forEach(b => b.disabled = false);
  }
}

function renderRewriteDiffs(containerId, rewrites) {
  const el = document.getElementById(containerId);
  if (!el) return;
  if (!rewrites || !rewrites.length) {
    el.style.display = "none";
    el.innerHTML = "";
    return;
  }
  el.style.display = "flex";
  el.innerHTML = `<div style="font-size:12px;font-weight:800;text-transform:uppercase;">Sentence-by-Sentence Review Rewrites (${rewrites.length})</div>` +
    rewrites.map(r => (
      `<div class="diff-item">` +
      `<div><span class="badge">Sentence #${r.id}</span> <strong>${escapeHtml(r.reason)}</strong></div>` +
      `<div class="diff-old">${escapeHtml(r.old)}</div>` +
      `<div class="diff-new">${escapeHtml(r.new)}</div>` +
      `</div>`
    )).join("");
}

/* BOOKS & PIPELINE */
async function loadBooks() {
  try {
    const res = await api("/api/v1/books");
    state.books = res.projects || [];
    const sel = document.getElementById("bookSelect");
    const prevId = state.activeBook ? state.activeBook.id : sel.value;
    if (!state.books.length) {
      sel.innerHTML = `<option value="">(No book projects yet)</option>`;
      document.getElementById("bookWorkspace").style.display = "none";
      state.activeBook = null;
      return;
    }
    sel.innerHTML = state.books.map(b =>
      `<option value="${escapeHtml(b.id)}">${escapeHtml(b.title)} (${b.beats_committed || 0}/${b.beats_total || b.target_beats} beats)</option>`
    ).join("");
    if (prevId && state.books.some(b => b.id === prevId)) {
      sel.value = prevId;
    }
    await loadSelectedBook();
  } catch (err) {
    showToast("Failed to load books: " + err.message, true);
  }
}

async function createBookProject() {
  if (!state.specLocked) {
    showToast("Complete Step 1 and lock your book spec first.", true);
    return;
  }
  const title = document.getElementById("newTitle").value.trim();
  const brief = document.getElementById("newBrief").value.trim();
  if (!title || !brief) {
    showToast("Book Title and Brief are required.", true);
    return;
  }
  const payload = {
    title,
    brief,
    book_category: state.newCategory,
    genre_module: document.getElementById("newModuleSelect").value,
    research_mode: document.getElementById("newResearchMode").value,
    total_target_words: Number(document.getElementById("newTotalTargetWords").value || 150000),
    style_guide: document.getElementById("newStyleGuide").value.trim(),
    voice_sample: document.getElementById("newVoiceSample").value.trim(),
    source_text: document.getElementById("newSourceText").value,
    target_beats: Number(document.getElementById("newTargetBeats").value || 180),
    min_words: Number(document.getElementById("newMinWords").value || 750),
    target_words: Number(document.getElementById("newTargetWords").value || 850),
  };
  try {
    const res = await api("/api/v1/books", { method: "POST", body: JSON.stringify(payload) });
    const fileInput = document.getElementById("newSourceFile");
    if (fileInput && fileInput.files && fileInput.files.length > 0) {
      const f = fileInput.files[0];
      const b64 = await readFileAsBase64(f);
      await api(`/api/v1/books/${encodeURIComponent(res.project.id)}/sources/upload`, {
        method: "POST",
        body: JSON.stringify({ filename: f.name, content_b64: b64 }),
      });
      fileInput.value = "";
    }
    showToast(`Created book "${res.project.title}" (${res.project.total_target_words.toLocaleString()}w target, ${res.project.target_beats} beats, mode: ${res.project.research_mode}).`);
    document.getElementById("newTitle").value = "";
    document.getElementById("newBrief").value = "";
    document.getElementById("newVoiceSample").value = "";
    document.getElementById("newSourceText").value = "";
    unlockProjectSpec();
    state.activeBook = res.project;
    await loadBooks();
  } catch (err) {
    showToast("Create book failed: " + err.message, true);
  }
}

async function loadSelectedBook() {
  const id = document.getElementById("bookSelect").value;
  if (!id) {
    document.getElementById("bookWorkspace").style.display = "none";
    state.activeBook = null;
    return;
  }
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(id)}`);
    state.activeBook = res.project;
    state.deleteArmedId = null;
    document.getElementById("btnDeleteBook").textContent = "Delete Book";
    renderBookWorkspace(res);
  } catch (err) {
    showToast("Load book failed: " + err.message, true);
  }
}

function renderBookWorkspace(data) {
  const p = data.project;
  const beats = data.beats || [];
  document.getElementById("bookWorkspace").style.display = "flex";
  const catLabel = (p.book_category || "nonfiction").toUpperCase();
  document.getElementById("activeBookTitle").textContent = `${p.title} [${catLabel}: ${p.genre}]`;
  const pdfBtn = document.getElementById("btnExportPdf");
  if (pdfBtn) pdfBtn.href = `/api/v1/books/${encodeURIComponent(p.id)}/export.pdf`;
  document.getElementById("btnExportMd").href = `/api/v1/books/${encodeURIComponent(p.id)}/export`;
  document.getElementById("btnExportHtml").href = `/api/v1/books/${encodeURIComponent(p.id)}/export.html`;
  document.getElementById("bookVoiceSample").value = p.voice_sample || "";
  setBookCategory(p.book_category || "nonfiction", p.genre_module || null);

  const ap = data.autopilot || {};
  document.getElementById("activeBookMeta").innerHTML =
    `<div><strong>Beats:</strong> ${p.beats_committed || 0} / ${p.beats_total || p.target_beats} committed &middot; ` +
    `<strong>Words:</strong> ${(p.total_words || 0).toLocaleString()} / ${(p.total_target_words || (p.target_beats * p.target_words)).toLocaleString()} &middot; ` +
    `<strong>Floor:</strong> ${p.min_words}&ndash;${p.target_words}w/beat &middot; ` +
    `<strong>Mode:</strong> <span class="badge">${escapeHtml(p.research_mode || "assisted_research")}</span></div>` +
    `<div><strong>Autopilot:</strong> ${escapeHtml(ap.status || "idle")} ${ap.running ? "(RUNNING)" : ""} ${ap.error ? " — " + escapeHtml(ap.error) : ""}</div>` +
    `<div><strong>Author Style:</strong> <span class="badge">${escapeHtml((data.active_style_profile && data.active_style_profile.name) || "Owner Default")}</span> &middot; <strong>Structure:</strong> <span class="badge">${escapeHtml((data.manuscript_structure && data.manuscript_structure.structure_mode === "chapters") ? "Chapters" : "Numbered Paragraphs [1], [2]...")}</span> &middot; <strong>Matching Field Guides:</strong> ${(data.matching_style_guides || []).length}</div>`;

  renderBookStyleControls(p, data.active_style_profile || null, data.matching_style_guides || []);

  renderResearchDossier(p, data.source_coverage || null, data.source_documents || [], data.evidence_archive || []);

  const passed = new Set(p.passed_gates || []);
  const approved = new Set(p.approved_gates || []);
  const approvable = new Set(["concept", "outline", "beat_plan"]);
  const stages = [
    { key: "read", label: "0. READ" },
    { key: "concept", label: "1. CONCEPT" },
    { key: "outline", label: "2. OUTLINE" },
    { key: "beat_plan", label: "3. BEAT PLAN" },
    { key: "beat_draft", label: "4. BEAT DRAFT" },
    { key: "continuity", label: "5. CONTINUITY" },
  ];
  document.getElementById("stageStepper").innerHTML = stages.map(s => {
    const ok = passed.has(s.key);
    const app = approved.has(s.key);
    const needsApprove = ok && !app && approvable.has(s.key);
    return (
      `<div class="stage-box ${ok ? "passed" : ""}">` +
      `<div class="stage-name">${s.label}</div>` +
      `<div class="stage-meta">${ok ? (app ? "PASSED & APPROVED" : "PASSED") : "LOCKED / PENDING"}</div>` +
      (needsApprove ? `<button class="btn small secondary" onclick="approveStage('${s.key}')">Approve Gate</button>` : "") +
      `</div>`
    );
  }).join("");

  document.getElementById("beatCountLabel").textContent = String(beats.length);
  const beatList = document.getElementById("beatList");
  if (!beats.length) {
    beatList.innerHTML = `<div style="font-size:13px;color:var(--muted);">Run Concept -> Outline -> Beat Plan to generate the beat schedule.</div>`;
  } else {
    beatList.innerHTML = beats.map(b => {
      const sel = state.activeBeatIndex === b.beat_index ? "selected" : "";
      const st = b.status === "committed" ? "ok" : (b.status === "failed" ? "bad" : "");
      return (
        `<div class="beat-row ${sel}" data-beat="${b.beat_index}" onclick="selectBeat(${b.beat_index})">` +
        `<div><strong>#${b.beat_index}</strong> (Ch ${b.chapter_number}) ${escapeHtml(b.title)}</div>` +
        `<div class="row"><span class="badge ${st}">${escapeHtml(b.status)}</span><span style="font-size:12px;">${b.word_count || 0}w</span></div>` +
        `</div>`
      );
    }).join("");
  }

  state._beatsMap = {};
  beats.forEach(b => { state._beatsMap[b.beat_index] = b; });
  if (state.activeBeatIndex && state._beatsMap[state.activeBeatIndex]) {
    showBeatDetail(state._beatsMap[state.activeBeatIndex]);
  }
}

function selectBeat(idx) {
  state.activeBeatIndex = idx;
  const b = state._beatsMap && state._beatsMap[idx];
  if (b) showBeatDetail(b);
  document.querySelectorAll(".beat-row").forEach(el => {
    el.classList.toggle("selected", Number(el.getAttribute("data-beat")) === Number(idx));
  });
}

function showBeatDetail(b) {
  document.getElementById("beatInspectorTitle").textContent = `Beat #${b.beat_index}: ${b.title}`;
  document.getElementById("beatInspectorMeta").textContent =
    `Chapter ${b.chapter_number} · Status: ${b.status} · Words: ${b.word_count || 0} · Objective: ${b.objective}`;
  document.getElementById("beatProseEditor").value = b.prose || b.pending_prose || "";
  const pktBox = document.getElementById("beatPacketBox");
  if (pktBox) pktBox.style.display = "none";
}

function renderResearchDossier(proj, cov, docs, evidence) {
  const meta = document.getElementById("sourceCoverageMeta");
  if (meta) {
    if (!cov || !cov.docs_total) {
      const warn = proj.research_mode === "source_locked"
        ? ` <span class="badge bad">REQUIRED FOR SOURCE-LOCKED MODE</span>`
        : "";
      meta.innerHTML = `<div><strong>Coverage:</strong> 0 documents attached.${warn}</div>`;
    } else {
      const st = cov.all_complete ? "ok" : "";
      meta.innerHTML =
        `<div><strong>Documents:</strong> ${cov.docs_completed} / ${cov.docs_total} complete &middot; ` +
        `<strong>Coverage:</strong> <span class="badge ${st}">${cov.percent_complete}%</span> ` +
        `(${(cov.covered_chars || 0).toLocaleString()} / ${(cov.total_chars || 0).toLocaleString()} chars) &middot; ` +
        `<strong>Corpus SHA256:</strong> <code>${escapeHtml((cov.corpus_sha256 || "").slice(0, 14))}</code></div>`;
    }
  }

  const listEl = document.getElementById("sourceDocsList");
  if (listEl) {
    if (!docs.length) {
      listEl.innerHTML = `<div style="font-size:12.5px;color:var(--muted);">Upload or paste research files above to build the frozen SHA-256 source index.</div>`;
    } else {
      listEl.innerHTML = docs.map(d =>
        `<div class="beat-row">` +
        `<div><strong>${escapeHtml(d.filename)}</strong> ` +
        `<span style="font-size:12px;color:var(--muted);">SHA256:${escapeHtml((d.sha256 || "").slice(0, 10))} &middot; ${(d.char_count || 0).toLocaleString()} chars</span></div>` +
        `<div class="row">` +
        `<span class="badge ${d.completed ? "ok" : ""}">${d.percent_read || 0}% READ</span>` +
        `<button type="button" class="btn danger small" onclick="deleteSourceDoc('${escapeHtml(d.doc_id)}')">Remove</button>` +
        `</div></div>`
      ).join("");
    }
  }

  const bodyEl = document.getElementById("evidenceArchiveBody");
  if (bodyEl) {
    if (!evidence.length) {
      bodyEl.innerHTML = `<tr><td colspan="4" style="color:var(--muted);">Run Multi-Doc READ Coverage to extract SHA-256 verified verbatim evidence records.</td></tr>`;
    } else {
      bodyEl.innerHTML = evidence.slice(0, 60).map(ev =>
        `<tr>` +
        `<td><code>${escapeHtml((ev.evidence_id || "").slice(0, 12))}</code>${ev.pinned ? ' <span class="badge ok">PIN</span>' : ""}</td>` +
        `<td>${escapeHtml(ev.doc_filename || "")}</td>` +
        `<td><span class="badge">${escapeHtml(ev.category || "")}</span></td>` +
        `<td><div><strong>${escapeHtml(ev.claim_summary || "")}</strong></div>` +
        `<div style="font-size:12px;opacity:0.9;margin-top:2px;">&ldquo;${escapeHtml((ev.verbatim_quote || "").slice(0, 220))}&rdquo;</div></td>` +
        `</tr>`
      ).join("");
    }
  }
}

async function uploadDossierFile() {
  if (!state.activeBook) return;
  const inp = document.getElementById("dossierFileInput");
  if (!inp || !inp.files || !inp.files.length) {
    showToast("Choose a source file to upload first.", true);
    return;
  }
  const f = inp.files[0];
  try {
    const b64 = await readFileAsBase64(f);
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/sources/upload`, {
      method: "POST",
      body: JSON.stringify({ filename: f.name, content_b64: b64 }),
    });
    inp.value = "";
    showToast(`Attached frozen source "${f.name}". Run READ Coverage to index evidence.`);
    await loadSelectedBook();
  } catch (err) {
    showToast("Upload source failed: " + err.message, true);
  }
}

async function attachPastedSource() {
  if (!state.activeBook) return;
  const filename = document.getElementById("dossierDocName").value.trim() || "research_notes.txt";
  const content_text = document.getElementById("dossierDocContent").value.trim();
  if (!content_text) {
    showToast("Paste source text before attaching.", true);
    return;
  }
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/sources`, {
      method: "POST",
      body: JSON.stringify({ filename, content_text }),
    });
    document.getElementById("dossierDocName").value = "";
    document.getElementById("dossierDocContent").value = "";
    showToast(`Attached source "${filename}". Run READ Coverage to index evidence.`);
    await loadSelectedBook();
  } catch (err) {
    showToast("Attach source failed: " + err.message, true);
  }
}

async function deleteSourceDoc(docId) {
  if (!state.activeBook) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/sources/${encodeURIComponent(docId)}`, {
      method: "DELETE",
    });
    showToast("Removed source document and updated corpus digest.");
    await loadSelectedBook();
  } catch (err) {
    showToast("Remove source failed: " + err.message, true);
  }
}

async function inspectSelectedBeatPacket() {
  if (!state.activeBook || !state.activeBeatIndex) {
    showToast("Select a beat first to inspect its frozen BeatContextPacket.", true);
    return;
  }
  const pktBox = document.getElementById("beatPacketBox");
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/beats/${state.activeBeatIndex}/packet`);
    const pkt = res.packet || {};
    const summary = [
      `LOTUS FROZEN BEAT CONTEXT PACKET (Beat #${pkt.beat_index} / ${pkt.total_beats})`,
      `Packet SHA-256 : ${pkt.packet_sha256 || ""}`,
      `Locked Module  : ${pkt.book_category} -> ${pkt.genre_module_label} (${pkt.genre_module_id})`,
      `Research Mode  : ${pkt.research_mode} | Target Book: ${(pkt.total_target_words || 0).toLocaleString()}w`,
      `Prompt Budget  : ${(res.prompt_chars || 0).toLocaleString()} chars | Prose Anchor: ${pkt.prose_anchor_words || 0}w`,
      `Bounded Evidence IDs (${(pkt.evidence_ids || []).length}): ${(pkt.evidence_ids || []).slice(0, 8).map(x => x.slice(0, 10)).join(", ") || "None"}`,
      `--- PROMPT PREVIEW ---`,
      res.prompt_preview || "",
    ].join("\n");
    pktBox.textContent = summary;
    pktBox.style.display = "block";
  } catch (err) {
    showToast("Inspect packet failed: " + err.message, true);
  }
}

async function deleteSelectedBook() {
  if (!state.activeBook) return;
  const pid = state.activeBook.id;
  if (state.deleteArmedId !== pid) {
    state.deleteArmedId = pid;
    document.getElementById("btnDeleteBook").textContent = "Confirm Delete?";
    showToast(`Click "Confirm Delete?" again to permanently delete "${state.activeBook.title}".`);
    return;
  }
  try {
    await api(`/api/v1/books/${encodeURIComponent(pid)}`, { method: "DELETE" });
    showToast(`Deleted book "${state.activeBook.title}".`);
    state.activeBook = null;
    state.activeBeatIndex = null;
    state.deleteArmedId = null;
    await loadBooks();
  } catch (err) {
    showToast("Delete failed: " + err.message, true);
  }
}

async function saveBookModule() {
  if (!state.activeBook) return;
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/module`, {
      method: "POST",
      body: JSON.stringify({
        book_category: state.bookCategory,
        genre_module: document.getElementById("bookModuleSelect").value,
      }),
    });
    showToast(`Locked writing module updated to ${res.project.book_category.toUpperCase()} -> ${res.project.genre}.`);
    await loadSelectedBook();
  } catch (err) {
    showToast("Save module failed: " + err.message, true);
  }
}

async function saveBookVoice() {
  if (!state.activeBook) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/voice`, {
      method: "POST",
      body: JSON.stringify({ voice_sample: document.getElementById("bookVoiceSample").value }),
    });
    showToast("Per-book voice sample saved.");
    await loadSelectedBook();
  } catch (err) {
    showToast("Save book voice failed: " + err.message, true);
  }
}

async function runStage(stagePath) {
  if (!state.activeBook) return;
  showToast(`Running stage: ${stagePath}...`);
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/stage/${stagePath}`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    showToast(`Stage "${stagePath}" completed.`);
    await loadSelectedBook();
  } catch (err) {
    showToast(`Stage "${stagePath}" failed: ${err.message}`, true);
  }
}

async function approveStage(stageName) {
  if (!state.activeBook) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/stage/${encodeURIComponent(stageName)}/approve`, {
      method: "POST",
    });
    showToast(`Stage "${stageName}" approved.`);
    await loadSelectedBook();
  } catch (err) {
    showToast(err.message, true);
  }
}

async function draftNextBeat() {
  if (!state.activeBook) return;
  showToast("Drafting next pending beat through Anti-LLM Style Gate...");
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/beats/draft-next`, {
      method: "POST",
      body: JSON.stringify({ count: 1 }),
    });
    const first = (res.drafted || [])[0];
    if (first && first.sentence_review) {
      renderRewriteDiffs("beatRewrites", first.sentence_review.rewrites);
    }
    showToast(res.ok ? "Beat drafted and committed." : "Beat rejected by Anti-LLM Style Gate.");
    await loadSelectedBook();
  } catch (err) {
    showToast("Draft failed: " + err.message, true);
  }
}

async function draftSelectedBeat() {
  if (!state.activeBook || !state.activeBeatIndex) {
    showToast("Select a beat first.", true);
    return;
  }
  showToast(`Drafting Beat #${state.activeBeatIndex}...`);
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/beats/${state.activeBeatIndex}/draft`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    if (res.sentence_review) renderRewriteDiffs("beatRewrites", res.sentence_review.rewrites);
    showToast(res.committed ? `Beat #${state.activeBeatIndex} committed (${res.word_count}w).` : (res.error || "Beat rejected."), !res.committed);
    await loadSelectedBook();
  } catch (err) {
    showToast("Draft beat failed: " + err.message, true);
  }
}

async function aiEditSelectedBeat() {
  if (!state.activeBook || !state.activeBeatIndex) return;
  showToast(`Running Qwen Edit on Beat #${state.activeBeatIndex}...`);
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/beats/${state.activeBeatIndex}/edit`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    showToast(res.committed ? `Beat #${state.activeBeatIndex} edited & verified.` : "Edit rejected by Anti-LLM Style Gate.", !res.committed);
    await loadSelectedBook();
  } catch (err) {
    showToast("Qwen edit failed: " + err.message, true);
  }
}

async function saveManualBeat() {
  if (!state.activeBook || !state.activeBeatIndex) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/beats/${state.activeBeatIndex}`, {
      method: "PUT",
      body: JSON.stringify({ prose: document.getElementById("beatProseEditor").value, reset_to_pending: false }),
    });
    showToast(`Manual prose saved for Beat #${state.activeBeatIndex}.`);
    await loadSelectedBook();
  } catch (err) {
    showToast("Manual save failed: " + err.message, true);
  }
}

async function resetSelectedBeat() {
  if (!state.activeBook || !state.activeBeatIndex) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/beats/${state.activeBeatIndex}`, {
      method: "PUT",
      body: JSON.stringify({ prose: "", reset_to_pending: true }),
    });
    showToast(`Beat #${state.activeBeatIndex} reset to pending.`);
    await loadSelectedBook();
  } catch (err) {
    showToast("Reset beat failed: " + err.message, true);
  }
}

async function runContinuity() {
  if (!state.activeBook) return;
  showToast("Running Continuity Audit...");
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/continuity`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    showToast(res.passed ? "Continuity audit PASSED." : "Continuity conflicts found — check Receipts.", !res.passed);
    await loadSelectedBook();
  } catch (err) {
    showToast("Continuity failed: " + err.message, true);
  }
}

async function startAutopilot() {
  if (!state.activeBook) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/autopilot/start`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    showToast("Overnight Autopilot started (crash-safe SQLite WAL checkpoints active).");
    await loadSelectedBook();
    await loadStatus();
  } catch (err) {
    showToast("Autopilot start failed: " + err.message, true);
  }
}

async function stopAutopilot() {
  if (!state.activeBook) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/autopilot/stop`, { method: "POST" });
    showToast("Overnight Autopilot stopped.");
    await loadSelectedBook();
    await loadStatus();
  } catch (err) {
    showToast(err.message, true);
  }
}

/* LEDGER */
async function loadLedger() {
  const body = document.getElementById("ledgerBody");
  if (!state.activeBook) {
    body.innerHTML = `<tr><td colspan="6">Select a book in the Book Pipeline tab first.</td></tr>`;
    return;
  }
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/ledger`);
    const rows = res.entries || [];
    if (!rows.length) {
      body.innerHTML = `<tr><td colspan="6">No locked canon entries yet for "${escapeHtml(state.activeBook.title)}".</td></tr>`;
      return;
    }
    body.innerHTML = rows.map(e =>
      `<tr>` +
      `<td><span class="badge">${escapeHtml(e.category)}</span></td>` +
      `<td><strong>${escapeHtml(e.entry_key)}</strong></td>` +
      `<td>${escapeHtml(e.entry_value)}</td>` +
      `<td>${e.introduced_at_beat || 0}</td>` +
      `<td>${e.locked ? "LOCKED" : "open"}</td>` +
      `<td><button class="btn danger small" onclick="deleteLedgerEntry('${escapeHtml(e.id)}')">Delete</button></td>` +
      `</tr>`
    ).join("");
  } catch (err) {
    showToast("Ledger load failed: " + err.message, true);
  }
}

async function addLedgerEntry() {
  if (!state.activeBook) {
    showToast("Select a book project first.", true);
    return;
  }
  const entry_key = document.getElementById("ledKey").value.trim();
  const entry_value = document.getElementById("ledVal").value.trim();
  if (!entry_key || !entry_value) {
    showToast("Key and Value are required.", true);
    return;
  }
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/ledger`, {
      method: "POST",
      body: JSON.stringify({
        category: document.getElementById("ledCat").value,
        entry_key,
        entry_value,
        locked: true,
      }),
    });
    document.getElementById("ledKey").value = "";
    document.getElementById("ledVal").value = "";
    showToast("Canon entry locked into SQLite Rolling State Ledger.");
    await loadLedger();
  } catch (err) {
    showToast("Add ledger entry failed: " + err.message, true);
  }
}

async function deleteLedgerEntry(entryId) {
  if (!state.activeBook) return;
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/ledger/${encodeURIComponent(entryId)}`, {
      method: "DELETE",
    });
    await loadLedger();
  } catch (err) {
    showToast(err.message, true);
  }
}

/* RECEIPTS */
async function loadReceipts() {
  try {
    const res = await api("/api/v1/controller/events?limit=60");
    const events = res.events || [];
    const body = document.getElementById("receiptsBody");
    if (!events.length) {
      body.innerHTML = `<tr><td colspan="5">No SHA-256 gate receipts recorded yet.</td></tr>`;
      return;
    }
    body.innerHTML = events.map(ev => {
      const ok = ["final_accepted", "sentence_review_applied", "controller_auto_resume"].includes(ev.event);
      const bad = ["review_rejected", "clearance_rejected", "edit_rejected"].includes(ev.event);
      return (
        `<tr>` +
        `<td>${escapeHtml((ev.created_at || "").slice(0, 19).replace("T", " "))}</td>` +
        `<td><span class="badge">${escapeHtml(ev.stage)}</span></td>` +
        `<td><span class="badge ${ok ? "ok" : (bad ? "bad" : "")}">${escapeHtml(ev.event)}</span></td>` +
        `<td>${escapeHtml(ev.detail || "")}</td>` +
        `<td style="font-family:monospace;font-size:11px;">${escapeHtml((ev.output_sha256 || ev.input_sha256 || "").slice(0, 14))}</td>` +
        `</tr>`
      );
    }).join("");
  } catch (err) {
    showToast("Receipts load failed: " + err.message, true);
  }
}

async function refreshAll() {
  await loadModules();
  await Promise.all([loadStatus(), loadConfigForm(), loadStyleStudio(), loadBooks(), loadReceipts()]);
}


function splitCsvList(val) {
  return String(val || "").split(",").map(s => s.trim()).filter(Boolean);
}

function fileToBase64(file) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const raw = String(reader.result || "");
      const idx = raw.indexOf(",");
      resolve(idx >= 0 ? raw.slice(idx + 1) : raw);
    };
    reader.onerror = () => reject(new Error("Failed to read file"));
    reader.readAsDataURL(file);
  });
}

function fieldLabelById(fid) {
  const all = [...(state.styleFields.nonfiction || []), ...(state.styleFields.fiction || [])];
  const found = all.find(m => m.id === fid);
  return found ? found.label : fid;
}

function renderBookStyleControls(project, activeProfile, matchingGuides) {
  const sel = document.getElementById("bookStyleProfileSelect");
  if (sel) {
    const profiles = state.styleProfiles || [];
    const currentId = project.style_profile_id || "";
    const opts = [`<option value="">Use Global Active Default (${escapeHtml(activeProfile ? activeProfile.name : "Owner Default")})</option>`];
    profiles.forEach(pr => {
      const selected = currentId === pr.id ? " selected" : "";
      opts.push(`<option value="${escapeHtml(pr.id)}"${selected}>${escapeHtml(pr.name)}${pr.is_builtin ? " [Owner Default]" : ""}</option>`);
    });
    sel.innerHTML = opts.join("");
  }
  const ssel = document.getElementById("bookStructureSelect");
  if (ssel) ssel.value = project.structure_mode || "";
  const box = document.getElementById("bookActiveStyleGuides");
  if (box) {
    if (!matchingGuides || !matchingGuides.length) {
      box.innerHTML = `<strong>Active Field Style Guides:</strong> None attached to this field yet (Author Style Profile gate still enforces voice cadence &amp; register).`;
    } else {
      const names = matchingGuides.map(g => `<span class="badge">${escapeHtml(g.name)} (${escapeHtml(g.scope_mode)})</span>`).join(" ");
      box.innerHTML = `<strong>Active Field Style Guides (${matchingGuides.length}):</strong> ${names}`;
    }
  }
}

async function saveBookStyleProfile() {
  if (!state.activeBook) return;
  const sel = document.getElementById("bookStyleProfileSelect");
  const profileId = sel ? sel.value : "";
  try {
    await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/style-profile`, {
      method: "POST",
      body: JSON.stringify({ style_profile_id: profileId }),
    });
    showToast("Book author style profile updated.");
    await loadSelectedBook();
  } catch (err) {
    showToast("Update book style profile failed: " + err.message, true);
  }
}

async function loadStyleStudio() {
  try {
    const [profRes, guideRes] = await Promise.all([
      api("/api/v1/style/profiles"),
      api("/api/v1/style/guides"),
    ]);
    state.styleProfiles = profRes.profiles || [];
    state.activeStyleProfileId = profRes.active_style_profile_id || profRes.default_owner_profile_id || "tomey_owner_default";
    state.styleGuides = guideRes.guides || [];
    state.styleFields = guideRes.fields || { nonfiction: [], fiction: [] };
    renderStyleProfiles();
    renderStyleGuideFieldCheckboxes();
    renderStyleGuides();
    renderEvalStyleSelectors();
    initStartWizardControls();
  } catch (err) {
    showToast("Failed to load Style Gates & Guides: " + err.message, true);
  }
}

function renderStyleProfiles() {
  const el = document.getElementById("styleProfilesList");
  if (!el) return;
  if (!state.styleProfiles.length) {
    el.innerHTML = `<div style="font-size:13px;color:var(--muted);">No author style profiles found.</div>`;
    return;
  }
  el.innerHTML = state.styleProfiles.map(p => {
    const isActive = p.id === state.activeStyleProfileId || p.is_active;
    const structDesc = p.structure_mode === "chapters" ? "Chapters" : `Numbered Paragraphs (${p.paragraph_number_format === "section_sign" ? "§1." : (p.paragraph_number_format === "plain_dot" ? "1." : "[1]")})`;
    const stats = `Structure: ${structDesc} · Avg sentence: ${p.target_avg_sentence_words}w (band ${p.min_avg_sentence_words ?? "-"}-${p.max_avg_sentence_words ?? "-"}) · Contractions ≤ ${p.max_contractions_per_1k ?? "-"}/1k`;
    return (
      `<div class="beat-row" style="cursor:default;display:flex;justify-content:space-between;align-items:center;gap:12px;">` +
      `<div>` +
      `<div><strong>${escapeHtml(p.name)}</strong> ` +
      (p.is_builtin ? `<span class="badge">OWNER DEFAULT</span> ` : "") +
      (isActive ? `<span class="badge ok">ACTIVE</span>` : "") +
      `</div>` +
      `<div style="font-size:12px;color:var(--muted);margin-top:2px;">${escapeHtml(p.description || "")}</div>` +
      `<div style="font-size:11px;color:var(--muted);margin-top:2px;">${escapeHtml(stats)}</div>` +
      `</div>` +
      `<div class="row">` +
      (!isActive ? `<button type="button" class="btn small primary" onclick="activateStyleProfile('${escapeHtml(p.id)}')">Activate</button>` : "") +
      (!p.is_builtin ? `<button type="button" class="btn small secondary" onclick="deleteStyleProfile('${escapeHtml(p.id)}')">Delete</button>` : "") +
      `</div>` +
      `</div>`
    );
  }).join("");
}

function renderStyleGuideFieldCheckboxes() {
  const nf = document.getElementById("sgFieldsNonfiction");
  const fic = document.getElementById("sgFieldsFiction");
  if (!nf || !fic) return;
  if (nf.childElementCount > 0 && fic.childElementCount > 0) return;
  nf.innerHTML = (state.styleFields.nonfiction || []).map(m =>
    `<label class="check" style="font-size:12px;"><input type="checkbox" class="sg-field-cb" data-cat="nonfiction" value="${escapeHtml(m.id)}" /> ${escapeHtml(m.label)}</label>`
  ).join("");
  fic.innerHTML = (state.styleFields.fiction || []).map(m =>
    `<label class="check" style="font-size:12px;"><input type="checkbox" class="sg-field-cb" data-cat="fiction" value="${escapeHtml(m.id)}" /> ${escapeHtml(m.label)}</label>`
  ).join("");
  toggleGuideFieldPicker();
}

function toggleGuideFieldPicker() {
  const mode = (document.getElementById("sgScopeMode") || {}).value || "fields";
  const wrap = document.getElementById("sgFieldsWrap");
  if (wrap) wrap.style.display = mode === "fields" ? "block" : "none";
}

function selectGuideFields(which) {
  document.querySelectorAll(".sg-field-cb").forEach(cb => {
    if (which === "none") cb.checked = false;
    else if (cb.dataset.cat === which) cb.checked = true;
  });
}

function renderStyleGuides() {
  const el = document.getElementById("styleGuidesList");
  if (!el) return;
  if (!state.styleGuides.length) {
    el.innerHTML = `<div style="font-size:13px;color:var(--muted);">No custom Style Guides yet. Add one below and pick the exact writing fields it applies to.</div>`;
    return;
  }
  el.innerHTML = state.styleGuides.map(g => {
    const scopeText = g.scope_mode === "fields"
      ? (g.applied_fields || []).map(fieldLabelById).join(", ")
      : g.scope_mode.toUpperCase() + " FIELDS";
    const rulesMeta = [];
    if ((g.forbidden_phrases || []).length) rulesMeta.push(`Forbidden: ${g.forbidden_phrases.length}`);
    if ((g.required_terms || []).length) rulesMeta.push(`Required: ${g.required_terms.length}`);
    if (g.forbid_first_person) rulesMeta.push("No 1st-person");
    if (g.forbid_second_person) rulesMeta.push("No 2nd-person");
    if (g.max_contractions_per_1k !== null && g.max_contractions_per_1k !== undefined) rulesMeta.push(`Contractions ≤ ${g.max_contractions_per_1k}/1k`);
    if (g.min_sentence_cv !== null && g.min_sentence_cv !== undefined) rulesMeta.push(`Min CV ≥ ${g.min_sentence_cv}`);
    return (
      `<div class="beat-row" style="cursor:default;display:flex;justify-content:space-between;align-items:flex-start;gap:12px;">` +
      `<div>` +
      `<div><strong>${escapeHtml(g.name)}</strong> ` +
      `<span class="badge ${g.enabled ? "ok" : "bad"}">${g.enabled ? "ENABLED" : "DISABLED"}</span> ` +
      `<span class="badge">Priority ${g.priority}</span></div>` +
      `<div style="font-size:12px;color:var(--muted);margin-top:2px;"><strong>Applies to:</strong> ${escapeHtml(scopeText || "None")}</div>` +
      (g.description ? `<div style="font-size:12px;color:var(--muted);margin-top:2px;">${escapeHtml(g.description)}</div>` : "") +
      (rulesMeta.length ? `<div style="font-size:11px;color:var(--muted);margin-top:2px;">${escapeHtml(rulesMeta.join(" · "))}</div>` : "") +
      `</div>` +
      `<div class="row">` +
      `<button type="button" class="btn small secondary" onclick="toggleStyleGuide('${escapeHtml(g.id)}')">${g.enabled ? "Disable" : "Enable"}</button>` +
      `<button type="button" class="btn small secondary" onclick="deleteStyleGuide('${escapeHtml(g.id)}')">Delete</button>` +
      `</div>` +
      `</div>`
    );
  }).join("");
}

function renderEvalStyleSelectors() {
  const fieldSel = document.getElementById("evalStyleField");
  if (fieldSel && fieldSel.options.length === 0) {
    const nfOpts = (state.styleFields.nonfiction || []).map(m => `<option value="nonfiction::${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join("");
    const ficOpts = (state.styleFields.fiction || []).map(m => `<option value="fiction::${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join("");
    fieldSel.innerHTML = `<optgroup label="Nonfiction">${nfOpts}</optgroup><optgroup label="Fiction">${ficOpts}</optgroup>`;
  }
  const profSel = document.getElementById("evalStyleProfile");
  if (profSel) {
    const prev = profSel.value;
    const opts = [`<option value="">Active Global Profile</option>`];
    (state.styleProfiles || []).forEach(p => {
      opts.push(`<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}</option>`);
    });
    profSel.innerHTML = opts.join("");
    if (prev) profSel.value = prev;
  }
}

async function extractStyleProfile() {
  const name = document.getElementById("extProfName").value.trim();
  if (!name) {
    showToast("Enter a profile name before extracting style.", true);
    return;
  }
  const fileEl = document.getElementById("extProfFile");
  const file = fileEl && fileEl.files && fileEl.files[0] ? fileEl.files[0] : null;
  let content_b64 = "";
  let filename = "";
  if (file) {
    filename = file.name;
    content_b64 = await fileToBase64(file);
  }
  const payload = {
    name,
    description: document.getElementById("extProfDesc").value.trim(),
    works_text: document.getElementById("extProfText").value,
    filename,
    content_b64,
    style_directives: document.getElementById("extProfDirectives").value.trim(),
    forbidden_phrases: splitCsvList(document.getElementById("extProfForbidden").value),
    preferred_terms: splitCsvList(document.getElementById("extProfPreferred").value),
    activate: document.getElementById("extProfActivate").checked,
  };
  try {
    const res = await api("/api/v1/style/profiles/extract", { method: "POST", body: JSON.stringify(payload) });
    showToast(`Extracted Author Style Profile "${res.profile.name}".`);
    document.getElementById("extProfName").value = "";
    document.getElementById("extProfDesc").value = "";
    document.getElementById("extProfText").value = "";
    if (fileEl) fileEl.value = "";
    await loadStyleStudio();
  } catch (err) {
    showToast("Extract style profile failed: " + err.message, true);
  }
}

async function activateStyleProfile(profileId) {
  try {
    await api(`/api/v1/style/profiles/${encodeURIComponent(profileId)}/activate`, { method: "POST" });
    showToast("Active Author Style Profile updated.");
    await loadStyleStudio();
    if (state.activeBook) await loadSelectedBook();
  } catch (err) {
    showToast("Activate profile failed: " + err.message, true);
  }
}

async function deleteStyleProfile(profileId) {
  try {
    await api(`/api/v1/style/profiles/${encodeURIComponent(profileId)}`, { method: "DELETE" });
    showToast("Author Style Profile deleted.");
    await loadStyleStudio();
  } catch (err) {
    showToast("Delete profile failed: " + err.message, true);
  }
}

function optFloat(id) {
  const el = document.getElementById(id);
  if (!el) return null;
  const v = el.value.trim();
  return v === "" ? null : Number(v);
}

async function saveStyleGuide() {
  const name = document.getElementById("sgName").value.trim();
  if (!name) {
    showToast("Enter a name for the Style Guide.", true);
    return;
  }
  const scope_mode = document.getElementById("sgScopeMode").value;
  const applied_fields = scope_mode === "fields"
    ? Array.from(document.querySelectorAll(".sg-field-cb:checked")).map(cb => cb.value)
    : [];
  if (scope_mode === "fields" && !applied_fields.length) {
    showToast("Select at least one writing field for this Style Guide (or switch Scope Mode).", true);
    return;
  }
  const fileEl = document.getElementById("sgFileInput");
  const file = fileEl && fileEl.files && fileEl.files[0] ? fileEl.files[0] : null;
  const rulesText = document.getElementById("sgRulesText").value.trim();

  try {
    if (file && !rulesText) {
      const content_b64 = await fileToBase64(file);
      const res = await api("/api/v1/style/guides/upload", {
        method: "POST",
        body: JSON.stringify({
          name,
          filename: file.name,
          content_b64,
          description: document.getElementById("sgDesc").value.trim(),
          scope_mode,
          applied_fields,
          forbidden_phrases: splitCsvList(document.getElementById("sgForbidden").value),
          required_terms: splitCsvList(document.getElementById("sgRequired").value),
          forbid_first_person: document.getElementById("sgForbidFirstPerson").checked,
          forbid_second_person: document.getElementById("sgForbidSecondPerson").checked,
        structure_mode: (document.getElementById("sgStructureMode") && document.getElementById("sgStructureMode").value) || null,
        paragraph_number_format: (document.getElementById("sgParaNumFmt") && document.getElementById("sgParaNumFmt").value) || null,
          priority: Number(document.getElementById("sgPriority").value || 10),
        }),
      });
      showToast(`Uploaded Style Guide "${res.guide.name}".`);
    } else {
      const payload = {
        name,
        description: document.getElementById("sgDesc").value.trim(),
        enabled: true,
        scope_mode,
        applied_fields,
        rules_text: rulesText,
        forbidden_phrases: splitCsvList(document.getElementById("sgForbidden").value),
        required_terms: splitCsvList(document.getElementById("sgRequired").value),
        max_contractions_per_1k: optFloat("sgMaxContractions"),
        max_exclamations_per_1k: optFloat("sgMaxExclamations"),
        min_avg_sentence_words: optFloat("sgMinSentWords"),
        max_avg_sentence_words: optFloat("sgMaxSentWords"),
        min_sentence_cv: optFloat("sgMinSentCv"),
        forbid_first_person: document.getElementById("sgForbidFirstPerson").checked,
        forbid_second_person: document.getElementById("sgForbidSecondPerson").checked,
        priority: Number(document.getElementById("sgPriority").value || 10),
      };
      const res = await api("/api/v1/style/guides", { method: "POST", body: JSON.stringify(payload) });
      showToast(`Saved Style Guide "${res.guide.name}".`);
    }
    document.getElementById("sgName").value = "";
    document.getElementById("sgDesc").value = "";
    document.getElementById("sgRulesText").value = "";
    document.getElementById("sgForbidden").value = "";
    document.getElementById("sgRequired").value = "";
    if (fileEl) fileEl.value = "";
    await loadStyleStudio();
    if (state.activeBook) await loadSelectedBook();
  } catch (err) {
    showToast("Save Style Guide failed: " + err.message, true);
  }
}

async function toggleStyleGuide(guideId) {
  const g = (state.styleGuides || []).find(x => x.id === guideId);
  if (!g) return;
  try {
    await api("/api/v1/style/guides", {
      method: "POST",
      body: JSON.stringify({ ...g, enabled: !g.enabled }),
    });
    showToast(`Style Guide "${g.name}" ${g.enabled ? "disabled" : "enabled"}.`);
    await loadStyleStudio();
    if (state.activeBook) await loadSelectedBook();
  } catch (err) {
    showToast("Toggle Style Guide failed: " + err.message, true);
  }
}

async function deleteStyleGuide(guideId) {
  try {
    await api(`/api/v1/style/guides/${encodeURIComponent(guideId)}`, { method: "DELETE" });
    showToast("Style Guide deleted.");
    await loadStyleStudio();
    if (state.activeBook) await loadSelectedBook();
  } catch (err) {
    showToast("Delete Style Guide failed: " + err.message, true);
  }
}

async function runStyleGateEval() {
  const text = document.getElementById("evalStyleText").value.trim();
  if (!text) {
    showToast("Paste prose to evaluate against the Style Gate.", true);
    return;
  }
  const rawField = (document.getElementById("evalStyleField").value || "nonfiction::economics_political_economy").split("::");
  const book_category = rawField[0] || "nonfiction";
  const genre_module = rawField[1] || "economics_political_economy";
  const profile_id = document.getElementById("evalStyleProfile").value || null;
  try {
    const res = await api("/api/v1/style/evaluate", {
      method: "POST",
      body: JSON.stringify({ text, book_category, genre_module, profile_id }),
    });
    const r = res.result;
    const m = r.metrics || {};
    const guides = (r.applied_guides || []).map(g => g.name).join(", ") || "None";
    const viols = (r.violations || []).length
      ? "<ul>" + r.violations.map(v => `<li><strong>[${escapeHtml(v.code || "STYLE")}]</strong> (${escapeHtml(v.source || "Style Gate")}) ${escapeHtml(v.message || String(v))}${v.snippet ? ` — <em>${escapeHtml(v.snippet)}</em>` : ""}</li>`).join("") + "</ul>"
      : `<div style="color:var(--ok);">No style gate violations.</div>`;
    document.getElementById("evalStyleOutput").innerHTML =
      `<div><strong>Result:</strong> <span class="badge ${r.passed ? "ok" : "bad"}">${r.passed ? "PASSED" : "BLOCKED"}</span> &middot; ` +
      `<strong>Style Match Score:</strong> ${r.style_match_score}/100 &middot; ` +
      `<strong>Profile:</strong> ${escapeHtml(r.profile_name)} &middot; ` +
      `<strong>Field:</strong> ${escapeHtml(res.field.label)}</div>` +
      `<div><strong>Applied Field Guides:</strong> ${escapeHtml(guides)}</div>` +
      `<div><strong>Metrics:</strong> ${m.word_count || 0}w · ${m.sentence_count || 0} sents · Avg sent ${m.avg_sentence_words || 0}w · CV ${m.sentence_cv || 0} · Contractions ${m.contractions_per_1k || 0}/1k · Exclamations ${m.exclamations_per_1k || 0}/1k</div>` +
      viols;
  } catch (err) {
    showToast("Style Gate evaluation failed: " + err.message, true);
  }
}


let swCategory = "nonfiction";
let swStep = 1;

function initStartWizardControls() {
  populateStartWizardModules();
  const profSel = document.getElementById("swStyleProfile");
  if (profSel) {
    const prev = profSel.value;
    const opts = [`<option value="">Active Global Profile (Owner Default)</option>`];
    (state.styleProfiles || []).forEach(p => {
      opts.push(`<option value="${escapeHtml(p.id)}">${escapeHtml(p.name)}${p.is_builtin ? " [Default]" : ""}</option>`);
    });
    profSel.innerHTML = opts.join("");
    if (prev) profSel.value = prev;
  }
  updateStartWizardMatchedGuides();
}

function populateStartWizardModules() {
  const sel = document.getElementById("swModuleSelect");
  if (!sel) return;
  const mods = (state.modules && state.modules[swCategory]) || (state.styleFields && state.styleFields[swCategory]) || [];
  if (!mods.length) return;
  const prev = sel.value;
  sel.innerHTML = mods.map(m => `<option value="${escapeHtml(m.id)}">${escapeHtml(m.label)}</option>`).join("");
  if (prev && mods.some(m => m.id === prev)) sel.value = prev;
}

function setStartWizardCategory(cat) {
  swCategory = cat === "fiction" ? "fiction" : "nonfiction";
  const nfBtn = document.getElementById("swCatNonfiction");
  const fBtn = document.getElementById("swCatFiction");
  if (nfBtn) nfBtn.classList.toggle("active", swCategory === "nonfiction");
  if (fBtn) fBtn.classList.toggle("active", swCategory === "fiction");
  populateStartWizardModules();
  updateStartWizardMatchedGuides();
}

function setStartWords(n) {
  const el = document.getElementById("swTargetWords");
  if (el) el.value = String(n);
}

function updateStartWizardMatchedGuides() {
  const box = document.getElementById("swMatchedGuidesBox");
  const modSel = document.getElementById("swModuleSelect");
  if (!box) return;
  const modId = modSel ? modSel.value : "";
  const matching = (state.styleGuides || []).filter(g => {
    if (!g.enabled) return false;
    if (g.scope_mode === "all") return true;
    if (g.scope_mode === swCategory) return true;
    return (g.applied_fields || []).includes(modId);
  });
  if (!matching.length) {
    box.innerHTML = `<strong>Matching Field Style Guides:</strong> None scoped to this field yet (your Author Style Profile gate still enforces voice, cadence &amp; numbered paragraphs).`;
  } else {
    box.innerHTML = `<strong>Matching Field Style Guides (${matching.length}):</strong> ` +
      matching.map(g => `<span class="badge">${escapeHtml(g.name)}</span>`).join(" ");
  }
}

function setStartWizardStep(step) {
  if (step >= 2) {
    const t = (document.getElementById("swTitle") || {}).value || "";
    const b = (document.getElementById("swBrief") || {}).value || "";
    if (t.trim().length < 2 || b.trim().length < 8) {
      showToast("Enter a book title and a brief premise first.", true);
      return;
    }
  }
  swStep = step;
  [1, 2, 3].forEach(i => {
    const pane = document.getElementById("startStep" + i);
    const pill = document.getElementById("swPill" + i);
    if (pane) pane.style.display = i === step ? "flex" : "none";
    if (pill) {
      pill.classList.toggle("active", i === step);
      pill.classList.toggle("done", i < step);
    }
  });
  if (step === 2) updateStartWizardMatchedGuides();
  if (step === 3) renderStartWizardSummary();
}

function renderStartWizardSummary() {
  const box = document.getElementById("swSummaryBox");
  if (!box) return;
  const title = document.getElementById("swTitle").value.trim();
  const author = document.getElementById("swAuthor").value.trim() || "Isaiz James Tomey";
  const modSel = document.getElementById("swModuleSelect");
  const fieldLabel = modSel && modSel.selectedOptions[0] ? modSel.selectedOptions[0].textContent : swCategory;
  const words = Number(document.getElementById("swTargetWords").value || 30000);
  const structVal = document.getElementById("swStructureMode").value;
  const structText = structVal === "chapters"
    ? "Traditional Chapters"
    : (structVal === "numbered_paragraphs" ? "Continuous Numbered Paragraphs ([1], [2], [3]...)" : "Inherit from Author Style Profile (Owner Default: Numbered Paragraphs [1], [2]...)");
  const profSel = document.getElementById("swStyleProfile");
  const profText = profSel && profSel.selectedOptions[0] ? profSel.selectedOptions[0].textContent : "Owner Default";
  const files = (document.getElementById("swSourceFiles") && document.getElementById("swSourceFiles").files) || [];
  const hasPaste = Boolean((document.getElementById("swSourcePaste").value || "").trim());
  const srcCount = files.length + (hasPaste ? 1 : 0);
  box.innerHTML =
    `<div><strong>Title:</strong> ${escapeHtml(title)} &middot; <strong>Author:</strong> ${escapeHtml(author)}</div>` +
    `<div><strong>Field:</strong> ${escapeHtml(swCategory.toUpperCase())} / ${escapeHtml(fieldLabel)} &middot; <strong>Target Length:</strong> ${words.toLocaleString()} words</div>` +
    `<div><strong>Structure:</strong> ${escapeHtml(structText)} &middot; <strong>Voice Profile:</strong> ${escapeHtml(profText)}</div>` +
    `<div><strong>Attached Sources:</strong> ${srcCount} document(s) &middot; <strong>Primary Export:</strong> Print-Ready PDF</div>`;
}

async function launchStartWizard(goWild) {
  const title = document.getElementById("swTitle").value.trim();
  const brief = document.getElementById("swBrief").value.trim();
  if (title.length < 2 || brief.length < 8) {
    showToast("Title and brief are required.", true);
    setStartWizardStep(1);
    return;
  }
  const btn = document.getElementById("btnGoWildLaunch");
  if (btn) btn.disabled = true;
  try {
    const sources = [];
    const fileInput = document.getElementById("swSourceFiles");
    if (fileInput && fileInput.files && fileInput.files.length) {
      for (const f of Array.from(fileInput.files)) {
        sources.push({ filename: f.name, content_b64: await fileToBase64(f) });
      }
    }
    const pasted = (document.getElementById("swSourcePaste").value || "").trim();
    if (pasted) {
      sources.push({ filename: "pasted_notes.txt", content_text: pasted });
    }
    const payload = {
      title,
      brief,
      author_name: document.getElementById("swAuthor").value.trim() || "Isaiz James Tomey",
      book_category: swCategory,
      genre_module: document.getElementById("swModuleSelect").value,
      total_target_words: Number(document.getElementById("swTargetWords").value || 30000),
      structure_mode: document.getElementById("swStructureMode").value,
      style_profile_id: document.getElementById("swStyleProfile").value,
      style_guide: document.getElementById("swStyleNotes").value.trim(),
      research_mode: document.getElementById("swResearchMode").value,
      sources,
      start_autopilot: Boolean(goWild),
      auto_approve_stages: document.getElementById("swAutoApprove").checked,
    };
    const res = await api("/api/v1/books/quick-launch", { method: "POST", body: JSON.stringify(payload) });
    showToast(goWild ? `Launched "${res.project.title}" in Go-Wild Autopilot!` : `Created "${res.project.title}".`);
    await loadBooks();
    const sel = document.getElementById("bookSelect");
    if (sel) {
      sel.value = res.project.id;
      await loadSelectedBook();
    }
    switchTab("books");
  } catch (err) {
    showToast("Launch failed: " + err.message, true);
  } finally {
    if (btn) btn.disabled = false;
  }
}

async function saveBookStyleAndStructure() {
  if (!state.activeBook) return;
  const profileId = (document.getElementById("bookStyleProfileSelect") || {}).value || "";
  const structureMode = (document.getElementById("bookStructureSelect") || {}).value || "";
  try {
    await Promise.all([
      api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/style-profile`, {
        method: "POST",
        body: JSON.stringify({ style_profile_id: profileId }),
      }),
      api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/structure`, {
        method: "POST",
        body: JSON.stringify({ structure_mode: structureMode }),
      }),
    ]);
    showToast("Book author style & manuscript structure updated.");
    await loadSelectedBook();
  } catch (err) {
    showToast("Update style & structure failed: " + err.message, true);
  }
}

async function runManuscriptPolish() {
  if (!state.activeBook) return;
  try {
    const res = await api(`/api/v1/books/${encodeURIComponent(state.activeBook.id)}/polish`, { method: "POST" });
    const box = document.getElementById("polishReportBox");
    if (box) {
      box.style.display = "block";
      const seams = (res.seam_issues || []).slice(0, 5).map(s => `<li>Seam echo ${escapeHtml(s.from_paragraph)} &rarr; ${escapeHtml(s.to_paragraph)}: ${escapeHtml(s.detail)}</li>`).join("");
      const reps = (res.repetition_issues || []).slice(0, 5).map(r => `<li>Repeated phrase (${escapeHtml(r.first_paragraph)} &amp; ${escapeHtml(r.repeat_paragraph)}): "${escapeHtml(r.phrase)}"</li>`).join("");
      box.innerHTML =
        `<div><strong>Manuscript Polish &amp; Citations:</strong> <span class="badge ${res.passed ? "ok" : "bad"}">${res.polish_score}/100</span> &middot; ` +
        `${res.paragraph_count} ${res.structure_mode === "chapters" ? "paragraphs (Chapters)" : "numbered paragraphs"} &middot; ` +
        `${(res.total_words || 0).toLocaleString()} words &middot; ` +
        `${res.citations_compiled} compiled citations (${res.sources_count} sources)</div>` +
        (seams || reps ? `<ul style="margin:6px 0 0 18px;">${seams}${reps}</ul>` : `<div style="color:var(--ok);margin-top:4px;">Clean transitions, low repetition, ready for print-ready PDF export.</div>`);
    }
    showToast(`Manuscript polish complete: ${res.polish_score}/100 (${res.citations_compiled} citations compiled).`);
  } catch (err) {
    showToast("Manuscript polish failed: " + err.message, true);
  }
}

refreshAll();
setInterval(loadStatus, 2500);
</script>
</body>
</html>
"""


@router.get("/studio", response_class=HTMLResponse, include_in_schema=False)
async def studio_home() -> HTMLResponse:
    return HTMLResponse(STUDIO_HTML)

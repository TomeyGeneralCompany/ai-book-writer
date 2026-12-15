"""Tomey General Company, LLC — Qwen Book Studio Web UI (WALT / MAVIS / LOTUS visual standard)."""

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
  <style>
    :root {
      --bg: #000000;
      --crimson: #c9031e;
      --crimson-dark: #a20218;
      --teal: #00beb6;
      --teal-hover: #009f99;
      --teal-active: #00948e;
      --teal-sub: #009e9a;
      --teal-input: #008f8b;
      --teal-btn: #00a9a2;
      --teal-console: #00736f;
      --border-aqua: #00c4bf;
      --white: #ffffff;
      --muted: rgba(255, 255, 255, 0.84);
      --line: rgba(255, 255, 255, 0.65);
    }

    * { box-sizing: border-box; }
    html, body {
      margin: 0;
      padding: 0;
      background: var(--bg);
      color: var(--white);
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
      -webkit-font-smoothing: antialiased;
    }

    .shell {
      display: grid;
      grid-template-columns: 233px minmax(0, 1fr);
      gap: 22px;
      max-width: 1462px;
      margin: 0 auto;
      padding: 18px 20px 44px;
      min-height: 100vh;
    }

    /* Sidebar (WALT / MAVIS exact geometry) */
    .sidebar {
      display: flex;
      flex-direction: column;
      gap: 14px;
    }

    .brand-card {
      background: var(--crimson);
      border: 3px solid var(--border-aqua);
      border-radius: 15px;
      height: 145px;
      display: flex;
      align-items: center;
      justify-content: center;
      padding: 12px;
      overflow: hidden;
    }
    .brand-card img {
      max-width: 100%;
      max-height: 118px;
      object-fit: contain;
      display: block;
    }

    .nav-list {
      display: flex;
      flex-direction: column;
      gap: 10px;
    }

    .nav-btn {
      width: 100%;
      text-align: left;
      background: var(--teal);
      color: var(--white);
      border: none;
      border-radius: 13px;
      font-size: 18px;
      font-weight: 700;
      padding: 16px 19px;
      cursor: pointer;
      transition: background 0.14s ease, box-shadow 0.14s ease;
      letter-spacing: 0.2px;
    }
    .nav-btn:hover { background: var(--teal-hover); }
    .nav-btn.active {
      background: var(--teal-active);
      box-shadow: 0 0 0 2px #ffffff inset;
    }

    .status-card {
      background: var(--teal);
      border-radius: 13px;
      padding: 16px;
      margin-top: 4px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .status-title {
      font-size: 16px;
      font-weight: 800;
      display: flex;
      align-items: center;
      gap: 8px;
      letter-spacing: 0.3px;
    }
    .dot {
      width: 11px;
      height: 11px;
      border-radius: 50%;
      display: inline-block;
      background: #9cff57;
      box-shadow: 0 0 8px rgba(156, 255, 87, 0.9);
      flex-shrink: 0;
    }
    .dot.paused {
      background: #ff4757;
      box-shadow: 0 0 8px rgba(255, 71, 87, 0.9);
    }
    .dot.busy {
      background: #ffe066;
      box-shadow: 0 0 8px rgba(255, 224, 102, 0.9);
    }

    .status-kv {
      font-size: 12.5px;
      line-height: 1.45;
      color: var(--white);
      background: var(--teal-sub);
      border-radius: 8px;
      padding: 10px;
      word-break: break-word;
    }
    .status-kv strong { font-weight: 800; }

    .clearance-pill {
      display: block;
      text-align: center;
      padding: 8px 10px;
      border-radius: 8px;
      font-size: 12px;
      font-weight: 800;
      letter-spacing: 0.6px;
      text-transform: uppercase;
      border: 1.5px solid #ffffff;
    }
    .clearance-pill.passed { background: #007d59; color: #ffffff; }
    .clearance-pill.pending { background: var(--teal-input); color: #ffffff; }
    .clearance-pill.rejected { background: var(--crimson); color: #ffffff; }

    /* Main Column */
    .workspace {
      display: flex;
      flex-direction: column;
      gap: 18px;
      min-width: 0;
    }

    .hero-header {
      min-height: 145px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 18px;
      padding: 4px 6px;
    }
    .hero-left {
      display: flex;
      align-items: center;
      gap: 20px;
      min-width: 0;
    }
    .separator {
      height: 100px;
      border-left: 3px solid #ffffff;
      flex-shrink: 0;
    }
    .hero-titles {
      display: flex;
      flex-direction: column;
      gap: 4px;
      min-width: 0;
    }
    .hero-titles strong {
      font-size: 64px;
      font-weight: 800;
      line-height: 0.96;
      letter-spacing: 1px;
      text-transform: uppercase;
      color: #ffffff;
    }
    .hero-titles span {
      font-size: 15px;
      font-weight: 600;
      color: var(--muted);
      letter-spacing: 0.4px;
    }
    .seal-box {
      flex-shrink: 0;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .seal-box img {
      width: 96px;
      height: 96px;
      object-fit: contain;
      display: block;
    }

    /* Live Streaming Banner */
    .live-banner {
      display: none;
      background: var(--crimson);
      border: 2px solid #ffffff;
      border-radius: 10px;
      padding: 12px 18px;
      align-items: center;
      justify-content: space-between;
      gap: 14px;
      font-size: 14px;
      font-weight: 700;
    }
    .live-banner.visible { display: flex; }

    /* Toast / Notice */
    .toast {
      display: none;
      background: var(--teal-console);
      border: 2px solid #ffffff;
      border-radius: 10px;
      padding: 12px 16px;
      font-size: 14px;
      font-weight: 700;
    }
    .toast.visible { display: block; }
    .toast.err { background: var(--crimson); }

    /* Panels & Subcards (WALT / MAVIS exact palette) */
    .tab-pane { display: none; flex-direction: column; gap: 18px; }
    .tab-pane.active { display: flex; }

    .panel {
      background: var(--teal);
      border-radius: 10px;
      padding: 20px;
      display: flex;
      flex-direction: column;
      gap: 14px;
    }
    .panel-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
      border-bottom: 1.5px solid rgba(255, 255, 255, 0.45);
      padding-bottom: 10px;
    }
    .panel-head h2 {
      margin: 0;
      font-size: 21px;
      font-weight: 800;
      letter-spacing: 0.4px;
      text-transform: uppercase;
    }
    .panel-sub {
      font-size: 13px;
      color: var(--muted);
      margin: 0;
    }

    .subcard {
      background: var(--teal-sub);
      border-radius: 10px;
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 12px;
    }
    .subcard h3 {
      margin: 0;
      font-size: 15px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.4px;
    }

    .grid-2 { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
    .grid-3 { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; }
    .grid-4 { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
    .row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }

    label.field {
      display: flex;
      flex-direction: column;
      gap: 5px;
      font-size: 12.5px;
      font-weight: 700;
      letter-spacing: 0.3px;
      text-transform: uppercase;
    }
    input[type="text"],
    input[type="number"],
    input[type="url"],
    select,
    textarea {
      width: 100%;
      background: var(--teal-input);
      border: 1px solid rgba(255, 255, 255, 0.65);
      border-radius: 7px;
      color: #ffffff;
      padding: 9px 11px;
      font-size: 14px;
      font-family: inherit;
      outline: none;
    }
    input::placeholder, textarea::placeholder { color: rgba(255, 255, 255, 0.65); }
    input:focus, select:focus, textarea:focus {
      border-color: #ffffff;
      box-shadow: 0 0 0 2px rgba(255, 255, 255, 0.3);
    }
    textarea { min-height: 92px; resize: vertical; line-height: 1.45; }

    label.check {
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13.5px;
      font-weight: 700;
      cursor: pointer;
      background: var(--teal-input);
      border: 1px solid rgba(255, 255, 255, 0.45);
      border-radius: 7px;
      padding: 8px 11px;
    }
    label.check input[type="checkbox"] {
      width: 16px;
      height: 16px;
      accent-color: #ffffff;
      cursor: pointer;
    }

    .btn {
      background: var(--teal-btn);
      color: #ffffff;
      border: 1.5px solid rgba(255, 255, 255, 0.85);
      border-radius: 8px;
      padding: 9px 15px;
      font-size: 13.5px;
      font-weight: 800;
      letter-spacing: 0.3px;
      cursor: pointer;
      transition: background 0.12s ease, transform 0.08s ease;
      text-decoration: none;
      display: inline-flex;
      align-items: center;
      justify-content: center;
      gap: 6px;
    }
    .btn:hover { background: var(--teal-hover); }
    .btn:active { transform: translateY(1px); }
    .btn:disabled { opacity: 0.55; cursor: not-allowed; }
    .btn.secondary { background: var(--teal-input); }
    .btn.secondary:hover { background: var(--teal-console); }
    .btn.danger { background: var(--crimson); border-color: #ffffff; }
    .btn.danger:hover { background: var(--crimson-dark); }
    .btn.small { padding: 6px 10px; font-size: 12px; }

    /* Stage Stepper */
    .stage-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(145px, 1fr));
      gap: 10px;
    }
    .stage-box {
      background: var(--teal-input);
      border: 1.5px solid rgba(255, 255, 255, 0.55);
      border-radius: 9px;
      padding: 11px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .stage-box.passed {
      background: #007d59;
      border-color: #ffffff;
    }
    .stage-name {
      font-size: 12px;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.5px;
    }
    .stage-meta {
      font-size: 11.5px;
      color: var(--muted);
    }

    /* Console & Prose Boxes */
    .console-box {
      background: var(--teal-console);
      border: 1px solid rgba(255, 255, 255, 0.55);
      border-radius: 8px;
      padding: 14px;
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 12.5px;
      line-height: 1.55;
      white-space: pre-wrap;
      word-break: break-word;
      max-height: 440px;
      overflow-y: auto;
    }
    .prose-box {
      background: var(--teal-console);
      border: 1px solid rgba(255, 255, 255, 0.65);
      border-radius: 8px;
      padding: 18px;
      font-size: 15px;
      line-height: 1.72;
      white-space: pre-wrap;
      max-height: 520px;
      overflow-y: auto;
    }

    /* Tables */
    .table-wrap { overflow-x: auto; }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 13px;
    }
    th, td {
      text-align: left;
      padding: 9px 10px;
      border-bottom: 1px solid rgba(255, 255, 255, 0.28);
      vertical-align: top;
    }
    th {
      font-size: 11.5px;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      background: var(--teal-input);
    }
    tr:hover td { background: rgba(0, 0, 0, 0.12); }

    .badge {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 800;
      text-transform: uppercase;
      border: 1px solid rgba(255, 255, 255, 0.75);
      background: var(--teal-input);
    }
    .badge.ok { background: #007d59; }
    .badge.bad { background: var(--crimson); }

    .wizard-steps {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
    }
    .wizard-step-pill {
      padding: 9px 12px;
      border-radius: 8px;
      border: 1px solid rgba(255, 255, 255, 0.55);
      background: var(--teal-input);
      font-size: 12.5px;
      font-weight: 800;
      letter-spacing: 0.35px;
      text-transform: uppercase;
      opacity: 0.72;
    }
    .wizard-step-pill.active {
      background: var(--crimson);
      border-color: #ffffff;
      opacity: 1;
    }
    .wizard-step-pill.done {
      background: #007d59;
      border-color: #ffffff;
      opacity: 1;
    }
    .preset-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 4px;
    }
    .preset-btn {
      padding: 4px 10px;
      border-radius: 6px;
      border: 1px solid rgba(255, 255, 255, 0.7);
      background: var(--teal-input);
      color: #ffffff;
      font-size: 12px;
      font-weight: 700;
      cursor: pointer;
    }
    .preset-btn.active, .preset-btn:hover {
      background: var(--crimson);
      border-color: #ffffff;
    }
    .locked-banner {
      background: var(--teal-console);
      border: 1.5px solid #ffffff;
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
      background: var(--teal-input);
      border: 1px solid rgba(255, 255, 255, 0.5);
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 13px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .diff-old { color: #ffd4d8; text-decoration: line-through; }
    .diff-new { color: #d8ffea; font-weight: 700; }

    .beat-list {
      display: flex;
      flex-direction: column;
      gap: 8px;
      max-height: 360px;
      overflow-y: auto;
    }
    .beat-row {
      background: var(--teal-input);
      border: 1px solid rgba(255, 255, 255, 0.45);
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      cursor: pointer;
    }
    .beat-row.selected {
      background: var(--teal-console);
      border: 2px solid #ffffff;
    }

    .cat-flip {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 6px;
    }
    .cat-flip.triple {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
    .cat-btn {
      background: var(--teal-input);
      color: #ffffff;
      border: 1.5px solid rgba(255, 255, 255, 0.7);
      border-radius: 7px;
      padding: 9px 10px;
      font-size: 13px;
      font-weight: 800;
      letter-spacing: 0.5px;
      text-transform: uppercase;
      cursor: pointer;
      transition: background 0.12s ease, box-shadow 0.12s ease;
    }
    .cat-btn:hover { background: var(--teal-console); }
    .cat-btn.active {
      background: var(--crimson);
      border-color: #ffffff;
      box-shadow: 0 0 0 1.5px #ffffff inset;
    }
    .module-spec-box {
      background: var(--teal-console);
      border: 1.5px solid rgba(255, 255, 255, 0.7);
      border-radius: 8px;
      padding: 12px 14px;
      font-size: 12.5px;
      line-height: 1.5;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .module-spec-box strong { text-transform: uppercase; letter-spacing: 0.3px; }

    @media (max-width: 980px) {
      .shell { grid-template-columns: 1fr; }
      .hero-titles strong { font-size: 40px; }
      .grid-2, .grid-3, .grid-4 { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>
  <div class="shell">
    <!-- LEFT SIDEBAR -->
    <aside class="sidebar">
      <div class="brand-card">
        <img src="/brand/logo.png" alt="Tomey General Company, LLC" />
      </div>

      <nav class="nav-list">
        <button class="nav-btn active" data-tab="clearance" onclick="switchTab('clearance')">Clearance Gate</button>
        <button class="nav-btn" data-tab="books" onclick="switchTab('books')">Book Pipeline</button>
        <button class="nav-btn" data-tab="ledger" onclick="switchTab('ledger')">Rolling Ledger</button>
        <button class="nav-btn" data-tab="controller" onclick="switchTab('controller')">Controller &amp; Voice</button>
        <button class="nav-btn" data-tab="receipts" onclick="switchTab('receipts')">Receipts &amp; Audit</button>
      </nav>

      <div class="status-card">
        <div class="status-title">
          <span id="sysDot" class="dot"></span>
          <span>System Status</span>
        </div>
        <div id="clearanceBadge" class="clearance-pill pending">CLEARANCE: NOT RUN</div>
        <div id="sysSummary" class="status-kv">Connecting to local Qwen controller...</div>
        <div class="row">
          <button id="btnKillSwitch" class="btn danger small" style="flex:1" onclick="togglePause()">Kill Switch (Pause)</button>
          <button class="btn secondary small" onclick="refreshAll()">Refresh</button>
        </div>
      </div>
    </aside>

    <!-- MAIN WORKSPACE -->
    <main class="workspace">
      <header class="hero-header">
        <div class="hero-left">
          <div class="separator"></div>
          <div class="hero-titles">
            <strong>BOOK STUDIO</strong>
            <span>Tomey General Company, LLC &middot; Local Qwen Controller Workspace</span>
          </div>
        </div>
        <div class="seal-box">
          <img src="/brand/seal.png" alt="Official Seal of Quality — Tomey General Company, LLC" />
        </div>
      </header>

      <div id="liveBanner" class="live-banner">
        <span id="liveBannerText">Qwen generating...</span>
        <span id="liveBannerStats">0 words &middot; 0.0s</span>
      </div>

      <div id="toast" class="toast"></div>

      <!-- TAB 1: 500-1000 WORD RANDOM-TOPIC CLEARANCE GATE -->
      <section id="tab-clearance" class="tab-pane active">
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
                  <a id="btnExportMd" class="btn secondary small" target="_blank" href="#">Export .md</a>
                  <a id="btnExportHtml" class="btn secondary small" target="_blank" href="#">Export .html</a>
                </div>
              </div>
              <div id="activeBookMeta" class="status-kv"></div>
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
    </main>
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
    `<div><strong>Autopilot:</strong> ${escapeHtml(ap.status || "idle")} ${ap.running ? "(RUNNING)" : ""} ${ap.error ? " — " + escapeHtml(ap.error) : ""}</div>`;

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
  await Promise.all([loadStatus(), loadConfigForm(), loadBooks(), loadReceipts()]);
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

"""Built-in Zero-CLI Qwen Book Studio Web UI (Served Directly at /studio)."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

STUDIO_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Qwen Book Studio — WALT Controller Architecture</title>
<style>
  :root {
    --bg: #081214;
    --panel: #0e1d21;
    --panel2: #12262c;
    --border: #1e3b42;
    --teal: #2dd4bf;
    --teal-dark: #14b8a6;
    --text: #e6f4f1;
    --muted: #8cb2ad;
    --danger: #f87171;
    --ok: #34d399;
    --warn: #fbbf24;
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: system-ui, -apple-system, Segoe UI, sans-serif; background: var(--bg); color: var(--text); }
  header {
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
    padding: 14px 20px; background: var(--panel); border-bottom: 1px solid var(--border);
    position: sticky; top: 0; z-index: 20;
  }
  h1 { margin: 0; font-size: 18px; color: var(--teal); letter-spacing: 0.3px; }
  h2 { margin: 0 0 10px 0; font-size: 14px; color: var(--teal); text-transform: uppercase; letter-spacing: 0.6px; }
  main { display: grid; grid-template-columns: 370px 1fr; gap: 16px; padding: 16px; max-width: 1580px; margin: 0 auto; }
  @media (max-width: 980px) { main { grid-template-columns: 1fr; } }
  .card { background: var(--panel); border: 1px solid var(--border); border-radius: 10px; padding: 14px; margin-bottom: 14px; }
  label { display: block; font-size: 12px; color: var(--muted); margin: 8px 0 4px; }
  input, select, textarea {
    width: 100%; background: var(--bg); color: var(--text); border: 1px solid var(--border);
    border-radius: 6px; padding: 7px 9px; font-size: 13px; font-family: inherit;
  }
  textarea { min-height: 68px; resize: vertical; }
  button {
    background: var(--teal-dark); color: #041312; border: none; border-radius: 6px;
    padding: 7px 12px; font-weight: 600; font-size: 12.5px; cursor: pointer;
  }
  button:hover { background: var(--teal); }
  button.secondary { background: var(--panel2); color: var(--text); border: 1px solid var(--border); }
  button.danger { background: #7f1d1d; color: #fecaca; border: 1px solid #ef4444; }
  button.ok { background: #065f46; color: #d1fae5; border: 1px solid #10b981; }
  .row { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
  .grid2 { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .check { display: flex; align-items: center; gap: 8px; font-size: 12.5px; margin: 5px 0; cursor: pointer; }
  .check input { width: auto; }
  .badge { display: inline-block; padding: 3px 8px; border-radius: 5px; font-size: 11px; font-family: monospace; background: var(--panel2); border: 1px solid var(--border); }
  .badge.ok { border-color: var(--ok); color: var(--ok); }
  .badge.warn { border-color: var(--warn); color: var(--warn); }
  .badge.err { border-color: var(--danger); color: var(--danger); }
  .log { background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 10px; font-family: ui-monospace, monospace; font-size: 12px; overflow: auto; white-space: pre-wrap; }
  .prose-box { background: var(--bg); border: 1px solid var(--border); border-radius: 6px; padding: 14px; font-family: Georgia, serif; font-size: 14px; line-height: 1.7; max-height: 320px; overflow: auto; white-space: pre-wrap; }
  table { width: 100%; border-collapse: collapse; font-size: 12px; }
  th, td { text-align: left; padding: 6px 8px; border-bottom: 1px solid var(--border); }
  th { color: var(--muted); font-weight: 600; }
  .gate-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 8px; margin: 10px 0; }
  .gate-box { background: var(--bg); border: 1px solid var(--border); border-radius: 8px; padding: 10px; }
  .gate-box.passed { border-color: var(--ok); }
  .small { font-size: 11.5px; color: var(--muted); }
</style>
</head>
<body>
<header>
  <div>
    <h1>Qwen Book Studio</h1>
    <div class="small">WALT-Style Controller-Owned Context · Pure Local Ollama Qwen · SQLite WAL Receipts · 150–250 Beats · Anti-LLM Style Gate</div>
  </div>
  <div class="row">
    <span id="ollama-badge" class="badge warn">Scanning Ollama…</span>
    <span id="lock-badge" class="badge">Lock: local</span>
    <button class="secondary" onclick="loadStatusAndConfig()">Scan Ollama</button>
    <button id="kill-btn" class="danger" onclick="toggleKillSwitch()">Kill Switch (Pause)</button>
  </div>
</header>

<main>
  <!-- LEFT SIDEBAR: CONTROLLER CONFIG & PROJECTS -->
  <section>
    <div class="card">
      <h2>1. Qwen Controller &amp; Style Gate Config</h2>
      <div class="small" style="margin-bottom:6px">Persisted automatically in SQLite WAL — zero CLI flags needed.</div>
      <label>Local Qwen Model (Ollama)</label>
      <select id="cfg-model"></select>
      <div class="grid2">
        <div><label>Ollama URL</label><input id="cfg-url" value="http://127.0.0.1:11434"></div>
        <div><label>Context Window (num_ctx)</label><input id="cfg-ctx" type="number" min="2048" max="65536" step="1024" value="8192"></div>
      </div>
      <label>Shared OS Ollama Lock Path (blank = default; share with WALT/MAVIS/LOTUS)</label>
      <input id="cfg-lock" placeholder="e.g. ~/.local/share/el-grande/data/ollama-inference.lock">
      <div class="grid2">
        <div><label>Target Beats (150–250)</label><input id="cfg-beats" type="number" min="150" max="250" value="180"></div>
        <div><label>Min Words / Beat (700–1000)</label><input id="cfg-minw" type="number" min="700" max="1000" value="750"></div>
      </div>
      <div class="grid2">
        <div><label>Verbatim Anchor Words</label><input id="cfg-anchor" type="number" min="500" max="3000" step="100" value="1500"></div>
        <div><label>Max Gate Retries</label><input id="cfg-retries" type="number" min="1" max="8" value="3"></div>
      </div>
      <div class="grid2">
        <div><label>Beat Cooldown (sec)</label><input id="cfg-cool" type="number" min="0" max="120" step="0.5" value="1"></div>
        <div><label>Continuity Every N Beats</label><input id="cfg-cont" type="number" min="0" max="100" value="10"></div>
      </div>
      <div class="grid2">
        <div><label>READ Chunk Bytes</label><input id="cfg-chunk" type="number" min="800" max="16000" step="200" value="3200"></div>
        <div><label>Circuit Breaker Fails</label><input id="cfg-cb" type="number" min="1" max="20" value="3"></div>
      </div>
      <label class="check"><input type="checkbox" id="cfg-gates" checked> Enforce Sequential Stage Gates</label>
      <label class="check"><input type="checkbox" id="cfg-approve"> Require Human Sign-Off After Concept / Outline / Beat Plan</label>
      <label class="check"><input type="checkbox" id="cfg-autoleg" checked> Auto-Extract New Ledger Facts After Each Beat</label>
      <label class="check"><input type="checkbox" id="cfg-em" checked> Ban Em Dashes (—, spaced –, --)</label>
      <label class="check"><input type="checkbox" id="cfg-sig" checked> Ban Discipline Signposting</label>
      <label class="check"><input type="checkbox" id="cfg-fill" checked> Ban AI Filler Openers</label>
      <label class="check"><input type="checkbox" id="cfg-bul" checked> Ban Bullet Lists in Narrative Beats</label>
      <label class="check"><input type="checkbox" id="cfg-wrap" checked> Strict NO WRAP-UP on Non-Final Beats</label>
      <label class="check"><input type="checkbox" id="cfg-meta" checked> WALT Qwen3 Meta-Preamble &amp; Tag Guard</label>
      <div class="row" style="margin-top:10px">
        <button onclick="saveConfig()">Save Controller Config</button>
        <span id="cfg-msg" class="small"></span>
      </div>
    </div>

    <div class="card">
      <h2>2. Book Projects</h2>
      <label>Select Book</label>
      <select id="proj-select" onchange="loadProject(this.value)"></select>
      <hr style="border:0;border-top:1px solid var(--border);margin:12px 0">
      <label>New Book Title</label>
      <input id="new-title" placeholder="Title of your book">
      <label>Book Premise / Brief</label>
      <textarea id="new-brief" placeholder="Core thesis, plot arc, or argument (min 10 chars)..."></textarea>
      <label>Style Guide</label>
      <input id="new-style" value="Direct, grounded prose. Zero em dashes. Zero filler openers. No premature wrap-ups.">
      <label>Optional Research / Source Notes (for chunked READ stage)</label>
      <textarea id="new-source" placeholder="Paste raw notes, research, or transcripts here; the READ stage slices into ~3,200-byte chunks and extracts verbatim-quoted facts..."></textarea>
      <div class="row" style="margin-top:10px">
        <button onclick="createBook()">Create Book Project</button>
        <span id="proj-msg" class="small"></span>
      </div>
    </div>
  </section>

  <!-- RIGHT MAIN PANEL -->
  <section>
    <div class="card">
      <div class="row" style="justify-content:space-between">
        <div>
          <h2 id="book-header" style="margin-bottom:2px">3. Stage Gates &amp; Unattended Autopilot</h2>
          <div id="book-sub" class="small">Select or create a book project to begin.</div>
        </div>
        <div class="row">
          <span id="auto-badge" class="badge">Autopilot: idle</span>
          <button class="ok" onclick="startAutopilot()">Start Overnight Autopilot</button>
          <button class="secondary" onclick="stopAutopilot()">Stop Autopilot</button>
          <button class="secondary" onclick="runContinuity()">Run Continuity Audit</button>
          <button class="secondary" onclick="exportBook('md')">Export .md</button>
          <button class="secondary" onclick="exportBook('html')">Export .html</button>
        </div>
      </div>

      <div class="gate-grid" id="gate-grid"></div>
      <div id="stage-msg" class="small" style="margin-top:6px"></div>

      <div style="margin-top:12px;border-top:1px solid var(--border);padding-top:10px">
        <div class="row" style="justify-content:space-between">
          <span class="small"><strong>Chunked READ Stage Source Buffer</strong> — editing source/brief revokes stale downstream gates automatically.</span>
          <span id="read-progress" class="badge">0 / 0 bytes</span>
        </div>
        <textarea id="src-box" style="margin-top:6px;min-height:60px" placeholder="Paste or update source research text for this book..."></textarea>
        <div class="row" style="margin-top:6px">
          <button class="secondary" onclick="saveSourceText()">Save Source (Updates Digest)</button>
          <button onclick="runReadStage()">Run Chunked READ Stage</button>
        </div>
      </div>
    </div>

    <div class="card">
      <h2>4. Beat-Level Chunks (150–250), Gated Edit &amp; ~1,500-Word Verbatim Prose Anchor</h2>
      <div class="row" style="justify-content:space-between;margin-bottom:8px">
        <div id="anchor-meta" class="small">Verbatim Prose Anchor: 0 words</div>
        <div class="row">
          <button onclick="draftNextBeat(1)">Draft Next 1 Beat</button>
          <button class="secondary" onclick="draftNextBeat(3)">Draft Next 3 Beats</button>
        </div>
      </div>
      <div id="anchor-box" class="log" style="max-height:110px;margin-bottom:10px">No committed beats yet. Once Beat #1 passes the REVIEW Style Gate, the last ~1,500 words of actual verbatim prose appear here.</div>
      <div id="beats-msg" class="small" style="margin-bottom:8px"></div>
      <div style="overflow-x:auto;max-height:280px">
        <table>
          <thead><tr><th>#</th><th>Ch</th><th>Beat Title &amp; Objective</th><th>Status</th><th>Words</th><th>Tries</th><th>Actions</th></tr></thead>
          <tbody id="beats-body"></tbody>
        </table>
      </div>
      <div id="reader-wrap" style="margin-top:12px;display:none">
        <div class="row" style="justify-content:space-between;margin-bottom:6px">
          <strong id="reader-title" style="font-size:13px"></strong>
          <button class="secondary" onclick="editActiveBeat()">Run Gated EDIT Polish on Beat</button>
        </div>
        <div id="reader-prose" class="prose-box"></div>
      </div>
    </div>

    <div class="grid2">
      <div class="card">
        <h2>5. Rolling SQLite State Ledger (Locked Canon)</h2>
        <div class="grid2">
          <select id="led-cat">
            <option value="definition">definition</option>
            <option value="timeline">timeline</option>
            <option value="argument_dependency">argument_dependency</option>
            <option value="terminology">terminology</option>
            <option value="character">character</option>
            <option value="source_fact">source_fact</option>
          </select>
          <input id="led-key" placeholder="Locked Term / Fact Key">
        </div>
        <input id="led-val" style="margin-top:6px" placeholder="Canonical definition, timeline fact, or dependency...">
        <div class="grid2" style="margin-top:6px">
          <input id="led-dep" placeholder="Depends on (optional)">
          <button onclick="addLedger()">Lock Into SQLite Ledger</button>
        </div>
        <div id="ledger-list" class="log" style="max-height:220px;margin-top:8px">No ledger entries yet.</div>
      </div>

      <div class="card">
        <h2>6. Cryptographic Gate Receipts (qwen_controller_events)</h2>
        <div class="small" style="margin-bottom:6px">Immutable SHA-256 input/output receipts for every READ, WRITE, REVIEW, EDIT &amp; CONTINUITY gate.</div>
        <div id="events-list" class="log" style="max-height:290px">No gate receipts yet.</div>
      </div>
    </div>

    <div class="card">
      <h2>7. Quick 500-Word Topic Smoke Test (Local Qwen + Style Gate)</h2>
      <div class="row">
        <div style="flex:3"><label>Topic (leave blank for random)</label><input id="qt-topic" placeholder="Click Pick Random Topic or type any subject..."></div>
        <div style="flex:1"><label>Min Words</label><input id="qt-words" type="number" min="200" max="1200" value="500"></div>
      </div>
      <div class="row" style="margin-top:8px">
        <button class="secondary" onclick="pickRandomTopic()">Pick Random Topic</button>
        <button onclick="runQuickTest()">Run 500-Word Qwen Test</button>
      </div>
      <div id="qt-status" class="small" style="margin-top:6px"></div>
      <div id="qt-out" class="prose-box" style="margin-top:6px;max-height:220px">Run a quick 500-word test anytime to verify local Qwen + WALT controller + Anti-LLM Style Gate end-to-end.</div>
    </div>
  </section>
</main>

<script>
let activeProjectId = null;
let activeBeatIdx = null;
let controllerPaused = false;
let activeBeats = [];
let pollTimer = null;

async function api(url, opts={}) {
  const r = await fetch(url, { headers:{'Content-Type':'application/json'}, ...opts });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.detail || d.message || d.error || ('HTTP ' + r.status));
  return d;
}

function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}

async function loadStatusAndConfig() {
  const [st, mod] = await Promise.all([
    api('/api/v1/controller/status'),
    api('/api/v1/controller/models').catch(() => ({ ollama_reachable:false, allowed_models:['qwen3:8b'] })),
  ]);
  controllerPaused = !!st.paused;
  const kb = document.getElementById('kill-btn');
  kb.textContent = controllerPaused ? 'Resume Qwen Controller' : 'Kill Switch (Pause)';
  kb.className = controllerPaused ? 'ok' : 'danger';

  const ob = document.getElementById('ollama-badge');
  ob.textContent = mod.ollama_reachable ? `Ollama Ready · ${st.default_model}` : `Ollama Offline (${st.ollama_url})`;
  ob.className = 'badge ' + (mod.ollama_reachable ? 'ok' : 'warn');
  document.getElementById('lock-badge').textContent = 'Lock: ' + (st.ollama_lock_path || 'default').split('/').pop();

  const sel = document.getElementById('cfg-model');
  const models = mod.allowed_models || ['qwen3:8b'];
  sel.innerHTML = models.map(m => `<option value="${esc(m)}">${esc(m)}</option>`).join('');
  const c = st.config || {};
  sel.value = c.default_model || 'qwen3:8b';
  document.getElementById('cfg-url').value = c.ollama_url || 'http://127.0.0.1:11434';
  document.getElementById('cfg-ctx').value = c.num_ctx || 8192;
  document.getElementById('cfg-lock').value = c.ollama_lock_path || '';
  document.getElementById('cfg-beats').value = c.target_beats || 180;
  document.getElementById('cfg-minw').value = c.min_words || 750;
  document.getElementById('cfg-anchor').value = c.prose_anchor_words || 1500;
  document.getElementById('cfg-retries').value = c.max_beat_retries || 3;
  document.getElementById('cfg-cool').value = c.beat_cooldown_s ?? 1;
  document.getElementById('cfg-cont').value = c.continuity_every_n_beats ?? 10;
  document.getElementById('cfg-chunk').value = c.read_chunk_bytes || 3200;
  document.getElementById('cfg-cb').value = c.max_consecutive_failures || 3;
  document.getElementById('cfg-gates').checked = c.enforce_stage_gates !== false;
  document.getElementById('cfg-approve').checked = !!c.require_stage_approval;
  document.getElementById('cfg-autoleg').checked = c.auto_extract_ledger !== false;
  document.getElementById('cfg-em').checked = c.ban_em_dashes !== false;
  document.getElementById('cfg-sig').checked = c.ban_discipline_signposting !== false;
  document.getElementById('cfg-fill').checked = c.ban_filler_openers !== false;
  document.getElementById('cfg-bul').checked = c.ban_narrative_bullets !== false;
  document.getElementById('cfg-wrap').checked = c.ban_nonfinal_wrapup !== false;
  document.getElementById('cfg-meta').checked = c.ban_meta_preamble !== false;
}

async function saveConfig() {
  const msg = document.getElementById('cfg-msg');
  try {
    await api('/api/v1/controller/config', {
      method: 'POST',
      body: JSON.stringify({
        default_model: document.getElementById('cfg-model').value,
        ollama_url: document.getElementById('cfg-url').value.trim(),
        num_ctx: Number(document.getElementById('cfg-ctx').value || 8192),
        ollama_lock_path: document.getElementById('cfg-lock').value.trim(),
        target_beats: Number(document.getElementById('cfg-beats').value || 180),
        min_words: Number(document.getElementById('cfg-minw').value || 750),
        prose_anchor_words: Number(document.getElementById('cfg-anchor').value || 1500),
        max_beat_retries: Number(document.getElementById('cfg-retries').value || 3),
        beat_cooldown_s: Number(document.getElementById('cfg-cool').value || 0),
        continuity_every_n_beats: Number(document.getElementById('cfg-cont').value || 0),
        read_chunk_bytes: Number(document.getElementById('cfg-chunk').value || 3200),
        max_consecutive_failures: Number(document.getElementById('cfg-cb').value || 3),
        enforce_stage_gates: document.getElementById('cfg-gates').checked,
        require_stage_approval: document.getElementById('cfg-approve').checked,
        auto_extract_ledger: document.getElementById('cfg-autoleg').checked,
        ban_em_dashes: document.getElementById('cfg-em').checked,
        ban_discipline_signposting: document.getElementById('cfg-sig').checked,
        ban_filler_openers: document.getElementById('cfg-fill').checked,
        ban_narrative_bullets: document.getElementById('cfg-bul').checked,
        ban_nonfinal_wrapup: document.getElementById('cfg-wrap').checked,
        ban_meta_preamble: document.getElementById('cfg-meta').checked,
      }),
    });
    msg.textContent = 'Saved to SQLite WAL.';
    await loadStatusAndConfig();
  } catch (e) {
    msg.textContent = 'Error: ' + e.message;
  }
}

async function toggleKillSwitch() {
  await api(controllerPaused ? '/api/v1/controller/resume' : '/api/v1/controller/pause', { method:'POST' });
  await loadStatusAndConfig();
  if (activeProjectId) await loadProject(activeProjectId);
}

async function loadProjects() {
  const d = await api('/api/v1/books');
  const sel = document.getElementById('proj-select');
  const list = d.projects || [];
  sel.innerHTML = list.length
    ? list.map(p => `<option value="${esc(p.id)}">${esc(p.title)} (${p.beats_committed||0}/${p.beats_total||p.target_beats} beats · ${p.total_words||0}w)</option>`).join('')
    : '<option value="">-- No projects yet --</option>';
  if (activeProjectId && list.some(p => p.id === activeProjectId)) {
    sel.value = activeProjectId;
  } else if (list.length) {
    activeProjectId = list[0].id;
    sel.value = activeProjectId;
  }
  if (activeProjectId) await loadProject(activeProjectId);
}

async function createBook() {
  const msg = document.getElementById('proj-msg');
  try {
    const r = await api('/api/v1/books', {
      method: 'POST',
      body: JSON.stringify({
        title: document.getElementById('new-title').value.trim(),
        brief: document.getElementById('new-brief').value.trim(),
        style_guide: document.getElementById('new-style').value.trim(),
        source_text: document.getElementById('new-source').value.trim(),
      }),
    });
    activeProjectId = r.project.id;
    document.getElementById('new-title').value = '';
    document.getElementById('new-brief').value = '';
    document.getElementById('new-source').value = '';
    msg.textContent = 'Created!';
    await loadProjects();
  } catch (e) {
    msg.textContent = 'Error: ' + e.message;
  }
}

async function loadProject(pid) {
  if (!pid) return;
  activeProjectId = pid;
  const d = await api(`/api/v1/books/${pid}`);
  const p = d.project;
  activeBeats = d.beats || [];

  document.getElementById('book-header').textContent = `3. ${p.title}`;
  document.getElementById('book-sub').textContent =
    `${p.beats_committed||0}/${p.beats_total||p.target_beats} beats committed · ${(p.total_words||0).toLocaleString()} words · Floor ≥${p.min_words}w · Digest ${String(p.source_digest||'').slice(0,10)}`;

  const ap = d.autopilot || {};
  const ab = document.getElementById('auto-badge');
  ab.textContent = `Autopilot: ${ap.status || 'idle'}` + (ap.error ? ` (${ap.error})` : '');
  ab.className = 'badge ' + (ap.running ? 'ok' : (ap.error ? 'err' : ''));

  if (ap.running && !pollTimer) {
    pollTimer = setInterval(() => activeProjectId && loadProject(activeProjectId), 4000);
  } else if (!ap.running && pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }

  document.getElementById('src-box').value = p.source_text || '';
  document.getElementById('read-progress').textContent = `${p.read_cursor||0} / ${p.source_bytes||0} bytes (${(p.notes||[]).length} quoted facts)`;

  const passed = new Set(p.passed_gates || []);
  const approved = new Set(p.approved_gates || []);
  const stages = [
    { key:'concept', label:'1. CONCEPT', fn:"runStage('concept')", approvable:true },
    { key:'outline', label:'2. OUTLINE', fn:"runStage('outline')", approvable:true },
    { key:'beat_plan', label:`3. BEAT PLAN (${p.target_beats})`, fn:"runStage('beat-plan')", approvable:true },
    { key:'beat_draft', label:'4. BEAT DRAFT', fn:"draftNextBeat(1)", approvable:false },
  ];
  document.getElementById('gate-grid').innerHTML = stages.map(s => {
    const isP = passed.has(s.key);
    const isA = approved.has(s.key);
    return `<div class="gate-box ${isP ? 'passed' : ''}">
      <div style="font-size:11px;font-family:monospace;margin-bottom:6px">${s.label} ${isP ? (isA ? '✓' : '· Awaiting Approval') : '🔒'}</div>
      <div class="row">
        <button onclick="${s.fn}" style="flex:1">${isP ? 'Run Again' : 'Run Gate'}</button>
        ${s.approvable && isP && !isA ? `<button class="ok" onclick="approveStage('${s.key}')">Approve</button>` : ''}
      </div>
    </div>`;
  }).join('');

  document.getElementById('anchor-meta').textContent = `Verbatim Prose Anchor: ${d.prose_anchor_word_count || 0} / ${p.prose_anchor_words} words`;
  document.getElementById('anchor-box').textContent = d.prose_anchor_preview || 'No committed beats yet.';

  document.getElementById('beats-body').innerHTML = activeBeats.length
    ? activeBeats.map(b => `<tr>
        <td>#${b.beat_index}${b.is_final ? ' ★' : ''}</td>
        <td>${b.chapter_number}</td>
        <td><strong>${esc(b.title)}</strong><div class="small">${esc(b.objective).slice(0,110)}</div></td>
        <td><span class="badge ${b.status==='committed'?'ok':b.status==='failed'?'err':''}">${esc(b.status)}</span></td>
        <td>${b.word_count}</td>
        <td>${b.attempts}</td>
        <td class="row">
          <button class="secondary" onclick="viewBeat(${b.beat_index})">Read</button>
          <button onclick="draftBeat(${b.beat_index})">Draft</button>
        </td>
      </tr>`).join('')
    : '<tr><td colspan="7" class="small">Pass Concept → Outline → Beat Plan to generate 150–250 beats.</td></tr>';

  const led = d.ledger || [];
  document.getElementById('ledger-list').innerHTML = led.length
    ? led.map(e => `<div style="margin-bottom:8px;border-bottom:1px solid var(--border);padding-bottom:6px">
        <span class="badge">${esc(e.category)}</span> <strong>${esc(e.entry_key)}</strong> ${e.locked?'🔒':'(auto)'}
        <button class="secondary" style="float:right;padding:2px 6px" onclick="delLedger('${esc(e.id)}')">×</button>
        <div style="margin-top:3px">${esc(e.entry_value)}</div>
        ${e.source_quote ? `<div class="small">Quote: "${esc(e.source_quote)}"</div>` : ''}
      </div>`).join('')
    : 'No locked ledger entries yet.';

  const evs = d.events || [];
  document.getElementById('events-list').innerHTML = evs.length
    ? evs.map(e => `[${esc(e.stage)}#${e.ordinal}] ${esc(e.event)} | in:${String(e.input_digest).slice(0,8)} out:${String(e.output_digest).slice(0,8)}\\n  ${esc(e.detail)}`).join('\\n\\n')
    : 'No gate receipts recorded yet.';

  if (activeBeatIdx) viewBeat(activeBeatIdx);
}

function viewBeat(idx) {
  activeBeatIdx = idx;
  const b = activeBeats.find(x => x.beat_index === idx);
  if (!b) return;
  document.getElementById('reader-wrap').style.display = 'block';
  document.getElementById('reader-title').textContent = `Beat #${b.beat_index} (Ch.${b.chapter_number}): ${b.title} — ${b.word_count} words (${b.status})`;
  document.getElementById('reader-prose').textContent = b.prose || b.pending_prose || '(Not drafted yet.)';
}

async function saveSourceText() {
  if (!activeProjectId) return;
  const msg = document.getElementById('stage-msg');
  try {
    await api(`/api/v1/books/${activeProjectId}/source`, {
      method: 'POST',
      body: JSON.stringify({ source_text: document.getElementById('src-box').value }),
    });
    msg.textContent = 'Source updated. If content changed, stale gates were revoked automatically.';
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Error: ' + e.message; }
}

async function runReadStage() {
  if (!activeProjectId) return;
  const msg = document.getElementById('stage-msg');
  msg.textContent = 'Running chunked READ stage (~3,200-byte chunks with verbatim quote verification)…';
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/stage/read`, { method:'POST', body:'{}' });
    msg.textContent = `READ processed ${r.chunks_processed} chunk(s), locked ${r.facts_added} verbatim-quoted fact(s).`;
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Blocked/Error: ' + e.message; }
}

async function runStage(stage) {
  if (!activeProjectId) return;
  const msg = document.getElementById('stage-msg');
  msg.textContent = `Running stage gate "${stage}" via local Qwen…`;
  try {
    await api(`/api/v1/books/${activeProjectId}/stage/${stage}`, { method:'POST', body:'{}' });
    msg.textContent = `Stage "${stage}" PASSED and recorded SHA-256 receipt.`;
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Gate Blocked: ' + e.message; }
}

async function approveStage(stage) {
  if (!activeProjectId) return;
  await api(`/api/v1/books/${activeProjectId}/stage/${stage}/approve`, { method:'POST' });
  await loadProject(activeProjectId);
}

async function draftBeat(idx) {
  if (!activeProjectId) return;
  const msg = document.getElementById('beats-msg');
  msg.textContent = `Drafting Beat #${idx} (WRITE → pending_prose → REVIEW Anti-LLM Style Gate → COMMIT)…`;
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/beats/${idx}/draft`, { method:'POST', body:'{}' });
    msg.textContent = r.committed
      ? `Beat #${idx} PASSED REVIEW (${r.word_count}w in ${r.attempts} try/tries) and committed!`
      : `Beat #${idx} REJECTED: ${r.error}`;
    activeBeatIdx = idx;
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Blocked: ' + e.message; }
}

async function draftNextBeat(count) {
  if (!activeProjectId) return;
  const msg = document.getElementById('beats-msg');
  msg.textContent = `Drafting next ${count} beat(s) through WALT controller + Anti-LLM Style Gate…`;
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/beats/draft-next`, { method:'POST', body: JSON.stringify({ count }) });
    const done = (r.drafted || []).filter(x => x.committed).length;
    msg.textContent = `Committed ${done} of ${(r.drafted||[]).length} beat(s).`;
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Blocked: ' + e.message; }
}

async function editActiveBeat() {
  if (!activeProjectId || !activeBeatIdx) return;
  const msg = document.getElementById('beats-msg');
  msg.textContent = `Running gated EDIT pass on Beat #${activeBeatIdx}…`;
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/beats/${activeBeatIdx}/edit`, { method:'POST', body:'{}' });
    msg.textContent = r.committed ? `Beat #${activeBeatIdx} edit PASSED Style Gate (${r.word_count}w)!` : r.error;
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Edit Blocked: ' + e.message; }
}

async function runContinuity() {
  if (!activeProjectId) return;
  const msg = document.getElementById('stage-msg');
  msg.textContent = 'Running CONTINUITY audit against Locked Rolling State Ledger…';
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/continuity`, { method:'POST', body:'{}' });
    msg.textContent = r.passed ? `Continuity PASSED (${r.audited_beats} beats audited).` : `Continuity flagged conflicts — check Gate Receipts!`;
    await loadProject(activeProjectId);
  } catch (e) { msg.textContent = 'Continuity Blocked: ' + e.message; }
}

async function startAutopilot() {
  if (!activeProjectId) return;
  try {
    await api(`/api/v1/books/${activeProjectId}/autopilot/start`, { method:'POST', body:'{}' });
    await loadProject(activeProjectId);
  } catch (e) { document.getElementById('stage-msg').textContent = 'Autopilot Blocked: ' + e.message; }
}

async function stopAutopilot() {
  if (!activeProjectId) return;
  await api(`/api/v1/books/${activeProjectId}/autopilot/stop`, { method:'POST' });
  await loadProject(activeProjectId);
}

async function addLedger() {
  if (!activeProjectId) return;
  await api(`/api/v1/books/${activeProjectId}/ledger`, {
    method: 'POST',
    body: JSON.stringify({
      category: document.getElementById('led-cat').value,
      entry_key: document.getElementById('led-key').value.trim(),
      entry_value: document.getElementById('led-val').value.trim(),
      depends_on: document.getElementById('led-dep').value.trim(),
      locked: true,
    }),
  });
  document.getElementById('led-key').value = '';
  document.getElementById('led-val').value = '';
  document.getElementById('led-dep').value = '';
  await loadProject(activeProjectId);
}

async function delLedger(eid) {
  if (!activeProjectId) return;
  await api(`/api/v1/books/${activeProjectId}/ledger/${eid}`, { method:'DELETE' });
  await loadProject(activeProjectId);
}

function exportBook(fmt) {
  if (!activeProjectId) return;
  window.open(fmt === 'html' ? `/api/v1/books/${activeProjectId}/export.html` : `/api/v1/books/${activeProjectId}/export`, '_blank');
}

const QT_TOPICS = [
  "How winter icebreakers keep Great Lakes shipping lanes open through February",
  "How nineteenth-century Fresnel lenses kept lighthouse beams visible through coastal fog",
  "The craft of building dry-stone farm walls that stand for a century without mortar",
  "How small-town grain elevators shaped branch railroads across the upper Midwest",
  "Why split white-cedar roof shingles outlast pine in wet northern lakeshore climates",
  "How hand-forged cast-iron skillets build a polymer patina over decades of heat",
  "How logging river drives moved white pine down Michigan rivers during the spring thaw"
];
function pickRandomTopic() {
  document.getElementById('qt-topic').value = QT_TOPICS[Math.floor(Math.random() * QT_TOPICS.length)];
}
async function runQuickTest() {
  const st = document.getElementById('qt-status');
  const out = document.getElementById('qt-out');
  const topic = document.getElementById('qt-topic').value.trim();
  const minWords = Number(document.getElementById('qt-words').value || 500);
  st.textContent = `Running local Qwen smoke test (min ${minWords} words + Anti-LLM Style Gate)...`;
  try {
    const r = await api('/api/v1/controller/quick-test', {
      method: 'POST',
      body: JSON.stringify({ topic: topic || null, min_words: minWords }),
    });
    if (r.topic) document.getElementById('qt-topic').value = r.topic;
    st.textContent = r.passed
      ? `PASSED Style Gate — ${r.word_count} words in ${r.attempts} attempt(s) via ${r.model}`
      : `REJECTED after ${r.attempts} attempt(s): ${r.error || 'Style Gate violation'}`;
    out.textContent = r.prose || '(empty response)';
  } catch (e) {
    st.textContent = 'Blocked/Error: ' + e.message;
  }
}

loadStatusAndConfig().then(loadProjects);
</script>
</body>
</html>"""


@router.get("/studio", response_class=HTMLResponse)
async def qwen_book_studio_page() -> HTMLResponse:
    return HTMLResponse(STUDIO_HTML)

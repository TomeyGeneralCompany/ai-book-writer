"""Built-in Zero-CLI Web UI for Local Qwen Book Studio & Deterministic Controller.

Served directly from FastAPI at /studio so the user can configure Qwen, inspect
Stage Gates, manage the Rolling State Ledger, plan 150-250 beats, and run gated
beat drafting right in the browser with zero terminal commands.
"""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

router = APIRouter()

STUDIO_HTML = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>Qwen Book Studio — Stage-Gated Deterministic Controller</title>
<style>
  :root { --bg:#071316; --card:#0d1f24; --border:#193942; --teal:#00beb6; --text:#e8f4f5; --muted:#92b4bc; --ok:#38d39f; --bad:#ff6b7a; --warn:#f4b942; }
  * { box-sizing:border-box; }
  body { margin:0; font-family:system-ui,-apple-system,Segoe UI,Roboto,sans-serif; background:var(--bg); color:var(--text); }
  header { padding:16px 24px; border-bottom:1px solid var(--border); display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; background:#09191d; }
  header h1 { margin:0; font-size:20px; letter-spacing:.2px; }
  .badge { display:inline-block; padding:4px 10px; border-radius:6px; font-size:12px; font-weight:700; background:#143138; color:var(--teal); }
  .badge.ok { background:#0e3a2d; color:var(--ok); }
  .badge.bad { background:#3d151b; color:var(--bad); }
  .badge.warn { background:#3b2d0f; color:var(--warn); }
  main { max-width:1380px; margin:0 auto; padding:20px; display:grid; grid-template-columns:380px 1fr; gap:18px; }
  @media (max-width:980px){ main { grid-template-columns:1fr; } }
  .card { background:var(--card); border:1px solid var(--border); border-radius:10px; padding:16px; margin-bottom:16px; }
  h2 { margin:0 0 10px; font-size:15px; color:var(--teal); text-transform:uppercase; letter-spacing:.6px; }
  label { display:block; font-size:12px; color:var(--muted); margin:8px 0 4px; }
  input, select, textarea { width:100%; padding:8px 10px; border-radius:6px; border:1px solid var(--border); background:#08161a; color:var(--text); font-size:13px; }
  textarea { min-height:76px; resize:vertical; }
  .grid2 { display:grid; grid-template-columns:1fr 1fr; gap:8px; }
  .chk { display:flex; align-items:center; gap:8px; font-size:13px; color:var(--text); margin:6px 0; }
  .chk input { width:auto; }
  button { background:var(--teal); color:#041517; border:none; border-radius:6px; padding:8px 13px; font-weight:700; font-size:13px; cursor:pointer; }
  button.sec { background:#183a44; color:var(--text); }
  button.danger { background:#c93345; color:#fff; }
  button:disabled { opacity:.5; cursor:not-allowed; }
  .row { display:flex; gap:8px; flex-wrap:wrap; align-items:center; }
  .gates { display:flex; gap:8px; flex-wrap:wrap; margin:10px 0; }
  .gate { padding:6px 10px; border-radius:6px; font-size:12px; font-weight:700; border:1px solid var(--border); background:#08161a; color:var(--muted); }
  .gate.passed { border-color:var(--ok); color:var(--ok); background:#0c2d23; }
  table { width:100%; border-collapse:collapse; font-size:12px; }
  th, td { text-align:left; padding:7px 8px; border-bottom:1px solid var(--border); vertical-align:top; }
  th { color:var(--muted); font-weight:600; }
  .log { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; background:#061013; padding:10px; border-radius:6px; border:1px solid var(--border); max-height:220px; overflow:auto; white-space:pre-wrap; }
  .msg { font-size:12px; color:var(--teal); margin-top:8px; min-height:16px; }
</style>
</head>
<body>
<header>
  <div>
    <h1>Qwen Book Studio · Deterministic Stage-Gated Controller</h1>
    <div style="font-size:12px;color:var(--muted);margin-top:4px">100% Local Qwen (Ollama) · 150-250 Beat Chunking · SQLite Rolling Ledger · 1,500-Word Prose Anchor · Anti-LLM Style Gate</div>
  </div>
  <div class="row">
    <span id="ollama-badge" class="badge">Checking Ollama…</span>
    <span id="pause-badge" class="badge ok">CONTROLLER ACTIVE</span>
    <button id="btn-kill" class="danger" onclick="togglePause()">Pause Controller</button>
  </div>
</header>

<main>
  <!-- LEFT COLUMN: CONTROLLER CONFIGURATION (LOADED BY DEFAULT, SAVED TO SQLITE) -->
  <section>
    <div class="card">
      <h2>1. Qwen Controller &amp; Gate Config</h2>
      <label>Local Qwen Model (auto-discovered from Ollama)</label>
      <div class="row">
        <select id="cfg-model" style="flex:1"></select>
        <button class="sec" onclick="refreshModels()">Scan</button>
      </div>
      <label>Local Ollama URL</label>
      <input id="cfg-url" value="http://127.0.0.1:11434" />

      <div class="grid2">
        <div><label>Target Beats (150-250)</label><input id="cfg-beats" type="number" min="150" max="250" value="180" /></div>
        <div><label>Min Words / Beat (700-1000)</label><input id="cfg-minwords" type="number" min="700" max="1000" value="750" /></div>
        <div><label>Target Words / Beat</label><input id="cfg-targetwords" type="number" min="700" max="1000" value="850" /></div>
        <div><label>Prose Anchor Words</label><input id="cfg-anchor" type="number" min="500" max="3000" value="1500" /></div>
        <div><label>Auto-Regen Retries</label><input id="cfg-retries" type="number" min="1" max="8" value="3" /></div>
        <div><label>Max Concurrent Calls</label><input id="cfg-conc" type="number" min="1" max="4" value="1" /></div>
        <div><label>Max RPM</label><input id="cfg-rpm" type="number" min="1" max="120" value="20" /></div>
        <div><label>Max Session Steps</label><input id="cfg-steps" type="number" min="10" max="1000" value="350" /></div>
      </div>

      <label style="margin-top:12px">Deterministic Gates &amp; Anti-LLM Style Linter</label>
      <label class="chk"><input type="checkbox" id="cfg-stage-gates" checked /> Enforce Sequential Stage Gates (Concept → Outline → Beat Plan → Draft)</label>
      <label class="chk"><input type="checkbox" id="cfg-emdash" checked /> Ban Em Dashes (— / --)</label>
      <label class="chk"><input type="checkbox" id="cfg-signpost" checked /> Ban Discipline Signposting</label>
      <label class="chk"><input type="checkbox" id="cfg-filler" checked /> Ban Filler Openers ("In today's", "Delving into", etc.)</label>
      <label class="chk"><input type="checkbox" id="cfg-bullets" checked /> Ban Bullet Crutches in Narrative Beats</label>
      <label class="chk"><input type="checkbox" id="cfg-wrapup" checked /> Strict No Wrap-Up / Recap Ending on Non-Final Beats</label>
      <label class="chk"><input type="checkbox" id="cfg-think" checked /> Strip Qwen3 &lt;think&gt; Tags Automatically</label>

      <div class="row" style="margin-top:12px">
        <button onclick="saveConfig()">Save Controller Config</button>
      </div>
      <div id="cfg-msg" class="msg"></div>
    </div>

    <div class="card">
      <h2>Controller Audit Trail</h2>
      <div id="audit-log" class="log">Loading controller audit log…</div>
    </div>
  </section>

  <!-- RIGHT COLUMN: BOOK PROJECT, STAGE GATES, ROLLING LEDGER & BEAT STUDIO -->
  <section>
    <div class="card">
      <h2>2. Book Project &amp; Stage-Gate Pipeline</h2>
      <div class="row" style="margin-bottom:10px">
        <select id="proj-select" style="flex:1" onchange="loadProject(this.value)"></select>
        <button class="sec" onclick="toggleNewProject()">+ New Book</button>
        <button class="sec" onclick="exportBook()">Export Markdown</button>
      </div>

      <div id="new-proj-box" style="display:none;border:1px solid var(--border);padding:12px;border-radius:8px;margin-bottom:12px;background:#08161a">
        <div class="grid2">
          <div><label>Book Title</label><input id="np-title" placeholder="e.g. Iron Timber" /></div>
          <div><label>Genre</label><input id="np-genre" placeholder="e.g. Economic History / Thriller" /></div>
        </div>
        <label>Book Brief</label>
        <textarea id="np-brief" placeholder="Core premise, thesis, characters, arc, and scope..."></textarea>
        <label>Style Guide</label>
        <input id="np-style" placeholder="Direct, concrete, grounded prose. No academic jargon." />
        <div class="row" style="margin-top:10px">
          <button onclick="createProject()">Create Book Project</button>
        </div>
      </div>

      <div id="stage-bar" class="gates"></div>
      <div class="row">
        <button onclick="runStage('concept')">1. Run Concept Gate</button>
        <button onclick="runStage('outline')">2. Run Outline Gate</button>
        <button onclick="runStage('beat-plan')">3. Generate 150-250 Beat Plan</button>
        <button onclick="draftNext(1)">4. Draft Next Beat (Style-Gated)</button>
      </div>
      <div id="stage-msg" class="msg"></div>
    </div>

    <div class="card">
      <h2>3. Rolling State Ledger (SQLite Locked Continuity)</h2>
      <div class="grid2">
        <div>
          <label>Category</label>
          <select id="led-cat">
            <option value="definition">Definition</option>
            <option value="timeline">Timeline</option>
            <option value="argument_dependency">Argument Dependency</option>
            <option value="terminology">Terminology</option>
            <option value="character">Character</option>
          </select>
        </div>
        <div><label>Key / Term</label><input id="led-key" placeholder="e.g. Subjective Value Principle" /></div>
      </div>
      <label>Locked Value / Rule</label>
      <input id="led-val" placeholder="Exact definition, timestamp, or dependency Qwen must never contradict" />
      <div class="grid2">
        <div><label>Depends On (optional)</label><input id="led-dep" placeholder="Prior beat or term" /></div>
        <div><label>Introduced At Beat #</label><input id="led-beat" type="number" min="0" value="1" /></div>
      </div>
      <div class="row" style="margin-top:10px">
        <button onclick="addLedger()">Lock Into State Ledger</button>
      </div>
      <div style="overflow-x:auto;margin-top:10px">
        <table>
          <thead><tr><th>Category</th><th>Key</th><th>Locked Value</th><th>Depends On</th><th></th></tr></thead>
          <tbody id="ledger-body"></tbody>
        </table>
      </div>
    </div>

    <div class="card">
      <h2>4. Beat-Level Chunks, Anti-LLM Style Gate &amp; ~1,500-Word Prose Anchor</h2>
      <div id="anchor-meta" style="font-size:12px;color:var(--muted);margin-bottom:6px">Prose Anchor: 0 words</div>
      <div id="anchor-box" class="log" style="max-height:110px;margin-bottom:12px">No committed beats yet. Once Beat 1 passes the Anti-LLM Style Gate, the last ~1,500 words of actual preceding prose appear here automatically.</div>
      <div style="overflow-x:auto;max-height:360px">
        <table>
          <thead><tr><th>#</th><th>Ch</th><th>Beat Title &amp; Objective</th><th>Status</th><th>Words</th><th>Retries</th><th>Style Gate</th><th>Action</th></tr></thead>
          <tbody id="beats-body"></tbody>
        </table>
      </div>
    </div>
    <div class="card">
      <h2>5. Quick 500-Word Topic Smoke Test (Local Qwen + Style Gate)</h2>
      <div class="row">
        <div style="flex:3"><label>Topic (leave blank for random)</label><input id="qt-topic" placeholder="Click Random Topic or type any subject..."></div>
        <div style="flex:1"><label>Min Words</label><input id="qt-words" type="number" min="200" max="1200" value="500"></div>
      </div>
      <div class="row" style="margin-top:8px">
        <button class="secondary" onclick="pickRandomTopic()">Pick Random Topic</button>
        <button onclick="runQuickTest()">Run 500-Word Qwen Test</button>
      </div>
      <div id="qt-status" style="font-size:12px;color:var(--muted);margin-top:6px"></div>
      <div id="qt-out" class="log" style="max-height:220px;margin-top:6px;white-space:pre-wrap">Run a quick 500-word test anytime to verify local Qwen + Anti-LLM Style Gate end-to-end.</div>
    </div>
  </section>
</main>

<script>
let activeProjectId = null;
let controllerPaused = false;

async function api(url, opts={}) {
  const r = await fetch(url, { headers:{'Content-Type':'application/json'}, ...opts });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(d.message || d.detail || d.error || ('HTTP ' + r.status));
  return d;
}

async function refreshModels(selected) {
  try {
    const d = await api('/api/v1/controller/models');
    const sel = document.getElementById('cfg-model');
    sel.innerHTML = '';
    const models = d.allowed_models || ['qwen3:4b'];
    const target = selected || d.default_model || 'qwen3:4b';
    for (const m of models) {
      const opt = document.createElement('option');
      opt.value = m;
      const isInstalled = (d.installed_qwen_models || []).includes(m);
      opt.textContent = m + (isInstalled ? ' (installed in Ollama)' : ' (local Qwen)');
      if (m === target) opt.selected = true;
      sel.appendChild(opt);
    }
    const ob = document.getElementById('ollama-badge');
    ob.textContent = d.ollama_reachable
      ? ('Ollama Connected · ' + (d.installed_qwen_models || []).length + ' Qwen model(s)')
      : 'Ollama Offline (start Ollama locally)';
    ob.className = 'badge ' + (d.ollama_reachable ? 'ok' : 'warn');
  } catch (e) {
    document.getElementById('ollama-badge').textContent = 'Ollama Check Error';
  }
}

async function loadStatusAndConfig() {
  const st = await api('/api/v1/controller/status');
  const c = st.config || {};
  document.getElementById('cfg-url').value = c.ollama_url || 'http://127.0.0.1:11434';
  document.getElementById('cfg-beats').value = c.target_beats || 180;
  document.getElementById('cfg-minwords').value = c.min_words || 750;
  document.getElementById('cfg-targetwords').value = c.target_words || 850;
  document.getElementById('cfg-anchor').value = c.prose_anchor_words || 1500;
  document.getElementById('cfg-retries').value = c.max_beat_retries || 3;
  document.getElementById('cfg-conc').value = c.max_concurrent || 1;
  document.getElementById('cfg-rpm').value = c.max_rpm || 20;
  document.getElementById('cfg-steps').value = c.max_steps_per_session || 350;
  document.getElementById('cfg-stage-gates').checked = !!c.enforce_stage_gates;
  document.getElementById('cfg-emdash').checked = !!c.ban_em_dashes;
  document.getElementById('cfg-signpost').checked = !!c.ban_discipline_signposting;
  document.getElementById('cfg-filler').checked = !!c.ban_filler_openers;
  document.getElementById('cfg-bullets').checked = !!c.ban_narrative_bullets;
  document.getElementById('cfg-wrapup').checked = !!c.ban_nonfinal_wrapup;
  document.getElementById('cfg-think').checked = !!c.strip_think_tags;

  controllerPaused = !!st.paused;
  const pb = document.getElementById('pause-badge');
  const kb = document.getElementById('btn-kill');
  pb.textContent = controllerPaused ? 'CONTROLLER PAUSED' : 'CONTROLLER ACTIVE';
  pb.className = 'badge ' + (controllerPaused ? 'bad' : 'ok');
  kb.textContent = controllerPaused ? 'Resume Controller' : 'Pause Controller';

  const audit = (st.recent_audit || []).slice().reverse().map(a =>
    `[${a.ts}] ${a.stage.toUpperCase()} (${a.model}) -> ${a.status}${a.reason ? ' · ' + a.reason : ''}`
  ).join('\n') || 'No controller events recorded yet.';
  document.getElementById('audit-log').textContent = audit;
  await refreshModels(c.default_model);
}

async function saveConfig() {
  const msg = document.getElementById('cfg-msg');
  msg.textContent = 'Saving to SQLite…';
  try {
    await api('/api/v1/controller/config', {
      method:'POST',
      body: JSON.stringify({
        default_model: document.getElementById('cfg-model').value,
        ollama_url: document.getElementById('cfg-url').value,
        target_beats: Number(document.getElementById('cfg-beats').value),
        min_words: Number(document.getElementById('cfg-minwords').value),
        target_words: Number(document.getElementById('cfg-targetwords').value),
        prose_anchor_words: Number(document.getElementById('cfg-anchor').value),
        max_beat_retries: Number(document.getElementById('cfg-retries').value),
        max_concurrent: Number(document.getElementById('cfg-conc').value),
        max_rpm: Number(document.getElementById('cfg-rpm').value),
        max_steps_per_session: Number(document.getElementById('cfg-steps').value),
        enforce_stage_gates: document.getElementById('cfg-stage-gates').checked,
        ban_em_dashes: document.getElementById('cfg-emdash').checked,
        ban_discipline_signposting: document.getElementById('cfg-signpost').checked,
        ban_filler_openers: document.getElementById('cfg-filler').checked,
        ban_narrative_bullets: document.getElementById('cfg-bullets').checked,
        ban_nonfinal_wrapup: document.getElementById('cfg-wrapup').checked,
        strip_think_tags: document.getElementById('cfg-think').checked,
      }),
    });
    msg.textContent = 'Saved and applied live (persisted across restarts).';
    await loadStatusAndConfig();
  } catch (e) {
    msg.textContent = 'Error: ' + e.message;
  }
}

async function togglePause() {
  await api(controllerPaused ? '/api/v1/controller/resume' : '/api/v1/controller/pause', { method:'POST' });
  await loadStatusAndConfig();
}

function toggleNewProject() {
  const b = document.getElementById('new-proj-box');
  b.style.display = b.style.display === 'none' ? 'block' : 'none';
}

async function loadProjects() {
  const d = await api('/api/v1/books');
  const sel = document.getElementById('proj-select');
  sel.innerHTML = '';
  const list = d.projects || [];
  if (!list.length) {
    sel.innerHTML = '<option value="">No book projects yet — click + New Book</option>';
    activeProjectId = null;
    return;
  }
  for (const p of list) {
    const opt = document.createElement('option');
    opt.value = p.id;
    opt.textContent = `${p.title} (${p.beats_committed}/${p.beats_total || p.target_beats} beats · ${p.total_words}w)`;
    sel.appendChild(opt);
  }
  activeProjectId = activeProjectId && list.some(x => x.id === activeProjectId) ? activeProjectId : list[0].id;
  sel.value = activeProjectId;
  await loadProject(activeProjectId);
}

async function createProject() {
  const d = await api('/api/v1/books', {
    method:'POST',
    body: JSON.stringify({
      title: document.getElementById('np-title').value,
      genre: document.getElementById('np-genre').value,
      brief: document.getElementById('np-brief').value,
      style_guide: document.getElementById('np-style').value,
    }),
  });
  activeProjectId = d.project.id;
  document.getElementById('new-proj-box').style.display = 'none';
  await loadProjects();
}

async function loadProject(pid) {
  if (!pid) return;
  activeProjectId = pid;
  const d = await api('/api/v1/books/' + pid);
  const p = d.project;
  const passed = new Set(p.passed_gates || []);
  const stages = [
    ['concept', '1. Concept'],
    ['outline', '2. Outline'],
    ['beat_plan', '3. Beat Plan (' + (p.beats_total || p.target_beats) + ')'],
    ['beat_draft', '4. Beat Draft (' + p.beats_committed + '/' + (p.beats_total || p.target_beats) + ')'],
    ['edit', '5. Edit'],
    ['continuity', '6. Continuity'],
  ];
  document.getElementById('stage-bar').innerHTML = stages.map(([k, lbl]) =>
    `<span class="gate ${passed.has(k) ? 'passed' : ''}">${passed.has(k) ? '✓ ' : '🔒 '}${lbl}</span>`
  ).join('');

  // Ledger table
  const lbody = document.getElementById('ledger-body');
  lbody.innerHTML = (d.ledger || []).map(e => `
    <tr>
      <td><span class="badge">${e.category}</span></td>
      <td><strong>${esc(e.entry_key)}</strong></td>
      <td>${esc(e.entry_value)}</td>
      <td>${esc(e.depends_on || '')}</td>
      <td><button class="sec" onclick="delLedger('${e.id}')">Remove</button></td>
    </tr>`).join('') || '<tr><td colspan="5" style="color:var(--muted)">No locked ledger entries yet.</td></tr>';

  // Prose anchor
  document.getElementById('anchor-meta').textContent =
    `Verbatim Prose Anchor fed into next beat: ${d.prose_anchor_word_count || 0} words (target ~${p.prose_anchor_words} words)`;
  document.getElementById('anchor-box').textContent =
    d.prose_anchor_preview || 'No committed beats yet. Draft Beat 1 to populate the verbatim prose anchor.';

  // Beats table
  const bbody = document.getElementById('beats-body');
  bbody.innerHTML = (d.beats || []).map(b => {
    const lr = b.lint_report || {};
    const viols = (lr.violations || []).map(v => v.code).join(', ');
    const sg = b.status === 'committed'
      ? '<span class="badge ok">PASS</span>'
      : (viols ? `<span class="badge bad">${esc(viols)}</span>` : '<span class="badge">Pending</span>');
    return `<tr>
      <td>${b.beat_index}${b.is_final ? ' (FINAL)' : ''}</td>
      <td>Ch ${b.chapter_number}</td>
      <td><strong>${esc(b.title)}</strong><div style="color:var(--muted)">${esc(b.objective)}</div></td>
      <td>${esc(b.status)}</td>
      <td>${b.word_count}w</td>
      <td>${b.attempts}</td>
      <td>${sg}</td>
      <td><button class="sec" onclick="draftBeat(${b.beat_index})">Draft</button></td>
    </tr>`;
  }).join('') || '<tr><td colspan="8" style="color:var(--muted)">Run Stages 1 → 2 → 3 to generate 150-250 granular beats.</td></tr>';
}

async function runStage(stagePath) {
  if (!activeProjectId) return alert('Create or select a book project first.');
  const msg = document.getElementById('stage-msg');
  msg.textContent = 'Running ' + stagePath + ' through local Qwen stage gate…';
  try {
    await api(`/api/v1/books/${activeProjectId}/stage/${stagePath}`, { method:'POST', body: JSON.stringify({}) });
    msg.textContent = 'Stage gate PASSED: ' + stagePath;
    await loadProject(activeProjectId);
    await loadStatusAndConfig();
  } catch (e) {
    msg.textContent = 'GATE BLOCKED / ERROR: ' + e.message;
    await loadStatusAndConfig();
  }
}

async function draftBeat(idx) {
  if (!activeProjectId) return;
  const msg = document.getElementById('stage-msg');
  msg.textContent = `Drafting Beat ${idx} with Rolling Ledger + ~1,500w Prose Anchor + Anti-LLM Style Gate…`;
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/beats/${idx}/draft`, { method:'POST', body: JSON.stringify({}) });
    msg.textContent = r.committed
      ? `Beat ${idx} PASSED Style Gate (${r.beat.word_count} words on attempt ${r.attempts}) and committed!`
      : `Beat ${idx} REJECTED by Style Gate: ${r.error}`;
    await loadProject(activeProjectId);
    await loadStatusAndConfig();
  } catch (e) {
    msg.textContent = 'GATE BLOCKED / ERROR: ' + e.message;
    await loadStatusAndConfig();
  }
}

async function draftNext(count) {
  if (!activeProjectId) return;
  const msg = document.getElementById('stage-msg');
  msg.textContent = 'Drafting next pending beat through Style Gate…';
  try {
    const r = await api(`/api/v1/books/${activeProjectId}/beats/draft-next`, { method:'POST', body: JSON.stringify({ count }) });
    const first = (r.drafted || [])[0];
    msg.textContent = first
      ? (first.committed ? `Committed Beat ${first.beat.beat_index} (${first.beat.word_count} words, attempt ${first.attempts}).` : first.error)
      : 'No pending beats left.';
    await loadProject(activeProjectId);
    await loadStatusAndConfig();
  } catch (e) {
    msg.textContent = 'GATE BLOCKED / ERROR: ' + e.message;
    await loadStatusAndConfig();
  }
}

async function addLedger() {
  if (!activeProjectId) return;
  await api(`/api/v1/books/${activeProjectId}/ledger`, {
    method:'POST',
    body: JSON.stringify({
      category: document.getElementById('led-cat').value,
      entry_key: document.getElementById('led-key').value,
      entry_value: document.getElementById('led-val').value,
      depends_on: document.getElementById('led-dep').value,
      introduced_at_beat: Number(document.getElementById('led-beat').value || 0),
      locked: true,
    }),
  });
  document.getElementById('led-key').value = '';
  document.getElementById('led-val').value = '';
  await loadProject(activeProjectId);
}

async function delLedger(eid) {
  if (!activeProjectId) return;
  await api(`/api/v1/books/${activeProjectId}/ledger/${eid}`, { method:'DELETE' });
  await loadProject(activeProjectId);
}

function exportBook() {
  if (!activeProjectId) return;
  window.open(`/api/v1/books/${activeProjectId}/export`, '_blank');
}

function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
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
  const el = document.getElementById('qt-topic');
  el.value = QT_TOPICS[Math.floor(Math.random() * QT_TOPICS.length)];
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
    st.textContent = `Blocked/Error: ${e.message}`;
  }
}
loadStatusAndConfig().then(loadProjects);
</script>
</body>
</html>
"""


@router.get("/studio", response_class=HTMLResponse)
async def qwen_book_studio_page() -> HTMLResponse:
    """Built-in Qwen Book Studio & Controller Configuration UI (no CLI required)."""
    return HTMLResponse(STUDIO_HTML)

#!/usr/bin/env python3
"""
webui.py — Napoleon Hill Mastermind web editor.
Lives in the project root. Shows all .md files across all folders.
Config via config/mastermind_config.toml.
Run: python3 webui.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "functions"))

from python_header import get, get_port  # noqa: F401 — loads .env

import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from jinja2 import Template

import core

BASE_DIR = core.BASE_DIR
TOML_CONFIG = core.TOML_CONFIG

CFG = core.load_config()

PORT = get_port("NAPOLEON_PORT", int(CFG.get("editor_port", 11004)))
SERVER_HOST = get("FASTAPI_HOST") or CFG.get("editor_host", "0.0.0.0")
REFRESH_MS = CFG.get("editor_refresh_ms", 2000)

# Folders to show in sidebar (in order)
FOLDERS_CONFIG = ["sessions", "members_ai", "members", "members_agents"]

app = FastAPI()

# Static files
_static_dir = BASE_DIR / "static"
if _static_dir.is_dir():
    app.mount("/static", StaticFiles(directory=str(_static_dir)), name="static")

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Napoleon Mastermind</title>
<link rel="icon" type="image/svg+xml" href="/static/favicon.svg?v=f24-1">
<link rel="stylesheet" href="/static/f24.css">
<link rel="stylesheet" href="/static/app.css">
</head>
<body>

<div id="sidebar">
  <div id="sidebar-title"><img class="app-mark" src="/static/favicon.svg" alt="">Napoleon Mastermind</div>
  <div id="loop-controls">
    <button id="start-loop-btn" onclick="startLoop()">Start</button>
    <button id="stop-loop-btn" onclick="stopLoop()">Stop</button>
    <button id="import-btn" onclick="importPresets()" title="Import repo presets into SQL">Import</button>
    <button id="export-btn" onclick="exportPresets()" title="Export SQL documents into repo files">Export</button>
    <span id="loop-status">checking...</span>
  </div>
  <div id="tree"></div>
</div>

<div id="main">
  <div id="tabs">
    <button class="tab active" onclick="switchTab('editor')">Editor</button>
    <button class="tab" onclick="switchTab('config')">Configuration</button>
  </div>
  <div id="editor-view">
    <div id="toolbar">
      <span id="filename">select a file</span>
      <span id="status"></span>
      <button id="save-btn" onclick="saveFile()" style="display:none">Save</button>
    </div>
    <div id="empty">Select a file to edit</div>
    <textarea id="editor" style="display:none" spellcheck="false"></textarea>
  </div>
  <div id="config-view"></div>
</div>

<script>
let currentFile = null;
let stickToBottom = true;
let configLoaded = false;

function encodePath(p) {
  return p.split('/').map(encodeURIComponent).join('/');
}

function switchTab(tab) {
  document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
  event.target.classList.add('active');
  document.getElementById('editor-view').style.display = tab === 'editor' ? 'flex' : 'none';
  document.getElementById('config-view').style.display = tab === 'config' ? 'block' : 'none';
  if (tab === 'config' && !configLoaded) {
    fetch('/static/config.html').then(r => r.text()).then(html => {
      document.getElementById('config-view').innerHTML = html;
      configLoaded = true;
      if (typeof initConfig === 'function') initConfig();
    });
  }
}

function updateLoopUi(data) {
  const running = !!data.running;
  document.getElementById('loop-status').textContent = running ? `running${data.pid ? ' #' + data.pid : ''}` : 'stopped';
  document.getElementById('loop-status').style.color = running ? '#7edc7e' : '#d28b8b';
  document.getElementById('start-loop-btn').disabled = running;
  document.getElementById('stop-loop-btn').disabled = !running;
}

async function refreshLoopStatus() {
  const r = await fetch('/api/loop/status');
  updateLoopUi(await r.json());
}

async function startLoop() {
  const r = await fetch('/api/loop/start', { method: 'POST' });
  updateLoopUi(await r.json());
}

async function stopLoop() {
  const r = await fetch('/api/loop/stop', { method: 'POST' });
  updateLoopUi(await r.json());
}

async function importPresets() {
  if (!confirm('Replace SQL documents with repo presets?')) return;
  const r = await fetch('/api/storage/import', { method: 'POST' });
  const data = await r.json();
  const status = document.getElementById('status');
  status.textContent = data.ok ? `imported ${data.imported || 0}` : 'import error';
  status.style.color = data.ok ? '#5cb85c' : '#d9534f';
  await loadTree();
  if (currentFile) await refreshCurrentFile();
}

async function exportPresets() {
  const r = await fetch('/api/storage/export', { method: 'POST' });
  const data = await r.json();
  const status = document.getElementById('status');
  status.textContent = data.ok ? `exported ${data.exported || 0}` : 'export error';
  status.style.color = data.ok ? '#5cb85c' : '#d9534f';
}

function isAtBottom(el) {
  return el.scrollHeight - el.scrollTop - el.clientHeight < 50;
}

function updateStickToBottom() {
  const editor = document.getElementById('editor');
  stickToBottom = isAtBottom(editor);
}

async function loadTree() {
  const r = await fetch('/api/tree');
  const tree = await r.json();
  const div = document.getElementById('tree');
  div.innerHTML = '';

  if (tree.config && tree.config.length) {
    const header = document.createElement('div');
    header.className = 'folder-header config-section';
    const label = document.createElement('span');
    label.className = 'folder-label';
    label.textContent = '⚙ config';
    header.appendChild(label);
    div.appendChild(header);

    tree.config.forEach(f => {
      const item = document.createElement('div');
      item.className = 'file-item config-file';
      item.textContent = f;
      item.dataset.path = f;
      item.onclick = () => openFile(f);
      if (currentFile === f) item.classList.add('active');
      div.appendChild(item);
    });
  }

  for (const [folder, files] of Object.entries(tree)) {
    if (folder === 'config' || folder === 'root') continue;
    if (!files.length) continue;

    const header = document.createElement('div');
    header.className = 'folder-header';

    const label = document.createElement('span');
    label.className = 'folder-label';
    label.textContent = folder + '/';

    const btn = document.createElement('button');
    btn.className = 'new-btn';
    btn.textContent = '+';
    btn.title = 'New file in ' + folder;
    btn.onclick = (e) => { e.stopPropagation(); newFile(folder); };

    header.appendChild(label);
    header.appendChild(btn);
    div.appendChild(header);

    files.forEach(f => {
      const item = document.createElement('div');
      item.className = 'file-item';
      item.textContent = f;
      const path = folder + '/' + f;
      item.dataset.path = path;
      item.onclick = () => openFile(path);
      if (currentFile === path) item.classList.add('active');
      div.appendChild(item);
    });
  }

  if (tree.root && tree.root.length) {
    const nonConfigRoot = tree.root;
    if (nonConfigRoot.length) {
      const header = document.createElement('div');
      header.className = 'folder-header';
      const label = document.createElement('span');
      label.className = 'folder-label';
      label.textContent = 'root/';
      header.appendChild(label);
      div.appendChild(header);

      nonConfigRoot.forEach(f => {
        const item = document.createElement('div');
        item.className = 'file-item';
        item.textContent = f;
        item.dataset.path = f;
        item.onclick = () => openFile(f);
        if (currentFile === f) item.classList.add('active');
        div.appendChild(item);
      });
    }
  }
}

async function newFile(folder) {
  const name = prompt('New file name (without .md):');
  if (!name) return;
  const path = folder + '/' + name.replace(/\\.md$/, '') + '.md';
  const r = await fetch('/api/file/' + encodePath(path), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content: '' })
  });
  const data = await r.json();
  if (data.ok) { await loadTree(); openFile(path); }
}

async function openFile(path) {
  const r = await fetch('/api/file/' + encodePath(path));
  const data = await r.json();
  if (data.error) return;
  const editor = document.getElementById('editor');
  editor.value = data.content;

  const filenameEl = document.getElementById('filename');
  filenameEl.textContent = path;
  filenameEl.className = path.startsWith('config/') ? 'config' : '';

  document.getElementById('empty').style.display = 'none';
  editor.style.display = 'block';
  document.getElementById('save-btn').style.display = 'inline-block';
  document.getElementById('status').textContent = '';
  currentFile = path;
  document.querySelectorAll('.file-item').forEach(el => {
    el.classList.toggle('active', el.dataset.path === path);
  });
  stickToBottom = true;
  editor.scrollTop = editor.scrollHeight;
}

async function saveFile() {
  if (!currentFile) return;
  const content = document.getElementById('editor').value;
  const r = await fetch('/api/file/' + encodePath(currentFile), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content })
  });
  const data = await r.json();
  const status = document.getElementById('status');
  status.textContent = data.ok ? 'saved' : 'error';
  status.style.color = data.ok ? '#5cb85c' : '#d9534f';
  setTimeout(() => status.textContent = '', 2000);
}

async function refreshCurrentFile() {
  if (!currentFile) return;
  const editor = document.getElementById('editor');
  if (document.activeElement === editor) return;

  const r = await fetch('/api/file/' + encodePath(currentFile));
  const data = await r.json();
  if (data.error) return;

  if (editor.value !== data.content) {
    editor.value = data.content;
    if (stickToBottom) {
      editor.scrollTop = editor.scrollHeight;
    }
    document.getElementById('status').textContent = '↻';
    document.getElementById('status').style.color = '#7eb8f7';
    setTimeout(() => document.getElementById('status').textContent = '', 500);
  }
}

document.addEventListener('keydown', e => {
  if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); saveFile(); }
});

document.getElementById('editor').addEventListener('scroll', updateStickToBottom);

loadTree();
refreshLoopStatus();
setInterval(loadTree, {{ refresh_ms }});
setInterval(refreshCurrentFile, {{ refresh_ms }});
setInterval(refreshLoopStatus, {{ refresh_ms }});
</script>
</body>
</html>
"""

_html_template = Template(HTML)


@app.get("/", response_class=HTMLResponse)
def index():
    return _html_template.render(refresh_ms=REFRESH_MS)


@app.get("/api/tree")
def tree():
    result = {}

    # Config files (special section at top)
    config_files = []
    if core.file_exists("config/mastermind_config.toml"):
        config_files.append("config/mastermind_config.toml")
    result["config"] = config_files

    # Standard folders
    for folder in FOLDERS_CONFIG:
        result[folder] = core.list_folder(folder)

    # Root .md files
    root_mds = core.list_root_markdown()
    if root_mds:
        result["root"] = root_mds

    return result


@app.get("/api/file/{filepath:path}")
def get_file(filepath: str):
    result = core.get_file(filepath)
    if result.get("error") == "forbidden":
        return JSONResponse({"error": "forbidden"}, status_code=403)
    if "error" in result:
        return JSONResponse({"error": "not found"}, status_code=404)
    return result


@app.post("/api/file/{filepath:path}")
async def save_file(filepath: str, request: Request):
    data = await request.json()
    result = core.save_file(filepath, data.get("content", ""))
    if result.get("error") == "forbidden":
        return JSONResponse({"ok": False, "error": "forbidden"}, status_code=403)
    if "error" in result:
        return JSONResponse({"ok": False, "error": result["error"]}, status_code=400)
    return result


_ASSETS_DIR = BASE_DIR / "assets"
_SAFE_ASSET_EXT = {".css", ".js", ".png", ".jpg", ".jpeg", ".svg", ".ico",
                   ".woff", ".woff2", ".ttf", ".eot"}


@app.get("/assets/{filename:path}")
def assets(filename: str):
    target = (_ASSETS_DIR / filename).resolve()
    if not target.is_relative_to(_ASSETS_DIR) or not target.is_file():
        return JSONResponse({"error": "not found"}, status_code=404)
    if target.suffix.lower() not in _SAFE_ASSET_EXT:
        return JSONResponse({"error": "not found"}, status_code=404)
    return FileResponse(target)


@app.get("/api/config")
def api_get_config():
    return core.get_config()


@app.post("/api/config")
async def api_save_config(request: Request):
    core.save_config(await request.json())
    return {"ok": True}


@app.get("/api/member/{name}")
def api_get_member(name: str):
    result = core.get_member(name)
    if "error" in result:
        return JSONResponse(result, status_code=404)
    return result


@app.post("/api/member/{name}")
async def api_save_member(name: str, request: Request):
    data = await request.json()
    result = core.save_member(name, data.get("content", ""))
    if "error" in result:
        return JSONResponse(result, status_code=403)
    return result


@app.get("/api/prompt/{name}")
def api_get_prompt(name: str):
    result = core.get_prompt(name)
    if "error" in result:
        return JSONResponse(result, status_code=404)
    return result


@app.post("/api/prompt/{name}")
async def api_save_prompt(name: str, request: Request):
    data = await request.json()
    result = core.save_prompt(name, data.get("content", ""))
    if "error" in result:
        return JSONResponse(result, status_code=403)
    return result


@app.get("/api/models")
def api_list_models():
    return core.discover_models()


@app.get("/api/check")
def api_check_deps():
    return core.check_connections()


@app.post("/api/storage/import")
def api_storage_import():
    return core.import_presets(force=True)


@app.post("/api/storage/export")
def api_storage_export():
    return core.export_presets()


@app.get("/api/loop/status")
def api_loop_status():
    return core.loop_status()


@app.post("/api/loop/start")
def api_loop_start():
    return core.loop_start()


@app.post("/api/loop/stop")
def api_loop_stop():
    return core.loop_stop()


if __name__ == "__main__":
    print(f"[mastermind_web] http://{SERVER_HOST}:{PORT}")
    print(f"[mastermind_web] root: {BASE_DIR}")
    print(f"[mastermind_web] Config: {'found' if core.file_exists('config/mastermind_config.toml') else 'not found'}")
    print(f"[mastermind_web] Refresh: {REFRESH_MS}ms")
    uvicorn.run(app, host=SERVER_HOST, port=PORT)

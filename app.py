import os
import json
import time
import random
import urllib.request
import urllib.error
from flask import Flask, request, jsonify, render_template_string

API_KEY = os.environ.get("GEMINI_API_KEY", "PASTE_NEW_KEY_HERE")
MODELS = ["gemini-flash-latest", "gemini-3.5-flash-lite"]
DISCIPLINES = ["Civil", "Electrical", "Mechanical", "Structural", "Chemical", "Petroleum", "Mining", "Software", "Other"]


def _request(model, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={API_KEY}"
    payload = {"contents": [{"parts": [{"text": prompt}]}]}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_gemini(prompt, retries=5):
    last_error = None
    for model in MODELS:
        for attempt in range(retries):
            try:
                result = _request(model, prompt)
                candidates = result.get("candidates")
                if not candidates:
                    raise RuntimeError(f"No candidates returned: {result}")
                parts = candidates[0].get("content", {}).get("parts")
                if not parts:
                    raise RuntimeError(f"Empty response, finishReason={candidates[0].get('finishReason')}")
                return parts[0]["text"]
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8")
                last_error = f"HTTP {e.code}: {body}"
                if e.code in (429, 500, 503):
                    time.sleep((2 ** attempt) + random.random())
                    continue
                if e.code == 404:
                    break
                raise RuntimeError(last_error) from e
            except urllib.error.URLError as e:
                last_error = f"Network error: {e.reason}"
                time.sleep(2)
    raise RuntimeError(f"All models failed. Last error: {last_error}")


WORKERS = {
    "site_report": {
        "name": "Site report writer",
        "hint": "Paste rough site notes. Get a formal daily report.",
        "role": "engineering site report writer",
        "instructions": (
            "Turn the notes into a formal daily site report with these sections: "
            "Project and date, Weather, Work completed, Labour and equipment, "
            "Materials, Issues and delays, Safety, Next steps. "
            "Never invent facts. Write 'Not provided' for anything missing."
        ),
    },
    "minutes": {
        "name": "Meeting minutes",
        "hint": "Paste meeting notes. Get minutes with actions.",
        "role": "engineering project secretary",
        "instructions": (
            "Turn the notes into meeting minutes: Attendees, Decisions, "
            "Discussion summary, and an Action table (action, owner, due date). "
            "Never invent facts. Write 'Not provided' for anything missing."
        ),
    },
    "rfi": {
        "name": "RFI drafter",
        "hint": "Describe the issue. Get a clear Request for Information.",
        "role": "engineer drafting a Request for Information",
        "instructions": (
            "Draft a professional RFI: Subject, Reference drawings/specs, "
            "Description of the issue, Question, Proposed solution (if any), "
            "Impact if unanswered. Never invent drawing numbers; use 'Not provided'."
        ),
    },
    "tender": {
        "name": "Tender summary",
        "hint": "Paste tender text. Get requirements, risks and deadlines.",
        "role": "tender analyst for an engineering contractor",
        "instructions": (
            "Summarise the tender: Scope, Key requirements, Deadlines, "
            "Qualification criteria, Risks and unclear items, Questions to ask the client. "
            "Only use what the text says."
        ),
    },
}


def run_worker(worker_id, text, discipline="Civil"):
    w = WORKERS[worker_id]
    prompt = (
        f"The user is a {discipline} engineer.\n"
        f"You are acting as: {w['role']}.\n"
        f"Adapt all terminology, sections, and standards to {discipline} engineering.\n"
        f"{w['instructions']}\n"
        f"A qualified engineer will review your output before use.\n\n"
        f"INPUT:\n{text}"
    )
    return call_gemini(prompt)


app = Flask(__name__)

PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Autergon</title>
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 60'%3E%3Crect width='60' height='60' rx='14' fill='%23101B2D'/%3E%3Cpath d='M13 50 30 20 47 50M21 39H39' fill='none' stroke='white' stroke-width='5' stroke-linecap='round' stroke-linejoin='round'/%3E%3Ccircle cx='30' cy='14' r='5' fill='%23FF6B2C'/%3E%3C/svg%3E">
<style>
:root{
  --bg:#f4f2ed; --panel:#ffffff; --ink:#101b2d; --muted:#5b6575;
  --line:#d6d2c8; --accent:#ff6b2c; --accent-ink:#101b2d; --err:#b3261e;
}
@media (prefers-color-scheme: dark){
  :root{ --bg:#101b2d; --panel:#18253b; --ink:#f4f2ed; --muted:#9aa5b5;
         --line:#2c3b54; --accent:#ff6b2c; --accent-ink:#101b2d; --err:#ff8a80; }
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font:16px/1.55 Roboto,"Segoe UI",system-ui,sans-serif}
main{max-width:720px;margin:0 auto;padding:26px 18px 60px}
.brand{display:flex;align-items:center;gap:12px;margin-bottom:4px}
.brand svg{width:46px;height:46px;flex:none}
.brand .word{font:700 28px/1 Roboto,"Segoe UI",system-ui,sans-serif;letter-spacing:.06em}
.tag{margin:0 0 22px 58px;color:var(--muted);font-size:13px;letter-spacing:.14em}
.sub{color:var(--muted);margin:0 0 24px;max-width:48ch}
.workers{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin-bottom:18px}
.w{background:var(--panel);border:1px solid var(--line);border-left:6px solid var(--line);
  padding:10px 12px;text-align:left;color:var(--ink);font:inherit;cursor:pointer;border-radius:6px}
.w b{display:block}
.w span{color:var(--muted);font-size:13px}
.w[aria-pressed="true"]{border-left-color:var(--accent);border-color:var(--ink)}
select{width:100%;padding:12px;margin-bottom:16px;border:1px solid var(--line);border-radius:6px;background:var(--panel);color:var(--ink);font:inherit}
textarea{width:100%;min-height:200px;padding:12px;border:1px solid var(--line);border-radius:6px;
  background:var(--panel);color:var(--ink);font:inherit;resize:vertical}
textarea:focus,select:focus,.w:focus-visible,button.go:focus-visible,button.copy:focus-visible{outline:3px solid var(--accent);outline-offset:2px}
button.go{margin-top:12px;background:var(--accent);color:var(--accent-ink);border:0;border-radius:6px;
  padding:13px 22px;font:700 16px inherit;font-family:inherit;cursor:pointer;width:100%}
button.go:disabled{opacity:.6;cursor:wait}
#out{margin-top:26px;display:none}
#out header{display:flex;justify-content:space-between;align-items:center;margin-bottom:8px}
#out h2{margin:0;font:700 18px Roboto,"Segoe UI",sans-serif}
button.copy{background:none;border:1px solid var(--line);color:var(--ink);padding:6px 12px;border-radius:6px;font:inherit;cursor:pointer}
#result{white-space:pre-wrap;background:var(--panel);border:1px solid var(--line);padding:16px;border-radius:6px}
#result.err{color:var(--err)}
.note{color:var(--muted);font-size:13px;margin-top:10px}
</style>
</head>
<body>
<main>
  <div class="brand">
    <svg viewBox="0 0 60 60" role="img" aria-label="Autergon logo">
      <path d="M11 51 30 19 49 51M20 39H40" fill="none" stroke="currentColor" stroke-width="6" stroke-linecap="round" stroke-linejoin="round"/>
      <circle cx="30" cy="12" r="5.5" fill="#ff6b2c"/>
    </svg>
    <span class="word">AUTERGON</span>
  </div>
  <p class="tag">SELF-WORKING PLATFORM</p>
  <p class="sub">An AI workforce for engineering paperwork. Pick your field and a worker, paste your notes, get the document.</p>

  <label for="disc" style="display:block;margin-bottom:6px;color:var(--muted)">Your engineering field</label>
  <select id="disc">{% for d in disciplines %}<option>{{ d }}</option>{% endfor %}</select>

  <div class="workers" id="workers">
    {% for id, w in workers.items() %}
    <button class="w" data-id="{{ id }}" aria-pressed="{{ 'true' if loop.first else 'false' }}">
      <b>{{ w.name }}</b><span>{{ w.hint }}</span>
    </button>
    {% endfor %}
  </div>

  <textarea id="input" placeholder="Paste your notes here"></textarea>
  <button class="go" id="go">Run worker</button>

  <section id="out" aria-live="polite">
    <header><h2>Result</h2><button class="copy" id="copy">Copy</button></header>
    <div id="result"></div>
    <p class="note">Review every output before use. Do not rely on it for structural or safety sign-off.</p>
  </section>
</main>

<script>
let current = document.querySelector('.w').dataset.id;
const btns = document.querySelectorAll('.w');
btns.forEach(b => b.addEventListener('click', () => {
  btns.forEach(x => x.setAttribute('aria-pressed', 'false'));
  b.setAttribute('aria-pressed', 'true');
  current = b.dataset.id;
}));

const go = document.getElementById('go');
const out = document.getElementById('out');
const result = document.getElementById('result');

go.addEventListener('click', async () => {
  const text = document.getElementById('input').value.trim();
  if (!text) { alert('Paste your notes first.'); return; }
  go.disabled = true; go.textContent = 'Working…';
  out.style.display = 'block'; result.className = '';
  result.textContent = 'The worker is writing. This can take up to a minute if the AI service is busy.';
  try {
    const r = await fetch('/run', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({worker: current, text, discipline: document.getElementById('disc').value})
    });
    const d = await r.json();
    if (d.error) { result.className = 'err'; result.textContent = d.error; }
    else { result.textContent = d.result; }
  } catch (e) {
    result.className = 'err';
    result.textContent = 'Could not reach the server. Check that Autergon is still running.';
  }
  go.disabled = false; go.textContent = 'Run worker';
});

document.getElementById('copy').addEventListener('click', async () => {
  try { await navigator.clipboard.writeText(result.textContent); }
  catch (e) {}
  const c = document.getElementById('copy');
  c.textContent = 'Copied'; setTimeout(() => c.textContent = 'Copy', 1500);
});
</script>
</body>
</html>"""


@app.route("/")
def home():
    return render_template_string(PAGE, workers=WORKERS, disciplines=DISCIPLINES)


@app.route("/run", methods=["POST"])
def run():
    data = request.get_json(silent=True) or {}
    worker_id = data.get("worker")
    discipline = data.get("discipline", "Civil")
    text = (data.get("text") or "").strip()
    if worker_id not in WORKERS:
        return jsonify(error="Unknown worker."), 400
    if discipline not in DISCIPLINES:
        discipline = "Other"
    if not text:
        return jsonify(error="No input provided."), 400
    if len(text) > 20000:
        return jsonify(error="Input is too long. Keep it under 20,000 characters."), 400
    try:
        return jsonify(result=run_worker(worker_id, text, discipline))
    except Exception as e:
        print("Worker error:", e)
        return jsonify(error="The AI service is busy or unavailable. Wait a minute and try again."), 503


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)))
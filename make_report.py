"""Turns one saved result into a single HTML page you can open by double-click.

Run it with:  .venv\\Scripts\\python.exe make_report.py results\\<run folder>\\run_1\\client_d_tower_demo.json
The page holds all its data inside, needs no server, and keeps your choices in the browser.
It shows only what the agent produced.
"""
import html
import json
import sys
from pathlib import Path

FOLDER = Path(__file__).parent


def build_html(result, back=None):
    """The report page. With back set (a file name), it gets a "Back to files" link."""
    if result.get("error") or not result.get("columns"):
        raise ValueError("This result has no sorted columns, so there is nothing to show.")
    schema = json.loads((FOLDER / "schema.json").read_text(encoding="utf-8"))
    data = {
        "source_file": result["source_file"],
        "display_name": option_label(result["source_file"]),
        "date": result["date"],
        "engine": result["engine"],
        "model_name": result["model_name"],
        "mode": result["mode"],
        "confidence_limit": result["settings"]["confidence_limit"],
        "columns": result["columns"],
        # record_id is created by the system, so it is never offered as a choice.
        "fields": [f["name"] for f in schema["fields"] if f["name"] != "record_id"],
    }
    # "</" would end the script tag early.
    text = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    link = (f'<nav class="nav"><a class="back" href="{html.escape(back)}">\u2190 Back to files</a>'
            '<a class="back" href="fields.html">Our fields</a></nav>') if back else ""
    return TEMPLATE.replace("__BACK__", link).replace("__DATA__", text)


def option_label(source_file):
    """client_a_maple_demo.xlsx -> "Option A - Maple". Display only: files and results keep their names."""
    parts = Path(source_file).stem.split("_")
    if len(parts) >= 3 and parts[0] == "client" and len(parts[1]) == 1:
        return f"Option {parts[1].upper()} - {parts[2].capitalize()}"
    return source_file


def write_report(result, out=None):
    out = Path(out) if out else FOLDER / "reports" / (Path(result["source_file"]).stem + ".html")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(build_html(result), encoding="utf-8")
    return out


# One plain line per made-up client file, written from its column names. Nothing here comes from the answer key.
DESCRIPTIONS = {
    "client_a_maple_demo.xlsx": "Mostly English column names, a few in Spanish.",
    "client_b_rio_demo.xlsx": "Mostly Spanish column names, a few in English.",
    "client_c_norte_demo.xlsx": "English and Spanish mixed in one name, like \u201cSigned / Firmado\u201d.",
    "client_d_tower_demo.xlsx": "Unusual words like \u201cStanding\u201d and \u201cLapses\u201d, and several look-alike ID columns. The hardest file.",
}


def write_site(results_dir, out_dir):
    """Builds docs-style pages: one report per saved result plus index.html with a card for each."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    results = []
    for path in sorted(Path(results_dir).glob("*.json")):
        result = json.loads(path.read_text(encoding="utf-8"))
        page = "report_" + Path(result["source_file"]).stem + ".html"
        (out_dir / page).write_text(build_html(result, back="index.html"), encoding="utf-8")  # refuses a result without columns
        results.append((page, result))
    if not results:
        raise ValueError(f"No saved results found in {results_dir}.")
    esc = html.escape
    cards = []
    for n, (page, result) in enumerate(results):
        names = [c["column_name"] for c in result["columns"]]
        chips = "".join(f'<span class="chip">{esc(name)}</span>' for name in names[:4]) + f'<span class="more">+{len(names) - 4} more</span>'
        cards.append(
            f'<div class="reveal" style="--n:{n}"><a class="card" href="{esc(page)}">'
            f'<h3>{esc(option_label(result["source_file"]))}</h3><div class="file">{esc(result["source_file"])}</div>'
            f'<p>{esc(DESCRIPTIONS.get(result["source_file"], ""))}</p>'
            f'<div class="chips">{chips}</div>'
            f'<div class="foot"><span class="meta">{len(names)} columns \u00b7 {esc(result["engine"])} \u00b7 {esc(MODE_WORDS[result["mode"]])} \u00b7 {esc(result["date"][:10])}</span>'
            '<span class="open">Open report <b aria-hidden="true">\u2192</b></span></div></a></div>'
        )
    demo = next((r for _, r in results if r["source_file"].startswith("client_d")), results[0][1])
    page_html = INDEX_TEMPLATE.replace("__ROWS__", hero_rows(demo)).replace("__FROM__", esc(option_label(demo["source_file"]))).replace("__CARDS__", "\n".join(cards))
    (out_dir / "index.html").write_text(page_html, encoding="utf-8")
    (out_dir / "fields.html").write_text(build_fields_page(), encoding="utf-8")
    return out_dir / "index.html"


def build_fields_page():
    """The "Our fields" page. It only reads schema.json and exposed_fields.json; it never writes them."""
    schema = json.loads((FOLDER / "schema.json").read_text(encoding="utf-8"))
    reportable = json.loads((FOLDER / "exposed_fields.json").read_text(encoding="utf-8"))["reportable"]
    fields = [
        {"name": f["name"], "meaning": f["meaning"], "type": f["type"], "required": bool(f["required"]), "reportable": bool(reportable.get(f["name"], False))}
        for f in schema["fields"]
    ]
    return FIELDS_TEMPLATE.replace("__DATA__", json.dumps({"fields": fields}, ensure_ascii=False).replace("</", "<\\/"))


def hero_rows(result):
    """The animated example: up to 5 real columns from one saved result, two matches and one of each other bucket."""
    room = {"match": 2, "custom_field": 1, "new_field": 1, "new_feature": 1}
    rows = []
    for c in result["columns"]:
        if room.get(c["bucket"], 0) > 0:
            room[c["bucket"]] -= 1
            rows.append(c)
    rows.sort(key=lambda c: list(room).index(c["bucket"]))
    return "\n".join(
        f'<li style="--i:{i}"><span class="chip big">{html.escape(c["column_name"])}</span><span class="line"></span>'
        f'<span class="badge b-{c["bucket"]}" title="{html.escape(BUCKET_NOTES[c["bucket"]])}"><i></i>{html.escape(c["target_field"] if c["bucket"] == "match" else c["bucket"])}</span></li>'
        for i, c in enumerate(rows)
    )


BUCKET_NOTES = {
    "match": "fits an existing field",
    "custom_field": "extra info, internal tracking only",
    "new_field": "needs a real field that does not exist yet",
    "new_feature": "an action with a side effect",
}


MODE_WORDS = {"headers_only": "column names only", "headers_plus_values": "names and sample values"}


INDEX_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Column mapping agent: try it on a client file</title>
<script>document.documentElement.classList.add("js")</script>
<style>
  @view-transition { navigation: auto; }
  /* One neutral ramp and one warm accent. Color is saved for the example: each bucket has its own. */
  :root { --bg:#0f1115; --surface:#161920; --raised:#1d212a; --line:rgba(232,234,237,.1); --text:#e8eaed; --text2:#a3aab6; --muted:#8b93a0; --accent:#e5b567;
          --match:#6fbf8b; --custom_field:#6aa7d8; --new_field:#d9a441; --new_feature:#c785b0; }
  * { box-sizing:border-box; }
  html { scroll-behavior:smooth; -webkit-font-smoothing:antialiased; }
  body { margin:0; background:var(--bg); color:var(--text); font:400 16px/24px "Segoe UI", system-ui, Arial, sans-serif; font-variant-numeric:tabular-nums; }
  .wrap { max-width:1040px; margin:0 auto; padding:0 24px; }
  :focus-visible { outline:2px solid var(--accent); outline-offset:3px; border-radius:6px; }

  .hero { display:grid; grid-template-columns:minmax(0,1fr) minmax(0,1.1fr); gap:56px; align-items:center; min-height:min(680px, 100vh); padding:64px 0; }
  .kicker { color:var(--accent); font-size:14px; line-height:20px; margin-bottom:16px; }
  h1 { margin:0 0 16px; font-size:44px; line-height:52px; font-weight:600; text-wrap:balance; }
  .promise { color:var(--text2); font-size:18px; line-height:28px; max-width:460px; margin:0 0 32px; text-wrap:pretty; }
  .cta { display:inline-flex; align-items:center; gap:12px; height:48px; padding:0 24px; border-radius:10px; background:var(--text); color:#111; font-size:16px; font-weight:500; text-decoration:none; transition:background-color .15s ease-out, transform .15s ease-out; }
  .cta:hover { background:#fff; }
  .cta:active { transform:scale(.97); }
  .actions { display:flex; align-items:center; gap:24px; flex-wrap:wrap; }
  .side { display:flex; flex-direction:column; gap:16px; min-width:0; }
  .ghost { display:flex; align-items:center; justify-content:center; gap:10px; min-height:48px; padding:0 20px; border:1px solid rgba(229,181,103,.55); border-radius:10px; color:var(--accent); font-size:15px; font-weight:500; text-decoration:none; transition:background-color .15s ease-out, border-color .15s ease-out, transform .15s ease-out; }
  .ghost:hover { background:rgba(229,181,103,.1); border-color:var(--accent); }
  .ghost:active { transform:scale(.98); }
  .ghost b { font-weight:500; display:inline-block; transition:transform .2s ease-out; }
  .ghost:hover b { transform:translateX(3px); }
  .cta b { display:inline-block; font-weight:500; transition:transform .2s ease-out; }
  .cta:hover b { transform:translateY(3px); }

  .panel { background:var(--surface); border:1px solid var(--line); border-radius:16px; padding:20px 24px 24px; }
  .panel-head { display:flex; align-items:center; justify-content:space-between; gap:16px; color:var(--muted); font-size:13px; line-height:20px; margin-bottom:16px; }
  .cols { display:grid; grid-template-columns:minmax(0,1fr) auto; gap:16px; color:var(--muted); font-size:13px; line-height:20px; margin-bottom:8px; }
  ol { list-style:none; margin:0; padding:0; display:grid; gap:12px; transition:opacity .4s ease-out; }
  ol.out { opacity:0; }
  li { display:grid; grid-template-columns:minmax(0,170px) minmax(16px,1fr) auto; align-items:center; gap:12px; }
  .chip { display:inline-block; max-width:100%; padding:4px 10px; border-radius:6px; background:var(--raised); border:1px solid var(--line); font-size:13px; line-height:20px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  .chip.big { padding:8px 12px; font-size:15px; }
  .line { position:relative; height:2px; background:var(--muted); opacity:.5; transform-origin:left; }
  .line::after { content:""; position:absolute; right:-1px; top:-4px; width:8px; height:8px; border-top:2px solid var(--muted); border-right:2px solid var(--muted); transform:rotate(45deg); }
  .badge { --c:var(--muted); display:inline-flex; align-items:center; gap:8px; padding:6px 12px; border-radius:8px; border:1px solid color-mix(in srgb, var(--c) 50%, transparent); background:color-mix(in srgb, var(--c) 12%, transparent); font-size:14px; line-height:20px; white-space:nowrap; }
  .badge i { width:8px; height:8px; border-radius:50%; background:var(--c); }
  .b-match { --c:var(--match); } .b-custom_field { --c:var(--custom_field); } .b-new_field { --c:var(--new_field); } .b-new_feature { --c:var(--new_feature); }
  .caption { color:var(--muted); font-size:13px; line-height:20px; margin-top:16px; }

  @keyframes rise { from { opacity:0; transform:translateY(8px); filter:blur(4px); } to { opacity:1; transform:none; filter:none; } }
  @keyframes draw { from { transform:scaleX(0); } to { transform:scaleX(1); } }
  @keyframes pop { from { opacity:0; transform:scale(.92); } to { opacity:1; transform:none; } }
  .play .chip { animation:rise .5s ease-out both; animation-delay:calc(.3s + var(--i) * .55s); }
  .play .line { animation:draw .45s ease-out both; animation-delay:calc(.65s + var(--i) * .55s); }
  .play .badge { animation:pop .4s ease-out both; animation-delay:calc(1s + var(--i) * .55s); }

  section { padding:24px 0 64px; scroll-margin-top:16px; }
  h2 { margin:0 0 8px; font-size:28px; line-height:36px; font-weight:600; }
  .lead { color:var(--text2); max-width:560px; margin:0 0 32px; text-wrap:pretty; }
  .grid { display:grid; grid-template-columns:repeat(auto-fill, minmax(360px, 1fr)); gap:16px; }
  .card { display:flex; flex-direction:column; height:100%; background:var(--surface); border:1px solid var(--line); border-radius:14px; padding:24px; color:inherit; text-decoration:none; transition:transform .2s ease-out, border-color .2s ease-out, background-color .2s ease-out, box-shadow .2s ease-out; }
  .card:hover { transform:translateY(-3px); border-color:rgba(229,181,103,.6); background:var(--raised); box-shadow:0 8px 24px rgba(0,0,0,.35); }
  .card:active { transform:translateY(-1px) scale(.99); }
  .card h3 { margin:0 0 2px; font-size:18px; line-height:24px; font-weight:600; }
  .file { color:var(--muted); font-size:13px; line-height:20px; margin-bottom:12px; }
  .js section.closed { display:none; }
  .card p { margin:0 0 16px; color:var(--text2); font-size:15px; line-height:24px; text-wrap:pretty; }
  .chips { display:flex; flex-wrap:wrap; gap:8px; margin-bottom:24px; }
  .more { align-self:center; color:var(--muted); font-size:13px; }
  .foot { display:flex; align-items:center; justify-content:space-between; gap:16px; margin-top:auto; }
  .meta { color:var(--muted); font-size:13px; line-height:20px; }
  .open { flex:none; color:var(--accent); font-weight:500; }
  .open b { display:inline-block; font-weight:500; transition:transform .2s ease-out; }
  .card:hover .open b { transform:translateX(4px); }
  .js .reveal { opacity:0; transform:translateY(12px); }
  .js .reveal.in { opacity:1; transform:none; transition:opacity .5s ease-out, transform .5s ease-out; transition-delay:calc(var(--n) * 80ms); }
  footer { color:var(--muted); font-size:14px; line-height:20px; padding-bottom:48px; max-width:640px; }

  @media (max-width: 860px) { .hero { grid-template-columns:minmax(0,1fr); gap:40px; min-height:0; padding:40px 0; } h1 { font-size:36px; line-height:44px; } .grid { grid-template-columns:minmax(0,1fr); } }
  @media (prefers-reduced-motion: reduce) {
    html { scroll-behavior:auto; }
    *, *::before, *::after { animation:none !important; transition:none !important; }
    .js .reveal { opacity:1; transform:none; }
  }
</style>
</head>
<body>
<div class="wrap">
  <header class="hero">
    <div>
      <div class="kicker">Column mapping agent</div>
      <h1>Watch an agent sort a client&rsquo;s messy spreadsheet</h1>
      <p class="promise">Every column ends up in a field that exists, or is marked as something new. You approve or fix each one.</p>
      <div class="actions">
        <a class="cta" href="#files">Try it <b aria-hidden="true">&darr;</b></a>
      </div>
    </div>
    <div class="side">
      <div class="panel">
        <div class="panel-head"><span>Example &middot; made-up data from __FROM__</span></div>
        <div class="cols"><span>Client column</span><span>Where the agent puts it</span></div>
        <ol class="play" id="demo">
__ROWS__
        </ol>
        <div class="caption">Green fits a field that exists. The other colors are something new.</div>
      </div>
      <a class="ghost" href="fields.html">
        <svg viewBox="0 0 20 20" width="18" height="18" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" aria-hidden="true"><path d="M7 5h9M7 10h9M7 15h9M3.5 5h.01M3.5 10h.01M3.5 15h.01"/></svg>
        <span>See the fields it matches against</span>
        <b aria-hidden="true">&rarr;</b>
      </a>
    </div>
  </header>

  <section id="files" class="closed">
    <h2>Pick a client file</h2>
    <p class="lead">Four made-up Excel files. Open one to see what the agent proposed and review it yourself.</p>
    <div class="grid">
__CARDS__
    </div>
  </section>
  <footer>All client files and all data are made up. Each report shows a saved result from one earlier run; nothing runs in your browser.</footer>
</div>
<script>
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  // "Try it" opens the file options. Without scripts they are simply shown.
  const files = document.getElementById("files");
  function openFiles(scroll) {
    files.classList.remove("closed");
    void files.offsetWidth;
    document.querySelectorAll(".reveal").forEach((r) => r.classList.add("in"));
    if (scroll) files.scrollIntoView({ behavior: calm ? "auto" : "smooth" });
    const first = files.querySelector(".card"); if (first) first.focus({ preventScroll: true });
  }
  document.querySelector(".cta").addEventListener("click", (e) => { e.preventDefault(); openFiles(true); });
  if (location.hash === "#files") openFiles(false);
  // The example plays, waits about 7 seconds after it finishes, fades out and plays again. Not with reduced motion.
  const demo = document.getElementById("demo");
  function loop() {
    setTimeout(() => {
      demo.classList.add("out");
      setTimeout(() => { demo.classList.remove("play"); void demo.offsetWidth; demo.classList.add("play"); demo.classList.remove("out"); loop(); }, 450);
    }, 3600 + 7000);  // 3.6 s is how long the example takes
  }
  if (!calm) loop();
</script>
</body>
</html>
"""


FIELDS_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Our fields</title>
<style>
  @view-transition { navigation: auto; }
  :root { --bg:#0f1115; --surface:#161920; --raised:#1d212a; --line:rgba(232,234,237,.1); --text:#e8eaed; --text2:#a3aab6; --muted:#8b93a0; --accent:#e5b567; --match:#6fbf8b; --low:#d98080; }
  * { box-sizing:border-box; }
  html { -webkit-font-smoothing:antialiased; }
  body { margin:0; padding:32px 24px 64px; background:var(--bg); color:var(--text); font:400 16px/24px "Segoe UI", system-ui, Arial, sans-serif; }
  main { max-width:1040px; margin:0 auto; }
  .back { display:inline-block; color:var(--text2); font-size:14px; line-height:20px; text-decoration:none; margin-bottom:16px; border-radius:4px; }
  .back:hover { color:var(--text); }
  h1 { margin:0 0 8px; font-size:32px; line-height:40px; font-weight:600; }
  .lead { color:var(--text2); max-width:640px; margin:0 0 24px; text-wrap:pretty; }
  .note { background:rgba(229,181,103,.08); border-left:2px solid var(--accent); border-radius:4px 8px 8px 4px; padding:12px 16px; margin:0 0 24px; font-size:15px; line-height:24px; max-width:760px; }
  .note b { color:var(--accent); font-weight:500; }
  .tools { display:flex; gap:8px; flex-wrap:wrap; margin:0 0 16px; align-items:center; }
  button, select, input { font:inherit; font-size:14px; line-height:20px; border-radius:8px; border:1px solid var(--line); background:var(--raised); color:var(--text); padding:8px 12px; }
  button { cursor:pointer; min-height:40px; transition:background-color .12s ease-out, transform .12s ease-out; }
  button:hover { background:#252a35; }
  button:active { transform:scale(.97); }
  button.primary { background:var(--text); color:#111; border-color:var(--text); font-weight:500; }
  button.primary:hover { background:#fff; }
  button.quiet { background:none; color:var(--text2); }
  button.quiet:hover { color:var(--low); background:rgba(217,128,128,.1); }
  :focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  .msg { color:var(--accent); font-size:14px; min-height:20px; margin:0 0 8px; }
  .head, .frow { display:grid; grid-template-columns:minmax(160px,220px) minmax(0,1fr) 88px 112px 88px; gap:12px; align-items:start; }
  .frow input[type=text], .frow select { min-height:40px; }
  .frow .type { display:flex; align-items:center; min-height:40px; }
  .head { color:var(--muted); font-size:13px; line-height:20px; padding:0 20px 8px; }
  .frow { background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:12px 20px; margin-bottom:8px; }
  .frow.locked { background:transparent; border-style:dashed; }
  .frow input[type=text] { width:100%; }
  .meta { color:var(--muted); font-size:13px; line-height:20px; margin-top:4px; }
  .tag { display:inline-block; color:var(--accent); font-size:12px; line-height:16px; }
  label.check { display:inline-flex; align-items:center; gap:8px; font-size:14px; cursor:pointer; min-height:40px; }
  input[type=checkbox] { width:18px; height:18px; padding:0; accent-color:var(--match); }
  .type { color:var(--text2); font-size:14px; }
  footer { color:var(--muted); font-size:13px; line-height:20px; margin-top:24px; max-width:640px; }
  @media (max-width: 860px) { .head { display:none; } .frow { grid-template-columns:minmax(0,1fr); gap:8px; } }
  @media (prefers-reduced-motion: reduce) { button { transition:none; } }
</style>
</head>
<body>
<main>
  <a class="back" href="index.html">&larr; Back to files</a>
  <h1>Our fields</h1>
  <p class="lead">These are the fields the agent can put each client column into. Rename, add or remove fields so the list matches how your product works.</p>
  <div class="note"><b>Edits do not re-run the agent.</b> They stay in this browser and change your reviews only. The agent&rsquo;s saved answers do not change. If you rename a field, rows that pointed to it follow the new name. If you remove a field, the rows that pointed to it go back to Needs attention.</div>
  <div class="tools">
    <button class="primary" id="add" type="button">Add a field</button>
    <button id="export" type="button">Export the list (CSV)</button>
    <button class="quiet" id="reset" type="button">Reset to original</button>
  </div>
  <div class="msg" id="msg" role="status" aria-live="polite"></div>
  <div class="head"><span>Field name</span><span>What it means</span><span>Type</span><span>On reports</span><span></span></div>
  <div id="list"></div>
  <footer>&ldquo;On reports&rdquo; means the field may be printed on reports sent to others. The original list is read from schema.json and exposed_fields.json, which this page never changes. All data is made up.</footer>
</main>
<script>
const ORIGINAL = __DATA__.fields.map((f) => Object.assign({ id: f.name, history: [] }, f));
const LOCKED = ORIGINAL[0];  // record_id: created by the system, never edited or offered as a choice
const KEY = "mapping-fields:v1";
const copy = () => JSON.parse(JSON.stringify(ORIGINAL.slice(1)));
let fields;
try { const s = JSON.parse(localStorage.getItem(KEY)); fields = s && Array.isArray(s.fields) ? s.fields : copy(); } catch (e) { fields = copy(); }
const save = () => localStorage.setItem(KEY, JSON.stringify({ fields }));
const say = (t) => { document.getElementById("msg").textContent = t; };
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const original = (f) => ORIGINAL.find((o) => o.id === f.id);

function row(f, index) {
  const r = el("div", "frow"), name = el("div"), nm = el("input");
  nm.type = "text"; nm.value = f.name; nm.setAttribute("aria-label", "Field name");
  nm.onchange = () => {
    const v = nm.value.trim();
    if (!v) { say("A field needs a name."); nm.value = f.name; return; }
    if (v !== f.name && (v === LOCKED.name || fields.some((o) => o !== f && o.name === v))) { say("\u201c" + v + "\u201d is already used."); nm.value = f.name; return; }
    if (v !== f.name) { f.history = (f.history || []).concat(f.name); f.name = v; save(); say("Renamed. Rows that used the old name follow the new one."); render(); }
  };
  name.append(nm);
  if (f.id === null) name.append(el("div", "meta tag", "New field"));
  else if (f.name !== f.id) name.append(el("div", "meta", "Originally " + f.id));
  const meaning = el("input"); meaning.type = "text"; meaning.value = f.meaning; meaning.placeholder = "What it means"; meaning.setAttribute("aria-label", "What the field means");
  meaning.oninput = () => { f.meaning = meaning.value; save(); };
  const type = el("div", "type");
  if (f.id === null) {
    const s = el("select"); ["text", "number", "date"].forEach((t) => s.append(new Option(t, t, false, t === f.type))); s.setAttribute("aria-label", "Type");
    s.onchange = () => { f.type = s.value; save(); }; type.append(s);
  } else type.textContent = f.type + (f.required ? ", required" : "");
  const rep = el("label", "check"), box = el("input"); box.type = "checkbox"; box.checked = !!f.reportable;
  box.onchange = () => { f.reportable = box.checked; save(); };
  rep.append(box, "On reports");
  const del = el("button", "quiet", "Remove"); del.type = "button"; del.setAttribute("aria-label", "Remove " + f.name);
  del.onclick = () => {
    if (!confirm("Remove \u201c" + f.name + "\u201d? Rows that use it go back to Needs attention.")) return;
    fields.splice(index, 1); save(); say("Removed \u201c" + f.name + "\u201d."); render();
  };
  r.append(name, meaning, type, rep, del);
  return r;
}

function render() {
  const list = document.getElementById("list"); list.replaceChildren();
  const lock = el("div", "frow locked"), n = el("div"); n.append(el("div", "", LOCKED.name), el("div", "meta", "Created by the system"));
  lock.append(n, el("div", "type", LOCKED.meaning), el("div", "type", LOCKED.type), el("div", "type", "Locked"), el("div"));
  list.append(lock);
  fields.forEach((f, i) => list.append(row(f, i)));
}

document.getElementById("add").onclick = () => {
  let k = 1; while (fields.some((f) => f.name === "new_field_" + k)) k++;
  fields.push({ name: "new_field_" + k, id: null, history: [], meaning: "", type: "text", required: false, reportable: false });
  save(); render(); say("Added. Give it a name and a meaning.");
  const inputs = document.querySelectorAll("#list .frow:last-child input[type=text]"); if (inputs[0]) { inputs[0].focus(); inputs[0].select(); }
};
document.getElementById("reset").onclick = () => {
  if (!confirm("Go back to the original list? Your added, renamed and removed fields are forgotten.")) return;
  localStorage.removeItem(KEY); fields = copy(); render(); say("Back to the original list.");
};
const csvCell = (v) => { v = v == null ? "" : String(v); return /[",\n]/.test(v) ? '"' + v.replaceAll('"', '""') + '"' : v; };
document.getElementById("export").onclick = () => {
  const yes = (b) => (b ? "yes" : "no");
  const lines = [["field_name", "description", "type", "required", "on_reports", "original_name", "change"]];
  lines.push([LOCKED.name, LOCKED.meaning, LOCKED.type, yes(LOCKED.required), yes(LOCKED.reportable), LOCKED.name, "system field"]);
  fields.forEach((f) => {
    const o = f.id === null ? null : original(f);
    const change = !o ? "added" : f.name !== o.name ? "renamed" : (f.meaning !== o.meaning || !!f.reportable !== !!o.reportable) ? "edited" : "original";
    lines.push([f.name, f.meaning, f.type, yes(f.required), yes(f.reportable), o ? o.name : "", change]);
  });
  ORIGINAL.slice(1).filter((o) => !fields.some((f) => f.id === o.id)).forEach((o) => lines.push([o.name, o.meaning, o.type, yes(o.required), yes(o.reportable), o.name, "removed"]));
  const blob = new Blob(["\ufeff" + lines.map((l) => l.map(csvCell).join(",")).join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob); a.download = "our_fields.csv"; a.click();
};
render();
</script>
</body>
</html>
"""


TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Column mapping review</title>
<style>
  /* One neutral ramp, one warm accent. Bucket colors are small dots only. */
  :root { --bg:#0f1115; --surface:#161920; --raised:#1d212a; --line:rgba(232,234,237,.1);
          --text:#e8eaed; --text2:#a3aab6; --muted:#8b93a0; --accent:#e5b567; --ok:#6fbf8b; --low:#d98080;
          --match:#6fbf8b; --custom_field:#6aa7d8; --new_field:#d9a441; --new_feature:#c785b0; }
  * { box-sizing:border-box; }
  body { margin:0; padding:32px 24px 64px; background:var(--bg); color:var(--text); font:400 16px/24px "Segoe UI", system-ui, Arial, sans-serif; font-variant-numeric:tabular-nums; }
  main { max-width:960px; margin:0 auto; }
  h1 { margin:0 0 4px; font-size:28px; line-height:32px; font-weight:600; }
  .nav { display:flex; justify-content:space-between; gap:16px; margin-bottom:16px; }
  .back { display:inline-block; color:var(--text2); font-size:14px; line-height:20px; text-decoration:none; border-radius:4px; }
  .back:hover { color:var(--text); }
  .kicker { color:var(--accent); font-size:14px; line-height:20px; margin-bottom:4px; }
  .sub { color:var(--text2); font-size:14px; line-height:20px; margin-bottom:24px; }
  .bar { height:8px; background:var(--raised); border-radius:4px; overflow:hidden; }
  .bar > div { height:100%; background:#f28c38; border-radius:4px; transition:width .2s ease-out, background-color .3s ease-out; }
  .bar > div.full { background:var(--match); }
  .progress { display:flex; justify-content:space-between; margin:8px 0 24px; font-size:14px; line-height:20px; color:var(--text2); }
  .progress b { color:var(--text); font-weight:500; }
  .counts { display:flex; gap:24px; flex-wrap:wrap; margin-bottom:24px; font-size:14px; line-height:20px; color:var(--text2); }
  .counts span { display:inline-flex; align-items:center; gap:8px; }
  .counts b { color:var(--text); font-weight:500; font-size:16px; }
  .dot { width:8px; height:8px; border-radius:50%; flex:none; background:var(--text2); }
  @view-transition { navigation: auto; }
  /* Two tabs. Amber = needs a person, green = matched. The icon and the label say it too, not only the color. */
  .tabs { display:inline-flex; flex-wrap:wrap; gap:4px; padding:4px; background:var(--surface); border:1px solid var(--line); border-radius:12px; max-width:100%; margin-bottom:16px; }
  .tab { --c:var(--muted); display:inline-flex; align-items:center; gap:8px; border:0; background:none; color:var(--text2); padding:8px 16px; border-radius:8px; font-family:inherit; font-size:15px; line-height:20px; font-weight:500; cursor:pointer; transition:background-color .15s ease-out, color .15s ease-out, box-shadow .15s ease-out, transform .15s ease-out; }
  .tab.attention { --c:var(--accent); }
  .tab.matched { --c:var(--match); }
  .tab.all { --c:var(--text2); }
  .tab:hover { color:var(--text); }
  .tab:active { transform:scale(.98); }
  .tab .ico { display:inline-flex; align-items:center; justify-content:center; width:18px; height:18px; border:1.5px solid var(--c); border-radius:50%; color:var(--c); font-size:11px; line-height:1; font-weight:600; }
  .tab small { color:var(--muted); font-size:13px; }
  .tab.on { background:color-mix(in srgb, var(--c) 14%, var(--raised)); color:var(--text); box-shadow:inset 0 0 0 1px color-mix(in srgb, var(--c) 70%, transparent); }
  .tab.on .ico { background:var(--c); color:#111; }
  .tab.on small { color:var(--text); }
  @media (prefers-reduced-motion: reduce) { .tab { transition:none; } }
  .tools { display:flex; gap:8px; margin-bottom:16px; flex-wrap:wrap; }
  .hint { color:var(--text2); font-size:14px; line-height:20px; margin:0 0 16px; }
  .row { background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:16px 20px; margin-bottom:8px; }
  .row { transition:background-color .3s ease-out, border-color .3s ease-out; }
  .row.done { border-color:color-mix(in srgb, var(--match) 40%, var(--line)); background:color-mix(in srgb, var(--match) 8%, var(--surface)); }
  /* The icon says it too: ! = a person has to decide, check = confirmed. */
  .state { --c:var(--muted); flex:none; display:inline-flex; align-items:center; justify-content:center; width:24px; height:24px; border:1.5px solid var(--c); border-radius:50%; color:var(--c); font-size:13px; line-height:1; font-weight:600; }
  .state.warn { --c:var(--accent); }
  .state.ok { --c:var(--match); }
  .state svg { width:16px; height:16px; fill:none; stroke:currentColor; stroke-width:2; stroke-linecap:round; stroke-linejoin:round; }
  .state svg path { stroke-dasharray:20; }
  @keyframes ring { from { box-shadow:0 0 0 0 rgba(229,181,103,.6); } to { box-shadow:0 0 0 10px rgba(229,181,103,0); } }
  @keyframes tint { from { background:var(--surface); border-color:var(--line); } }
  @keyframes okpop { 0% { transform:scale(.7); } 60% { transform:scale(1.12); } 100% { transform:scale(1); } }
  @keyframes drawcheck { from { stroke-dashoffset:20; } to { stroke-dashoffset:0; } }
  .row.pulse .state.warn { animation:ring 1.2s ease-out 2; animation-delay:calc(var(--k) * 120ms); }
  .row.fresh { animation:tint .9s ease-out; }
  .row.fresh .state.ok { animation:okpop .4s ease-out; }
  .row.fresh .state.ok svg path { animation:drawcheck .45s ease-out .1s both; }
  @media (prefers-reduced-motion: reduce) { .row, .state, .state svg path { animation:none !important; transition:none !important; } }
  .top { display:flex; align-items:center; gap:16px; flex-wrap:wrap; }
  .name { font-size:18px; line-height:24px; font-weight:600; min-width:160px; }
  .badge { display:inline-flex; align-items:center; gap:8px; font-size:14px; color:var(--text2); }
  .target { color:var(--text2); font-size:14px; }
  .conf { display:flex; align-items:center; gap:8px; margin-left:auto; color:var(--muted); font-size:13px; }
  .conf-label { color:var(--muted); }
  .conf-pct { min-width:3ch; text-align:right; font-variant-numeric:tabular-nums; color:var(--text2); }
  .confnote { color:var(--text2); font-size:14px; line-height:20px; max-width:720px; margin:-8px 0 24px; text-wrap:pretty; }
  .meter { position:relative; width:96px; height:4px; background:var(--raised); border-radius:2px; }
  .meter i { position:absolute; left:0; top:0; height:100%; border-radius:2px; }
  .meter u { position:absolute; top:-4px; width:1px; height:12px; background:var(--text2); }
  .reason { color:var(--text2); font-size:14px; line-height:20px; margin:8px 0 0; }
  .ask { background:rgba(229,181,103,.08); border-left:2px solid var(--accent); border-radius:4px 8px 8px 4px; padding:12px 16px; margin-top:12px; }
  .ask small { display:block; color:var(--accent); font-size:13px; line-height:16px; margin-bottom:4px; }
  .propose { display:flex; align-items:center; gap:12px; margin-top:12px; flex-wrap:wrap; }
  .propose label { color:var(--text2); font-size:14px; }
  .actions { margin-top:12px; display:flex; gap:8px; align-items:center; flex-wrap:wrap; }
  button, select, input { font:inherit; font-size:14px; line-height:20px; border-radius:8px; border:1px solid var(--line); background:var(--raised); color:var(--text); padding:8px 12px; }
  button { cursor:pointer; transition:background-color .12s; }
  button:hover { background:#252a35; }
  button.primary { background:var(--text); color:#111; border-color:var(--text); font-weight:500; }
  button.primary:hover { background:#fff; }
  :focus-visible { outline:2px solid var(--accent); outline-offset:2px; }
  input[type=text] { min-width:240px; }
  .status { font-size:13px; color:var(--text2); }
  .mini { display:flex; align-items:center; gap:16px; padding:8px 20px; }
  .mini .name { font-size:16px; font-weight:500; min-width:200px; }
  .mini .actions { margin:0; }
  .empty { color:var(--text2); padding:32px 0; text-align:center; }
  footer { color:var(--muted); font-size:13px; line-height:20px; margin-top:32px; }
  @media (max-width: 700px) { body { padding:16px; } .conf { margin-left:0; } .mini { flex-wrap:wrap; } .mini .actions { margin-left:0; } }
</style>
</head>
<body>
<main>
  __BACK__
  <div class="kicker">Column mapping review</div>
  <h1 id="file"></h1>
  <div class="sub" id="sub"></div>
  <div class="bar"><div id="fill"></div></div>
  <div class="progress"><span id="count"></span><span id="left"></span></div>
  <div class="counts" id="counts"></div>
  <p class="confnote" id="confnote"></p>
  <div class="tabs" id="tabs"></div>
  <div id="list"></div>
  <div class="tools">
    <button class="primary" id="export">Export confirmed mapping (CSV)</button>
    <button id="reset">Start over</button>
  </div>
  <footer>The agent only proposes. Approve a row, or edit it. Your choices stay in this browser. All data in this report is made up.</footer>
</main>
<script>
const D = __DATA__;
const BUCKETS = {
  match: "fits an existing field",
  custom_field: "extra info, internal tracking only",
  new_field: "needs a real field that does not exist yet",
  new_feature: "an action with a side effect"
};
const KEY = "mapping-report:" + D.source_file + ":" + D.date;
let state = JSON.parse(localStorage.getItem(KEY) || "{}");   // column index -> {status, bucket, target_field, proposed_name}
let tab = "attention";
const editing = new Set();
const fresh = new Set();   // rows just approved or edited, so only they play the check animation
let intro = true;          // the attention pulse plays once, when the page opens
const NS = "http://www.w3.org/2000/svg";
function stateIcon(done) {
  const s = el("span", "state " + (done ? "ok" : "warn"));
  if (!done) { s.textContent = "!"; s.title = "A person has to decide"; return s; }
  const svg = document.createElementNS(NS, "svg"), path = document.createElementNS(NS, "path");
  svg.setAttribute("viewBox", "0 0 20 20"); path.setAttribute("d", "M5 10.5l3.2 3.2L15 7"); svg.append(path); s.append(svg); s.title = "Confirmed";
  return s;
}

const MODE_TEXT = { headers_only: "column names only", headers_plus_values: "names and sample values" };
const save = () => localStorage.setItem(KEY, JSON.stringify(state));
const set = (i, patch) => { state[i] = Object.assign({}, state[i] || {}, patch); save(); };
// A suggested name for a new field, from the client's column name.
const suggest = (n) => n.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "");
// The field list. The "Our fields" page can edit it; the edits are kept in this browser and the agent is not run again.
// Each field has an id (its original name), so a renamed field keeps working for rows that point to the old name.
const FIELD_KEY = "mapping-fields:v1";
function loadFields() {
  try { const s = JSON.parse(localStorage.getItem(FIELD_KEY)); if (s && Array.isArray(s.fields)) return s.fields; } catch (e) { /* use the original list */ }
  return D.fields.map((n) => ({ name: n, id: n, history: [] }));
}
const FIELDS = loadFields();
const fieldNames = () => FIELDS.map((f) => f.name);
function resolveField(n) {  // the field's name today, or null when it was removed
  const f = FIELDS.find((x) => x.name === n) || FIELDS.find((x) => x.id === n || (x.history || []).includes(n));
  return f ? f.name : null;
}
const savedTarget = (i) => {  // the field a "match" row points to, before looking it up in the list
  const s = state[i] || {}, bucket = s.bucket || D.columns[i].bucket;
  return bucket === "match" ? ("target_field" in s ? s.target_field : D.columns[i].target_field) : null;
};
const orphan = (i) => { const t = savedTarget(i); return !!t && resolveField(t) === null; };
const current = (i) => {
  // Confident matches start approved. Everything that needs a person starts pending.
  const c = Object.assign({ status: needsAttention(i) ? "pending" : "approved", bucket: D.columns[i].bucket, target_field: D.columns[i].target_field, proposed_name: null }, state[i]);
  if (c.proposed_name === null) c.proposed_name = suggest(D.columns[i].column_name);
  if (c.bucket === "match" && c.target_field) {
    const name = resolveField(c.target_field);
    if (name !== null) c.target_field = name;
    else { c.orphan = c.target_field; c.status = "pending"; }  // the field was removed, so an old approval no longer counts
  }
  return c;
};
// Where a row lives is decided by the agent's answer (and by a removed field), so rows do not jump around while you work.
const needsAttention = (i) => D.columns[i].bucket !== "match" || D.columns[i].needs_human || orphan(i);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const dot = (b) => { const d = el("span", "dot"); d.style.background = "var(--" + b + ")"; return d; };

// The field name for a column that is not a match: pick an existing schema field from the list,
// or choose "New field" and type a proposed name. With live = true every change is saved at once.
const NEW = "__new__";
function picker(i, c, live) {
  const wrap = el("span", "picker");
  const sel = el("select"); sel.setAttribute("aria-label", "Field name");
  sel.append(new Option("New field: type a name", NEW));
  fieldNames().forEach((f) => sel.append(new Option(f, f)));
  const inp = el("input"); inp.type = "text"; inp.placeholder = "Proposed field name"; inp.setAttribute("aria-label", "Proposed new field name");
  const existing = fieldNames().includes(c.proposed_name);
  sel.value = existing ? c.proposed_name : NEW;
  inp.value = existing ? suggest(D.columns[i].column_name) : c.proposed_name;
  const value = () => (sel.value === NEW ? inp.value.trim() || suggest(D.columns[i].column_name) : sel.value);
  const sync = () => { inp.style.display = sel.value === NEW ? "" : "none"; };
  sel.onchange = () => { sync(); if (live) set(i, { proposed_name: value() }); };
  inp.oninput = () => { if (live) set(i, { proposed_name: value() }); };  // no redraw, so typing keeps its place
  sync();
  wrap.append(sel, inp);
  return { node: wrap, value };
}

function editor(i, c, actions) {
  const bs = el("select"); Object.keys(BUCKETS).forEach((b) => bs.append(new Option(b + " - " + BUCKETS[b], b, false, b === c.bucket)));
  const fs = el("select"); fieldNames().forEach((f) => fs.append(new Option(f, f, false, f === c.target_field)));
  const pk = picker(i, c, false);
  const sync = () => { fs.style.display = bs.value === "match" ? "" : "none"; pk.node.style.display = bs.value === "match" ? "none" : ""; };
  bs.onchange = sync; sync();
  const ok = el("button", "primary", "Save change");
  ok.onclick = () => { set(i, { status: "edited", bucket: bs.value, target_field: bs.value === "match" ? fs.value : null, proposed_name: pk.value() }); editing.delete(i); fresh.add(i); render(); };
  const no = el("button", "", "Cancel"); no.onclick = () => { editing.delete(i); render(); };
  actions.append(bs, fs, pk.node, ok, no);
}

function buttons(i, c, actions) {
  if (c.status !== "approved") {
    const a = el("button", "primary", "Approve");
    a.onclick = () => { const k = current(i); set(i, { status: "approved", bucket: k.bucket, target_field: k.target_field, proposed_name: k.proposed_name }); fresh.add(i); render(); };  // read at click time, so a name typed a moment ago is kept
    actions.append(a);
  }
  const e = el("button", "", "Edit"); e.onclick = () => { editing.add(i); render(); };
  actions.append(e);
  if (c.status !== "pending") actions.append(el("span", "status", c.status === "approved" ? "Approved" : "Edited"));
}

function confidence(col) {
  const conf = el("div", "conf"), meter = el("div", "meter");
  const fill = el("i"); fill.style.width = (col.confidence * 100) + "%"; fill.style.background = col.confidence < D.confidence_limit ? "var(--low)" : "var(--ok)";
  const line = el("u"); line.style.left = (D.confidence_limit * 100) + "%";
  meter.append(fill, line);
  const pct = Math.round(col.confidence * 100) + "%";
  conf.title = "Confidence " + pct + ". The tick marks " + Math.round(D.confidence_limit * 100) + "%.";
  conf.append(el("span", "conf-label", "Confidence"), meter, el("span", "conf-pct", pct));
  return conf;
}

function attentionRow(i, c) {
  const col = D.columns[i];
  const done = c.status !== "pending";
  const row = el("div", "row" + (done ? " done" : (intro ? " pulse" : "")) + (fresh.has(i) ? " fresh" : "")); row.style.setProperty("--k", i);
  const top = el("div", "top");
  const badge = el("span", "badge"); badge.title = BUCKETS[c.bucket]; badge.append(dot(c.bucket), c.bucket);
  top.append(stateIcon(done), el("div", "name", col.column_name), badge, confidence(col));
  row.append(top, el("p", "reason", col.reason));
  if (col.needs_human && col.question) {
    const q = el("div", "ask"); q.append(el("small", "", "Ask the client"), el("div", "", col.question));
    row.append(q);
  }
  if (c.bucket !== "match" && !editing.has(i)) {
    const p = el("div", "propose");
    p.append(el("span", "", "Field name"), picker(i, c, true).node); row.append(p);
  } else if (c.orphan && !editing.has(i)) {
    const q = el("div", "ask"); q.append(el("small", "", "Field removed"), el("div", "", "\u201c" + c.orphan + "\u201d is not on your list of fields any more. Click Edit and pick another field."));
    row.append(q);
  } else if (c.bucket === "match" && c.target_field && !editing.has(i)) {
    row.append(el("p", "reason", "Goes to: " + c.target_field));
  }
  const actions = el("div", "actions");
  editing.has(i) ? editor(i, c, actions) : buttons(i, c, actions);
  row.append(actions);
  return row;
}

function matchedRow(i, c) {
  const col = D.columns[i];
  const done = c.status !== "pending";
  const row = el("div", "row mini" + (done ? " done" : "") + (fresh.has(i) ? " fresh" : ""));
  row.append(stateIcon(done), el("div", "name", col.column_name), el("span", "target", "\u2192 " + c.target_field), confidence(col));
  const actions = el("div", "actions");
  editing.has(i) ? editor(i, c, actions) : buttons(i, c, actions);
  row.append(actions);
  return row;
}

function render() {
  const total = D.columns.length;
  const idx = D.columns.map((_, i) => i);
  const cur = idx.map(current);
  const groups = { attention: idx.filter(needsAttention), matched: idx.filter((i) => !needsAttention(i)), all: idx };
  const open = (g) => groups[g].filter((i) => cur[i].status === "pending").length;
  const reviewed = groups.attention.length - open("attention");   // progress is about the rows that need a person
  const need = groups.attention.length;

  document.getElementById("file").textContent = D.display_name;
  document.title = D.display_name + " \u00b7 column mapping review";
  document.getElementById("confnote").textContent = "Confidence is how sure the model says it is. It is not a measured accuracy. The tick on each bar marks " + Math.round(D.confidence_limit * 100) + "%: below it a person is asked, and the model can also ask at a higher value.";
  document.getElementById("sub").textContent = D.source_file + " \u00b7 saved result from " + D.date.slice(0, 10) + " \u00b7 " + D.engine + " (" + D.model_name + ") \u00b7 " + MODE_TEXT[D.mode] + " \u00b7 " + total + " columns";
  document.getElementById("fill").style.width = (need ? 100 * reviewed / need : 100) + "%";
  document.getElementById("fill").classList.toggle("full", reviewed === need);  // orange while work is left, green when done
  const count = document.getElementById("count"); count.replaceChildren(); const b = el("b", "", reviewed + " of " + need); count.append(b, " needing attention reviewed");
  document.getElementById("left").textContent = open("attention") ? open("attention") + " to decide" : "Nothing left to decide";

  const counts = document.getElementById("counts"); counts.replaceChildren();
  for (const k of Object.keys(BUCKETS)) { const s = el("span"); s.title = BUCKETS[k]; s.append(dot(k), el("b", "", cur.filter((c) => c.bucket === k).length), k); counts.append(s); }

  const tabs = document.getElementById("tabs"); tabs.replaceChildren();
  [["attention", "Needs attention", "!"], ["matched", "Matched", "\u2713"], ["all", "All", "\u2261"]].forEach(([id, label, icon]) => {
    const t = el("button", "tab " + id + (tab === id ? " on" : "")); t.setAttribute("aria-pressed", String(tab === id));
    t.append(el("span", "ico", icon), el("span", "", label), el("small", "", id === "all" ? groups.all.length + " columns" : open(id) ? open(id) + " open" : groups[id].length + " approved"));
    t.onclick = () => { tab = id; render(); }; tabs.append(t);
  });

  const list = document.getElementById("list"); list.replaceChildren();
  if (tab === "matched") {
    list.append(el("p", "hint", "These columns fit an existing field and the agent was confident, so they start approved. Use Edit if one is wrong."));
  } else if (tab === "all") {
    list.append(el("p", "hint", "Every column of the client's sheet, in the same order. Amber rows need a person, green rows are confirmed."));
  } else {
    list.append(el("p", "hint", "These need a person: no matching field, or the agent was unsure. Answer the question, then approve or edit. For a new field, type the name you propose."));
  }
  if (!groups[tab].length) list.append(el("div", "empty", "Nothing here."));
  groups[tab].forEach((i) => list.append(tab === "matched" || (tab === "all" && !needsAttention(i)) ? matchedRow(i, cur[i]) : attentionRow(i, cur[i])));
  fresh.clear(); intro = false;
}

function csvCell(v) { v = v == null ? "" : String(v); return /[",\n]/.test(v) ? '"' + v.replaceAll('"', '""') + '"' : v; }
document.getElementById("export").onclick = () => {
  const lines = [["client_column", "bucket", "target_field", "proposed_name", "status", "agent_confidence"].join(",")];
  D.columns.forEach((col, i) => { const c = current(i); lines.push([col.column_name, c.bucket, c.target_field, c.bucket === "match" ? "" : c.proposed_name, c.status, col.confidence].map(csvCell).join(",")); });
  const blob = new Blob(["\ufeff" + lines.join("\n")], { type: "text/csv;charset=utf-8" });
  const a = document.createElement("a"); a.href = URL.createObjectURL(blob);
  a.download = D.source_file.replace(/\.[^.]+$/, "") + "_confirmed_mapping.csv"; a.click();
};
document.getElementById("reset").onclick = () => { if (confirm("Forget all approvals and edits?")) { state = {}; save(); render(); } };
render();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if sys.argv[1:2] == ["--site"]:
        # make_report.py --site [results folder] [output folder]
        results = sys.argv[2] if len(sys.argv) > 2 else FOLDER / "results" / "claude_ctx_default_headers_only_v2" / "run_1"
        try:
            print("Start page written:", write_site(results, sys.argv[3] if len(sys.argv) > 3 else FOLDER / "docs"))
        except (OSError, ValueError, KeyError) as error:
            sys.exit(f"Stopped: {error}")
        sys.exit(0)
    if len(sys.argv) not in (2, 3):
        sys.exit("Use: make_report.py <saved result file> [output.html]   or   make_report.py --site")
    try:
        print("Report written:", write_report(json.loads(Path(sys.argv[1]).read_text(encoding="utf-8")), sys.argv[2] if len(sys.argv) == 3 else None))
    except (OSError, ValueError, KeyError) as error:
        sys.exit(f"Stopped: {error}")

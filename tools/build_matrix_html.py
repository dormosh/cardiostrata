#!/usr/bin/env python3
"""Render docs/audit/esc-calculator-matrix-2026-10.md as a self-contained HTML report.

Parses the verified markdown rather than re-authoring it, so the HTML cannot drift
from the audited source. Theme tokens follow byteshape.com's design system; the
accent palette is derived from escardio.org brand colours and is user-adjustable.
"""
from __future__ import annotations
import html as html_mod
import pathlib
import re
import sys

# Anchored to the repository, not to the working directory: CI, the test suite and a
# human in `tools/` all run this file, and a relative path makes the committed page
# depend on where the command happened to start.
ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "docs/audit/esc-calculator-matrix-2026-10.md"
OUT = ROOT / "docs/audit/esc-calculator-matrix-2026-10.html"

# ---------------------------------------------------------------- inline markdown
def inline(text: str) -> str:
    """Escape, then apply the small inline subset used in the source doc."""
    out = html_mod.escape(text)
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", out)
    out = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", out)
    return out

# ---------------------------------------------------------------- table parsing
ROW = re.compile(r"^\|(.+)\|\s*$")

def parse_table(lines: list[str], i: int):
    """Return (headers, rows, next_index) for a github table starting at lines[i]."""
    headers = [c.strip() for c in ROW.match(lines[i]).group(1).split("|")]
    i += 2  # separator
    rows = []
    while i < len(lines) and ROW.match(lines[i]):
        cells = [c.strip() for c in ROW.match(lines[i]).group(1).split("|")]
        # pad short rows so the grid never breaks
        cells += [""] * (len(headers) - len(cells))
        rows.append(cells[: len(headers)])
        i += 1
    return headers, rows, i

def parse_section(body: str):
    """Yield ('p', text) and ('table', headers, rows) blocks in document order."""
    blocks, lines, i = [], body.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if ROW.match(ln) and i + 1 < len(lines) and re.match(r"^\|[\s:|-]+\|\s*$", lines[i + 1]):
            headers, rows, i = parse_table(lines, i)
            blocks.append(("table", headers, rows))
            continue
        if ln.strip():
            blocks.append(("p", ln.strip()))
        i += 1
    return blocks

CHANGE_MARK = "\u27e6chg\u27e7"  # ⟦chg⟧ — marks a cell the verification pass corrected


def render_table(headers: list[str], rows: list[list[str]], num: str) -> str:
    thead = "".join(f"<th>{inline(h)}</th>" for h in headers)
    body = []
    for r in rows:
        tds = []
        for c in r:
            classes = []
            low = c.lower().lstrip("* ")
            if low.startswith("yes"):
                classes.append("v-ok")
            elif low.startswith(("no ", "no-", "no—", "no ")) or re.match(r"^\*\*no", c):
                classes.append("v-no")
            elif re.match(r"^\*\*(partly|half|thresholds yes)", c, re.I):
                classes.append("v-part")
            if CHANGE_MARK in c:
                classes.append("v-chg")
                c = c.replace(CHANGE_MARK, "").strip()
            cls = f' class="{" ".join(classes)}"' if classes else ""
            tds.append(f"<td{cls}>{inline(c)}</td>")
        key = re.sub(r"[^a-z0-9]", "", r[0].strip("`")).lower()
        body.append("<tr data-key=\"" + html_mod.escape(key) + "\">" + "".join(tds) + "</tr>")
    return (
        f'<div class="table-wrap"><table class="grid" id="tbl-{num}">'
        f"<thead><tr>{thead}</tr></thead><tbody>{''.join(body)}</tbody></table></div>"
    )

# ---------------------------------------------------------------- stats
def classify_bands(rows: list[list[str]]) -> dict[str, list[str]]:
    """Bucket every §B row by how well ESC grounds its bands.

    Total by construction: a cell that matches no prefix raises instead of being
    skipped. The 2026-10-14 stat bar counted 11 + 5 + 16 = 32 for 33 calculators
    because `reveal2`'s "**Bands no; actions yes**" matched none of the three
    prefixes it keyed on, and nothing noticed.
    """
    buckets: dict[str, list[str]] = {"fully": [], "partial": [], "none": []}
    for row in rows:
        cell = (row[1] if len(row) > 1 else "").strip()
        code = row[0].strip()
        if cell.startswith("**Yes"):
            buckets["fully"].append(code)
        elif cell.startswith(("**Half", "**Partly", "**Thresholds yes", "**Bands no; actions yes")):
            buckets["partial"].append(code)
        elif cell.startswith("**No"):
            buckets["none"].append(code)
        else:
            raise ValueError(
                f"unclassified band cell for {code or row[0]!r}: {cell!r} — "
                "add it to a bucket in classify_bands rather than letting it vanish"
            )
    return buckets


def count_band_conflicts(rows: list[list[str]]) -> int:
    """Rows where ESC *does* publish a band and the code's ladder disagrees.

    An absence and a disagreement are different findings; `khorana` is the second.
    """
    return sum(1 for row in rows if "contradicts" in (row[1] if len(row) > 1 else ""))


def stats(sections: dict) -> str:
    def first_rows(code):
        ts = sections.get(code, {}).get("tables", [])
        return ts[0][1] if ts else []
    a = first_rows("A")
    b = first_rows("B")
    def col(rows, idx, pred):
        return sum(1 for r in rows if len(r) > idx and pred(r[idx]))
    endorsed = col(a, 6, lambda c: c.lower().startswith("**endorsed"))
    mentioned = col(a, 6, lambda c: "mentioned" in c.lower() and not c.lower().startswith("**endorsed"))
    split = col(a, 6, lambda c: c.lower().startswith("**split"))
    if endorsed + mentioned + split != len(a):
        raise ValueError(
            f"§A endorsement column partitions {endorsed + mentioned + split} of "
            f"{len(a)} rows; add a bucket in stats() rather than undercounting"
        )
    buckets = classify_bands(b)
    conflicts = count_band_conflicts(b)
    conflict_note = f" ({conflicts} conflict)" if conflicts else ""
    return (
        f'<div class="stats">'
        f'<div class="stat"><span class="stat-n">{len(a)}</span><span class="stat-l">calculators</span></div>'
        f'<div class="stat"><span class="stat-n">{endorsed}</span><span class="stat-l">ESC-endorsed</span></div>'
        f'<div class="stat"><span class="stat-n">{mentioned}</span><span class="stat-l">mentioned only</span></div>'
        f'<div class="stat"><span class="stat-n">{split}</span><span class="stat-l">split verdicts</span></div>'
        f'<div class="stat"><span class="stat-n">{len(buckets["fully"])}</span><span class="stat-l">bands fully grounded</span></div>'
        f'<div class="stat"><span class="stat-n">{len(buckets["partial"])}</span><span class="stat-l">partially grounded</span></div>'
        f'<div class="stat"><span class="stat-n">{len(buckets["none"])}</span><span class="stat-l">no ESC bands{conflict_note}</span></div>'
        f"</div>"
    )

# ---------------------------------------------------------------- main
def split_sections(md: str) -> dict:
    """Split the markdown into its §-sections, in document order.

    Any single upper-case letter after `§` is a section, so a verification log
    (`§V`) is picked up alongside A–G rather than needing its own plumbing.
    """
    parts = re.split(r"^## (§[A-Z][^\n]*)$", md, flags=re.M)
    sections: dict[str, dict] = {}
    for j in range(1, len(parts), 2):
        name = parts[j].strip()
        blocks = parse_section(parts[j + 1])
        code = name.split()[0].lstrip("\u00a7")
        sections[code] = {"name": name, "blocks": blocks,
                          "tables": [b[1:] for b in blocks if b[0] == "table"]}
    return sections


def main() -> int:
    if not SRC.exists():
        print(f"missing {SRC}", file=sys.stderr)
        return 1
    md = SRC.read_text()

    # title + lead
    title = re.search(r"^# (.+)$", md, re.M).group(1)
    lead = re.search(r"^\*\*Generated\*\*:.*$", md, re.M)
    lead_txt = lead.group(0) if lead else ""

    # split into §-sections
    sections = split_sections(md)
    order = list(sections)

    # body html
    out = []
    out.append(f'<p class="lead">{inline(lead_txt.replace("**Generated**","Generated"))}</p>')
    out.append(stats(sections))
    for code in order:
        s = sections[code]
        out.append(f'<section id="sec-{code.lower()}"><h2>{inline(s["name"])}</h2>')
        for blk in s["blocks"]:
            if blk[0] == "p":
                txt = blk[1]
                if txt.startswith("*") and txt.endswith("*"):
                    out.append(f'<p class="note">{inline(txt)}</p>')
                elif txt.startswith("- "):
                    out.append(f'<p class="li">{inline(txt[2:])}</p>')
                else:
                    out.append(f"<p>{inline(txt)}</p>")
            else:
                out.append(render_table(blk[1], blk[2], code.lower()))
        out.append("</section>")

    nav = "".join(
        f'<a href="#sec-{c.lower()}">{inline(sections[c]["name"])}</a>' for c in order
    )

    page = TEMPLATE.replace("{{TITLE}}", html_mod.escape(title)) \
                   .replace("{{BODY}}", "\n".join(out)) \
                   .replace("{{NAV}}", nav)
    # The HTML is the published form of the matrix, and it is downstream of the code
    # like every other reader-facing document in this repo. `--check` is what CI runs:
    # a regenerated page that differs from the committed one means the markdown moved
    # and the page did not.
    if "--check" in sys.argv[1:]:
        if OUT.exists() and OUT.read_text() == page:
            print(f"{OUT} is current ({len(page):,} bytes)")
            return 0
        print(f"{OUT} is stale; run python tools/build_matrix_html.py", file=sys.stderr)
        return 1
    OUT.write_text(page)
    print(f"wrote {OUT} ({len(page):,} bytes)")
    print(f"sections: {order}")
    for c in order:
        print(f"  {c}: {len(sections[c]['tables'])} table(s), "
              f"{sum(len(t[1]) for t in sections[c]['tables'])} rows")
    return 0

TEMPLATE = r"""<!DOCTYPE html>
<html lang="en" data-accent="esc-red">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{TITLE}}</title>
<meta name="color-scheme" content="dark">
<style>
/* ── tokens: byteshape.com design system ─────────────────────────────── */
:root{
  --bg:#000; --bg-raise:#0a0c10; --surface:#0d1016; --surface-2:#11151c; --surface-3:#161b24;
  --line:rgba(255,255,255,.12); --line-strong:rgba(255,255,255,.20);
  --text:#e9edf4; --text-2:#a5adbb; --text-3:#79828f; --on-accent:#fff;
  --font-sans:"Inter",system-ui,-apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
  --font-mono:"JetBrains Mono",ui-monospace,SFMono-Regular,"SF Mono",Menlo,Consolas,monospace;
  --fs-display:clamp(2.3rem,1.35rem + 4.1vw,3.95rem);
  --fs-h2:clamp(1.6rem,1.15rem + 1.9vw,2.4rem);
  --fs-h3:clamp(1.08rem,1rem + .42vw,1.32rem);
  --fs-lead:clamp(1.03rem,.97rem + .42vw,1.22rem);
  --fs-sm:.875rem; --fs-xs:.785rem; --fs-eyebrow:.72rem;
  --lh-tight:1.06; --lh-head:1.18; --lh-body:1.62;
  --container:1400px; --gutter:clamp(20px,4vw,40px);
  --section-y:clamp(48px,6vw,88px); --flow:clamp(16px,1.4vw,18px);
  --radius-sm:5px; --radius:10px; --radius-lg:14px; --radius-pill:999px;
  --shadow:0 10px 30px rgba(0,0,0,.38); --shadow-lift:0 18px 44px rgba(0,0,0,.48);
  --ease:cubic-bezier(.22,.61,.36,1);
}
/* ── accent palettes: inspired by escardio.org brand colours ─────────── */
[data-accent="esc-red"]    { --accent:#ae1022; --accent-bright:#e23246; --accent-deep:#881421; }
[data-accent="burgundy"]   { --accent:#881421; --accent-bright:#c0364a; --accent-deep:#5f0e18; }
[data-accent="clinical"]   { --accent:#0d6efd; --accent-bright:#6ea8fe; --accent-deep:#0a4bb5; }
[data-accent="teal"]       { --accent:#09b6b3; --accent-bright:#25cff2; --accent-deep:#068381; }
[data-accent="amber"]      { --accent:#ffc720; --accent-bright:#ffda6a; --accent-deep:#c8960a; --on-accent:#1a1400; }
[data-accent="custom"]     { --accent:var(--custom,#ae1022); --accent-bright:color-mix(in srgb,var(--custom,#ae1022) 62%,#fff);
                             --accent-deep:color-mix(in srgb,var(--custom,#ae1022) 78%,#000); }
:root{ --accent-soft:color-mix(in srgb,var(--accent) 13%,transparent);
       --accent-line:color-mix(in srgb,var(--accent) 38%,transparent); }

*{box-sizing:border-box}
html{scroll-behavior:smooth}
body{margin:0;background:var(--bg);color:var(--text);font-family:var(--font-sans);
  font-size:1rem;line-height:var(--lh-body);-webkit-font-smoothing:antialiased}
.wrap{max-width:var(--container);margin:0 auto;padding:0 var(--gutter)}

/* header */
header.top{padding:clamp(40px,6vw,76px) 0 28px;border-bottom:1px solid var(--line);
  background:linear-gradient(180deg,color-mix(in srgb,var(--accent) 9%,transparent),transparent 70%)}
.eyebrow{font-size:var(--fs-eyebrow);letter-spacing:.14em;text-transform:uppercase;
  color:var(--accent-bright);font-weight:600;margin:0 0 .8rem}
h1{font-size:var(--fs-display);line-height:var(--lh-tight);letter-spacing:-.025em;
  margin:0 0 1rem;font-weight:700;max-width:20ch}
.lead{font-size:var(--fs-lead);color:var(--text-2);max-width:70ch;margin:0}
.lead code{color:var(--text)}

/* theme control */
.themebar{display:flex;flex-wrap:wrap;gap:.55rem;align-items:center;
  margin-top:1.6rem;padding:.85rem 1rem;background:var(--surface);
  border:1px solid var(--line);border-radius:var(--radius-lg)}
.themebar .lbl{font-size:var(--fs-xs);color:var(--text-3);text-transform:uppercase;
  letter-spacing:.1em;margin-right:.3rem}
.sw{display:inline-flex;align-items:center;gap:.4rem;padding:.34rem .7rem .34rem .5rem;
  border:1px solid var(--line);border-radius:var(--radius-pill);background:var(--surface-2);
  color:var(--text-2);font:inherit;font-size:var(--fs-xs);cursor:pointer;
  transition:border-color .18s var(--ease),color .18s var(--ease),transform .18s var(--ease)}
.sw:hover{transform:translateY(-1px);border-color:var(--line-strong);color:var(--text)}
.sw[aria-pressed="true"]{border-color:var(--accent-line);color:var(--text);
  background:var(--accent-soft)}
.sw i{width:14px;height:14px;border-radius:50%;display:inline-block;
  box-shadow:0 0 0 1px rgba(255,255,255,.22)}
.sw input[type=color]{width:26px;height:22px;padding:0;border:1px solid var(--line);
  border-radius:var(--radius-sm);background:transparent;cursor:pointer}

/* stats */
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(140px,1fr));gap:.7rem;
  margin:1.6rem 0 0}
.stat{background:linear-gradient(180deg,var(--accent-soft),rgba(255,255,255,.02));
  border:1px solid var(--line);border-radius:var(--radius-lg);padding:.9rem 1rem}
.stat-n{display:block;font-family:var(--font-mono);font-size:1.75rem;font-weight:600;
  color:var(--accent-bright);line-height:1.1}
.stat-l{display:block;font-size:var(--fs-xs);color:var(--text-3);margin-top:.25rem}

/* nav */
nav.toc{position:sticky;top:0;z-index:20;background:rgba(10,12,16,.86);
  backdrop-filter:blur(12px);border-bottom:1px solid var(--line);padding:.6rem 0}
nav.toc .wrap{display:flex;gap:.4rem;flex-wrap:wrap}
nav.toc a{font-size:var(--fs-xs);color:var(--text-2);text-decoration:none;
  padding:.32rem .7rem;border-radius:var(--radius-pill);border:1px solid transparent;
  transition:color .18s var(--ease),background .18s var(--ease)}
nav.toc a:hover{color:var(--text);background:var(--surface-2);border-color:var(--line)}

/* sections */
section{padding:var(--section-y) 0;border-bottom:1px solid var(--line);scroll-margin-top:64px}
h2{font-size:var(--fs-h2);line-height:var(--lh-head);letter-spacing:-.02em;margin:0 0 1rem;font-weight:650}
h2 code{font-size:.72em;color:var(--text-3);font-family:var(--font-mono)}
p{margin:0 0 .8rem;max-width:82ch}
p.note{font-size:var(--fs-sm);color:var(--text-3)}
p.li{padding-left:1.1rem;position:relative;font-size:var(--fs-sm);color:var(--text-2)}
p.li::before{content:"–";position:absolute;left:0;color:var(--accent-bright)}

/* filter */
.filter{display:flex;gap:.6rem;align-items:center;margin:0 0 .9rem;flex-wrap:wrap}
.filter input{font:inherit;font-size:var(--fs-sm);padding:.5rem .8rem;border-radius:var(--radius);
  background:var(--surface-2);border:1px solid var(--line);color:var(--text);min-width:240px}
.filter input:focus{outline:none;border-color:var(--accent-line)}
.filter .count{font-size:var(--fs-xs);color:var(--text-3);font-family:var(--font-mono)}

/* tables */
.table-wrap{overflow-x:auto;border:1px solid var(--line);border-radius:var(--radius-lg);
  background:var(--surface);box-shadow:var(--shadow);margin-bottom:1.2rem}
table.grid{border-collapse:separate;border-spacing:0;width:100%;font-size:var(--fs-sm);min-width:920px}
table.grid th{position:sticky;top:0;z-index:2;background:var(--surface-3);color:var(--text);
  text-align:left;font-weight:600;font-size:var(--fs-xs);letter-spacing:.03em;
  padding:.7rem .8rem;border-bottom:1px solid var(--line-strong);white-space:nowrap}
table.grid td{padding:.66rem .8rem;border-bottom:1px solid var(--line);
  vertical-align:top;color:var(--text-2);line-height:1.5}
table.grid tbody tr:last-child td{border-bottom:0}
table.grid tbody tr:hover td{background:var(--surface-2)}
table.grid td:first-child{color:var(--text);font-weight:550;
  position:sticky;left:0;background:var(--surface);z-index:1;min-width:132px}
table.grid tbody tr:hover td:first-child{background:var(--surface-2)}
table.grid code{font-family:var(--font-mono);font-size:.86em;color:var(--accent-bright);
  background:var(--accent-soft);padding:.08em .34em;border-radius:var(--radius-sm);
  white-space:nowrap}
table.grid strong{color:var(--text);font-weight:600}
table.grid em{color:var(--text-2);font-style:italic}
/* verdict colouring */
td strong:first-child{border-left:2px solid transparent;padding-left:.35rem}
.v-ok strong{color:#75b798}
.v-no strong{color:#e23246}
.v-part strong{color:#ffc720}
/* cells the verification pass corrected (⟦chg⟧ in the markdown) */
td.v-chg{background:color-mix(in srgb,var(--accent) 9%,transparent);
  box-shadow:inset 2px 0 0 var(--accent-bright)}
td.v-chg::before{content:"\25C6 ";color:var(--accent-bright);font-size:.85em}

/* prose sections */
section p + p{margin-top:.6rem}
section ol{padding-left:1.3rem} section ol li{margin-bottom:.7rem;color:var(--text-2)}
section ol li code{font-family:var(--font-mono);font-size:.86em;color:var(--accent-bright);
  background:var(--accent-soft);padding:.08em .34em;border-radius:var(--radius-sm)}

footer{padding:2.4rem 0 3.4rem;color:var(--text-3);font-size:var(--fs-xs)}
footer code{font-family:var(--font-mono);color:var(--text-2)}
@media (max-width:760px){
  table.grid{min-width:760px}
  h1{max-width:none}
}
@media print{
  :root{--bg:#fff;--surface:#fff;--surface-2:#fff;--surface-3:#f2f2f2;--text:#111;--text-2:#333;--text-3:#555;
        --line:rgba(0,0,0,.18);--line-strong:rgba(0,0,0,.3)}
  nav.toc,.themebar,.filter{display:none}
  .table-wrap{overflow:visible;box-shadow:none}
}
</style>
</head>
<body>
<header class="top"><div class="wrap">
  <p class="eyebrow">ESC grounding audit · calculator matrix</p>
  <h1>{{TITLE}}</h1>
  <div class="themebar" role="group" aria-label="Accent colour">
    <span class="lbl">Accent</span>
    <button class="sw" data-p="esc-red"    aria-pressed="true"><i style="background:#ae1022"></i>ESC red</button>
    <button class="sw" data-p="burgundy"   aria-pressed="false"><i style="background:#881421"></i>Burgundy</button>
    <button class="sw" data-p="clinical"   aria-pressed="false"><i style="background:#0d6efd"></i>Clinical blue</button>
    <button class="sw" data-p="teal"       aria-pressed="false"><i style="background:#09b6b3"></i>Teal</button>
    <button class="sw" data-p="amber"      aria-pressed="false"><i style="background:#ffc720"></i>Amber</button>
    <button class="sw" data-p="custom"     aria-pressed="false"><input type="color" id="cpick" value="#ae1022" aria-label="Custom accent colour">Custom</button>
  </div>
</div></header>

<nav class="toc"><div class="wrap">{{NAV}}</div></nav>

<main class="wrap">
{{BODY}}
</main>

<footer><div class="wrap">
  <p>Self-contained report — no external requests. Rendered from
  <code>docs/audit/esc-calculator-matrix-2026-10.md</code> by <code>tools/build_matrix_html.py</code>;
  regenerate with <code>python3 tools/build_matrix_html.py</code>.</p>
  <p>Design tokens follow the byteshape.com system. Accent palettes are drawn from
  <code>escardio.org</code> brand colours (<code>--primary #ae1022</code>, footer accent <code>#881421</code>).</p>
</div></footer>

<script>
(function(){
  var root=document.documentElement, KEY='crisk-matrix-accent';
  function set(p,hex){
    root.setAttribute('data-accent',p);
    if(p==='custom'&&hex) root.style.setProperty('--custom',hex);
    document.querySelectorAll('.sw').forEach(function(b){
      b.setAttribute('aria-pressed', String(b.dataset.p===p));
    });
    try{localStorage.setItem(KEY,JSON.stringify({p:p,hex:hex||''}));}catch(e){}
  }
  document.querySelectorAll('.sw').forEach(function(b){
    b.addEventListener('click',function(){
      var c=b.querySelector('input[type=color]');
      set(b.dataset.p, b.dataset.p==='custom' ? (c?c.value:'#ae1022') : null);
    });
  });
  var cp=document.getElementById('cpick');
  if(cp) cp.addEventListener('input',function(){set('custom',cp.value);});
  try{
    var s=JSON.parse(localStorage.getItem(KEY)||'null');
    if(s&&s.p){ if(s.hex&&cp)cp.value=s.hex; set(s.p,s.hex||null); }
  }catch(e){}

  // per-table filter
  document.querySelectorAll('section').forEach(function(sec){
    var tables=sec.querySelectorAll('table.grid'); if(!tables.length) return;
    var bar=document.createElement('div'); bar.className='filter';
    var inp=document.createElement('input'); inp.type='search';
    inp.placeholder='Filter '+sec.querySelector('h2').textContent.trim()+'…';
    inp.setAttribute('aria-label','Filter table');
    var cnt=document.createElement('span'); cnt.className='count';
    bar.appendChild(inp); bar.appendChild(cnt);
    sec.insertBefore(bar, tables[0].parentNode);
    function upd(){
      var q=inp.value.trim().toLowerCase(), shown=0;
      tables.forEach(function(t){
        t.querySelectorAll('tbody tr').forEach(function(tr){
          var hit=!q||tr.textContent.toLowerCase().indexOf(q)>-1;
          tr.style.display=hit?'':'none'; if(hit)shown++;
        });
      });
      cnt.textContent=q?shown+' rows':'all rows';
    }
    inp.addEventListener('input',upd); upd();
  });
})();
</script>
</body></html>
"""

if __name__ == "__main__":
    sys.exit(main())

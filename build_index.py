#!/usr/bin/env python3
"""Build index.html from user's UI file, replacing sample booksData with real book shells.
Design/CSS/layout untouched. Data loads lazily via integration.js."""
import json, re, collections, pathlib
root = pathlib.Path(__file__).parent
src = pathlib.Path.home() / "workspace/user/files/fix_duplicate_const_restore_openankiview__1.html"
html = src.read_text(encoding="utf-8")

META = {
 "yosou":      dict(titleJp="日本語能力試験N1 予想問題集［改訂版］", titleShort="予想問題集 N1", skillVi="Tổng hợp", skillJp="総合", skillCategory="grammar", coverTone="#2B3A4A", coverAccent="#E4E9EF", kanjiMark="予想"),
 "20nichi":    dict(titleJp="日本語能力試験 20日で合格 N1 文字・語彙・文法", titleShort="20日で合格 N1", skillVi="Từ vựng · Ngữ pháp", skillJp="文字・語彙・文法", skillCategory="vocab", coverTone="#7A4A21", coverAccent="#F3E7D3", kanjiMark="20日"),
 "shinkanzen": dict(titleJp="新完全マスター文法 日本語能力試験N1", titleShort="新完全マスター文法 N1", skillVi="Ngữ pháp", skillJp="文法", skillCategory="grammar", coverTone="#192B52", coverAccent="#D8E1EE", kanjiMark="N1文法"),
 "129":        dict(titleJp="129新日本语能力考试 N1 语法练习篇", titleShort="129 N1 文法練習", skillVi="Ngữ pháp", skillJp="文法", skillCategory="grammar", coverTone="#5B2A4A", coverAccent="#EFE0EA", kanjiMark="129"),
 "powerdrill": dict(titleJp="日本語パワードリル N1 文法", titleShort="パワードリル N1 文法", skillVi="Ngữ pháp", skillJp="文法", skillCategory="grammar", coverTone="#14532D", coverAccent="#DCFCE7", kanjiMark="文法"),
 "tettei":     dict(titleJp="日本語能力試験 徹底トレーニング N1 文字・語彙", titleShort="徹底トレーニング N1 語彙", skillVi="Từ vựng", skillJp="文字・語彙", skillCategory="vocab", coverTone="#1E4A6B", coverAccent="#FFF6D6", kanjiMark="語彙"),
}
books = []
for slug, meta in META.items():
    data = json.loads((root / "data" / f"{slug}.json").read_text(encoding="utf-8"))
    lessons, seen = [], {}
    for q in data["quiz"]:
        if q["lesson"] not in seen:
            seen[q["lesson"]] = {"id": f"{slug}::{q['lesson']}", "num": q["lesson"], "name": q["lesson"],
                                 "status": "not-started", "theory": None, "questions": [], "qcount": 0}
            lessons.append(seen[q["lesson"]])
        seen[q["lesson"]]["qcount"] += 1
    books.append({"id": slug, "level": "N1", "hasTheory": False, "lessons": lessons, **meta})

# replace sample booksData array (const booksData = [ ... ]; before let currentLang)
start = html.index("const booksData = [")
end = html.index("let currentLang")
shell = "const booksData = " + json.dumps(books, ensure_ascii=False) + ";\n\n    "
html = html[:start] + shell + html[end:]

# neutral demo session/stats
html = html.replace("let totalSolvedCount = 148;", "let totalSolvedCount = 0;")
html = re.sub(r"let activeSession = \{.*?\n    \};",
  "let activeSession = { bookId:'tettei', lessonId:null, mode:'lesson', bookTitle:'徹底トレーニング N1 文字・語彙', lessonTitle:'', level:'N1', skillVi:'Từ vựng', skillJp:'文字・語彙', done:0, total:0, timeVi:'', timeJp:'' };",
  html, count=1, flags=re.S)
html = html.replace('<span id="stat-total-solved">148</span>', '<span id="stat-total-solved">0</span>')

# vocab skill filter pill (same classes as siblings)
pill = """<button onclick="filterSkills('vocab')" data-skill="vocab" class="skill-pill px-3 py-1 rounded-lg text-xs font-medium bg-shiro text-hai hover:text-sumi border border-suna transition-all cursor-pointer shrink-0">語彙</button>
          """
anchor = "<button onclick=\"filterSkills('reading')\""
html = html.replace(anchor, pill + anchor, 1)

# --- UI comfort tweaks (2026-12-22): softer surfaces + wider containers kept;
# type rebalanced to ONE scale, only slightly above original (user: previous
# enlargement too big; reading passage vs reading question too far apart).
# Scale: base 1.02 / instruction .90 / badges .82 / choices 1.10 /
# passage 17px default, slider 14-28px / reading-Q passage+3 / quiz-Q 1.32. ---
html = html.replace("gofun: '#F7F9FC'", "gofun: '#EAF0F8'")       # deeper page bg
html = html.replace("shiro: '#FFFFFF'", "shiro: '#FBFCFE'")       # off-white cards
html = html.replace("washiWarm: '#F0F4FA'", "washiWarm: '#E6EDF7'")
html = html.replace("suna: '#D8E1EE'", "suna: '#CBD8EA'")         # softer/deeper border
html = html.replace("background-color: #F7F9FC;", "background-color: #EAF0F8;")

UI_TWEAKS = """
    /* === Balanced type scale (slightly above original) + softer whites === */
    body { font-size: 1.02rem; }
    .text-xs { font-size: 0.78rem; }
    .text-sm { font-size: 0.9rem; }
    .text-base { font-size: 1.02rem; }
    .text-lg { font-size: 1.12rem; }
    .text-xl { font-size: 1.25rem; }
    .text-2xl { font-size: 1.45rem; }
    .text-3xl { font-size: 1.8rem; }
    .text-4xl { font-size: 2.2rem; }
    .text-5xl { font-size: 2.7rem; }
    .text-\\[10px\\] { font-size: 0.72rem; }
    .text-\\[11px\\] { font-size: 0.78rem; }

    /* Wider containers: use the screen instead of floating in it */
    .max-w-5xl { max-width: 1150px; }
    .max-w-4xl { max-width: 1050px; }
    .max-w-6xl { max-width: 1200px; }
    #active-session-card, #empty-session-banner { max-width: 1080px; }
    #practice-standard-main {
      max-width: 1080px;
      padding-left: clamp(1rem, 3vw, 2rem);
      padding-right: clamp(1rem, 3vw, 2rem);
      padding-top: clamp(1.25rem, 3.5vh, 2.5rem);
      padding-bottom: clamp(1.75rem, 4vh, 3rem);
    }
    #books-grid { gap: clamp(1rem, 2.2vw, 1.6rem); }

    /* Quiz */
    #question-prompt-card {
      background-color: #F8FAFD;
      padding: clamp(1.25rem, 2.8vw, 2rem);
      margin-bottom: 1rem;
      border-radius: 1.25rem;
      box-shadow: 0 6px 20px rgba(25, 43, 82, 0.07);
    }
    #question-instruction { font-size: 0.9rem; margin-bottom: 0.35rem; }
    #question-prompt {
      font-size: clamp(1.18rem, 2vw, 1.32rem);
      line-height: 1.7;
    }
    #question-counter-badge, #question-source-badge {
      font-size: 0.82rem; padding: 0.32rem 0.9rem;
    }
    #question-options.space-y-2\\.5 {
      display: flex; flex-direction: column; gap: 0.75rem; margin-bottom: 1.1rem;
    }
    #question-options.space-y-2\\.5 > * { margin-top: 0; }
    #question-options button {
      padding: 0.95rem 1.25rem;
      min-height: 3.8rem;
      border-radius: 1rem;
      box-shadow: 0 3px 12px rgba(25, 43, 82, 0.05);
    }
    #question-options button.bg-shiro { background-color: #F6F9FD; }
    #question-options button.bg-shiro:hover { background-color: #EDF3FA; }
    #question-options button .font-serifJp {
      font-size: clamp(1.02rem, 1.5vw, 1.1rem);
      line-height: 1.55;
    }
    #question-options button > div > span:first-child {
      width: 2.05rem; height: 2.05rem; font-size: 0.95rem; border-radius: 0.65rem;
    }
    #explanation-box { padding: clamp(1.15rem, 2.5vw, 1.7rem); border-radius: 1.25rem; }
    #explanation-translation, #explanation-detail { font-size: 1rem; line-height: 1.8; }
    #explanation-verdict { font-size: 0.88rem; }
    #explanation-box button { font-size: 0.95rem; padding: 0.65rem 1.4rem; }
    #practice-header-lesson { font-size: 0.98rem; }
    #practice-header-book { font-size: 0.74rem; }

    /* Reading: passage default 17px (~normal text), user-adjustable 14-28px
       via slider; --reading-font-size set by setReadingFontSize() and
       persisted in localStorage. Question stays slightly larger (capped). */
    :root { --reading-font-size: 17px; }
    #reading-passage-body { font-size: var(--reading-font-size); line-height: 2; }
    #reading-q-prompt {
      font-size: min(24px, calc(var(--reading-font-size) + 3px));
      line-height: 1.65;
    }
    /* Passage/context text inside standard quiz follows the same size */
    .reading-context { font-size: var(--reading-font-size); line-height: 1.9; }

    /* Reading font-size slider (ai navy thumb, sakura ring, suna track) */
    .reading-font-control {
      display: inline-flex; align-items: center; gap: 0.45rem;
      background-color: #F6F9FD; border: 1px solid #CBD8EA;
      border-radius: 9999px; padding: 0.3rem 0.7rem;
    }
    .reading-font-control label {
      font-size: 0.78rem; font-weight: 700; color: #192B52; white-space: nowrap;
    }
    .reading-font-control .rf-a-small { font-size: 0.72rem; font-weight: 700; color: #5A6B82; }
    .reading-font-control .rf-a-large { font-size: 1rem; font-weight: 700; color: #192B52; }
    .reading-font-control output {
      font-size: 0.78rem; font-weight: 700; color: #192B52;
      min-width: 2.4em; text-align: right; font-variant-numeric: tabular-nums;
    }
    #reading-font-slider {
      -webkit-appearance: none; appearance: none;
      width: clamp(6.5rem, 22vw, 10rem); height: 0.45rem;
      border-radius: 9999px; background: #D8E1EE; outline: none; cursor: pointer;
    }
    #reading-font-slider::-webkit-slider-thumb {
      -webkit-appearance: none; appearance: none;
      width: 1.15rem; height: 1.15rem; border-radius: 9999px;
      background: #192B52; border: 3px solid #FFD43B;
      box-shadow: 0 2px 6px rgba(25, 43, 82, 0.25); cursor: pointer;
    }
    #reading-font-slider::-moz-range-thumb {
      width: 0.8rem; height: 0.8rem; border-radius: 9999px;
      background: #192B52; border: 3px solid #FFD43B;
      box-shadow: 0 2px 6px rgba(25, 43, 82, 0.25); cursor: pointer;
    }
    #reading-font-slider::-moz-range-track {
      height: 0.45rem; border-radius: 9999px; background: #D8E1EE;
    }
    #reading-font-slider:focus-visible {
      outline: 2px solid #FFD43B; outline-offset: 3px;
    }
    #reading-q-options button { padding: 0.85rem 1.1rem; font-size: 1.05rem; }
    #reading-explanation-detail { font-size: 1rem; line-height: 1.8; }

    /* Anki */
    #anki-stage .text-4xl { font-size: clamp(2.6rem, 5vw, 3.2rem); }
    #anki-stage .text-3xl { font-size: clamp(2.1rem, 4vw, 2.6rem); }
    #anki-quiz-options button { padding: 1rem 1.15rem; font-size: 1.05rem; }
    #anki-typing-input { font-size: 1rem; padding: 0.85rem 1.05rem; }

    /* Auth modal */
    #auth-modal > div { max-width: 25.5rem; padding: 1.75rem; background-color: #F8FAFD; }
    #auth-modal h3 { font-size: 1.3rem; }
    #auth-modal input { font-size: 0.98rem; padding: 0.8rem 1rem; }
    #auth-submit { font-size: 0.98rem; padding: 0.8rem; }

    @media (min-width: 640px) {
      header nav button { padding-top: 0.5rem; padding-bottom: 0.5rem; }
    }
"""
html = html.replace("</style>", UI_TWEAKS + "  </style>", 1)

# --- Reading font-size slider: default 17px (~normal text), 14-28px, persisted ---
# restore saved size (or default 17) into practiceState at init
html = html.replace(
    "readingFontSize: 16,",
    "readingFontSize: (() => { try { const v = parseInt(localStorage.getItem('washu_reading_font_size_v1'), 10);"
    " return Number.isFinite(v) ? Math.max(14, Math.min(28, v)) : 17; } catch (e) { return 17; } })(),",
    1)
# replace A-/A+ buttons with slider control (same spot, same design language)
slider = """<div class="reading-font-control">
                <label for="reading-font-slider">文字サイズ</label>
                <span class="rf-a-small" aria-hidden="true">A</span>
                <input id="reading-font-slider" type="range" min="14" max="28" step="1" value="17"
                       oninput="setReadingFontSize(this.value)" aria-label="文字サイズ">
                <span class="rf-a-large" aria-hidden="true">A</span>
                <output id="reading-font-size-value" for="reading-font-slider">17px</output>
              </div>"""
html = re.sub(
    r'<button onclick="adjustReadingFontSize\(-1\)"[^>]*>A-</button>\s*'
    r'<button onclick="adjustReadingFontSize\(1\)"[^>]*>A\+</button>',
    slider, html, count=1)
# let the control row wrap on narrow screens instead of overflowing
html = html.replace(
    '<div class="flex items-center gap-1.5">\n              <div class="reading-font-control">',
    '<div class="flex flex-wrap items-center gap-1.5">\n              <div class="reading-font-control">', 1)
# setter: clamp, live-apply via CSS var + passage, sync slider/output, persist
html = re.sub(
    r"function adjustReadingFontSize\(delta\) \{.*?\n    \}",
    """function setReadingFontSize(value) {
      const size = Math.max(14, Math.min(28, Math.round(Number(value) || 17)));
      practiceState.readingFontSize = size;
      document.documentElement.style.setProperty('--reading-font-size', `${size}px`);
      const body = document.getElementById('reading-passage-body');
      if (body) body.style.fontSize = `${size}px`;
      const sliderEl = document.getElementById('reading-font-slider');
      if (sliderEl) sliderEl.value = size;
      const out = document.getElementById('reading-font-size-value');
      if (out) out.textContent = `${size}px`;
      try { localStorage.setItem('washu_reading_font_size_v1', String(size)); } catch (e) {}
    }

    function adjustReadingFontSize(delta) {
      setReadingFontSize(practiceState.readingFontSize + delta);
    }""",
    html, count=1, flags=re.S)
# sync slider/CSS var whenever a reading question renders
html = html.replace(
    "body.style.fontSize = `${practiceState.readingFontSize}px`;",
    "setReadingFontSize(practiceState.readingFontSize);", 1)

# scripts before </body>
scripts = """
    <script>try { setReadingFontSize(practiceState.readingFontSize); } catch (e) {}</script>
    <script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
    <script src="config.js"></script>
    <script src="integration.js"></script>
"""
html = html.replace("</body>", scripts + "</body>", 1)
(root / "index.html").write_text(html, encoding="utf-8")
print("books", [(b["id"], len(b["lessons"]), sum(l["qcount"] for l in b["lessons"])) for b in books])
print("index.html bytes", len(html.encode()))

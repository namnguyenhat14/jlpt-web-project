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

# --- UI comfort tweaks (2026-12-22 user feedback: too much empty space,
# text too small, white boxes too glaring). Same design language/fonts/colors
# family; softer surfaces, larger type, wider containers. ---
html = html.replace("gofun: '#F7F9FC'", "gofun: '#EAF0F8'")       # deeper page bg
html = html.replace("shiro: '#FFFFFF'", "shiro: '#FBFCFE'")       # off-white cards
html = html.replace("washiWarm: '#F0F4FA'", "washiWarm: '#E6EDF7'")
html = html.replace("suna: '#D8E1EE'", "suna: '#CBD8EA'")         # softer/deeper border
html = html.replace("background-color: #F7F9FC;", "background-color: #EAF0F8;")

UI_TWEAKS = """
    /* === UI comfort tweaks: larger type, wider layout, softer whites === */
    body { font-size: 1.0625rem; }
    .text-xs { font-size: 0.82rem; }
    .text-sm { font-size: 0.96rem; }
    .text-base { font-size: 1.08rem; }
    .text-\\[10px\\] { font-size: 0.75rem; }
    .text-\\[11px\\] { font-size: 0.8rem; }

    /* Wider containers: use the screen instead of floating in it */
    .max-w-5xl { max-width: 1200px; }
    .max-w-4xl { max-width: 1100px; }
    .max-w-6xl { max-width: 1240px; }
    #active-session-card, #empty-session-banner { max-width: 1120px; }
    #practice-standard-main {
      max-width: 1180px;
      padding-left: clamp(1rem, 3vw, 2rem);
      padding-right: clamp(1rem, 3vw, 2rem);
      padding-top: clamp(1.5rem, 4vh, 3rem);
      padding-bottom: clamp(2rem, 5vh, 3.5rem);
    }
    #books-grid { gap: clamp(1rem, 2.5vw, 1.9rem); }

    /* Quiz: big question, big choices, generous targets */
    #question-prompt-card {
      background-color: #F8FAFD;
      padding: clamp(1.6rem, 3.5vw, 2.6rem);
      margin-bottom: 1.15rem;
      border-radius: 1.35rem;
      box-shadow: 0 6px 20px rgba(25, 43, 82, 0.07);
    }
    #question-instruction { font-size: 0.95rem; margin-bottom: 0.35rem; }
    #question-prompt {
      font-size: clamp(1.45rem, 2.7vw, 1.95rem);
      line-height: 1.65;
    }
    #question-counter-badge, #question-source-badge {
      font-size: 0.88rem; padding: 0.38rem 1rem;
    }
    #question-options.space-y-2\\.5 {
      display: flex; flex-direction: column; gap: 0.95rem; margin-bottom: 1.25rem;
    }
    #question-options.space-y-2\\.5 > * { margin-top: 0; }
    #question-options button {
      padding: 1.15rem 1.45rem;
      min-height: 4.4rem;
      border-radius: 1.05rem;
      box-shadow: 0 3px 12px rgba(25, 43, 82, 0.05);
    }
    #question-options button.bg-shiro { background-color: #F6F9FD; }
    #question-options button.bg-shiro:hover { background-color: #EDF3FA; }
    #question-options button .font-serifJp {
      font-size: clamp(1.12rem, 1.9vw, 1.32rem);
      line-height: 1.55;
    }
    #question-options button > div > span:first-child {
      width: 2.3rem; height: 2.3rem; font-size: 1rem; border-radius: 0.7rem;
    }
    #explanation-box { padding: clamp(1.4rem, 3vw, 2.1rem); border-radius: 1.35rem; }
    #explanation-translation, #explanation-detail { font-size: 1.06rem; line-height: 1.85; }
    #explanation-verdict { font-size: 0.92rem; }
    #explanation-box button { font-size: 1rem; padding: 0.7rem 1.6rem; }
    #practice-header-lesson { font-size: 1.02rem; }
    #practice-header-book { font-size: 0.78rem; }

    /* Reading workspace */
    #reading-passage-body { font-size: 1.16rem; line-height: 2.05; }
    #reading-q-prompt { font-size: 1.32rem; line-height: 1.7; }
    #reading-q-options button { padding: 1rem 1.25rem; font-size: 1.08rem; }
    #reading-explanation-detail { font-size: 1rem; line-height: 1.85; }

    /* Anki */
    #anki-stage .text-4xl { font-size: clamp(2.9rem, 6vw, 4rem); }
    #anki-stage .text-3xl { font-size: clamp(2.3rem, 5vw, 3.1rem); }
    #anki-quiz-options button { padding: 1.15rem 1.3rem; font-size: 1.08rem; }
    #anki-typing-input { font-size: 1.05rem; padding: 0.95rem 1.15rem; }

    /* Auth modal */
    #auth-modal > div { max-width: 26.5rem; padding: 2rem; background-color: #F8FAFD; }
    #auth-modal h3 { font-size: 1.45rem; }
    #auth-modal input { font-size: 1rem; padding: 0.85rem 1.05rem; }
    #auth-submit { font-size: 1rem; padding: 0.85rem; }

    @media (min-width: 640px) {
      header nav button { padding-top: 0.5rem; padding-bottom: 0.5rem; }
    }
"""
html = html.replace("</style>", UI_TWEAKS + "  </style>", 1)

# scripts before </body>
scripts = """
    <script src="https://cdn.jsdelivr.net/npm/@supabase/supabase-js@2"></script>
    <script src="config.js"></script>
    <script src="integration.js"></script>
"""
html = html.replace("</body>", scripts + "</body>", 1)
(root / "index.html").write_text(html, encoding="utf-8")
print("books", [(b["id"], len(b["lessons"]), sum(l["qcount"] for l in b["lessons"])) for b in books])
print("index.html bytes", len(html.encode()))

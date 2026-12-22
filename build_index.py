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

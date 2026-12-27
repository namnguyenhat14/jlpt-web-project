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
            # qids let the home book cards show real lesson status on first
            # load, before any book data file is fetched (questions stay
            # lazy); without them every book read "not started" on open.
            seen[q["lesson"]] = {"id": f"{slug}::{q['lesson']}", "num": q["lesson"], "name": q["lesson"],
                                 "status": "not-started", "theory": None, "questions": [], "qcount": 0, "qids": []}
            lessons.append(seen[q["lesson"]])
        seen[q["lesson"]]["qcount"] += 1
        seen[q["lesson"]]["qids"].append(q["id"])
    books.append({"id": slug, "level": "N1", "hasTheory": False, "lessons": lessons, **meta})

# replace sample booksData array (const booksData = [ ... ]; before let currentLang)
start = html.index("const booksData = [")
end = html.index("let currentLang")
shell = "const booksData = " + json.dumps(books, ensure_ascii=False) + ";\n\n    "
html = html[:start] + shell + html[end:]

# neutral demo session/stats
html = html.replace("let totalSolvedCount = 148;", "let totalSolvedCount = 0;")
# Continue card: the sample session (新完全マスター 第1課, 1/4, 2時間前 in the
# static HTML, then a default 徹底トレーニング 0/0 after load) showed to
# everyone, and a real unfinished session was lost on reload because it
# lived only in memory. Restore only a validated saved session from
# localStorage; with none, updateSessionUI() shows the empty banner.
SESSION_JS = """let sessionDismissed = false;
    let activeSession = (() => {
      try {
        const s = JSON.parse(localStorage.getItem('n1_active_session_v1') || 'null');
        if (!s || typeof s !== 'object') return null;
        if (!['lesson', 'random_book', 'random_all', 'wrong'].includes(s.mode)) return null;
        if (!(s.total > 0) || !(s.done >= 0) || s.done >= s.total) return null;
        if (s.mode === 'lesson' || s.mode === 'random_book') {
          const book = booksData.find(b => b.id === s.bookId);
          if (!book) return null;
          if (s.mode === 'lesson' && !book.lessons.some(l => l.id === s.lessonId)) return null;
        }
        return s;
      } catch (e) { return null; }
    })();
    function persistActiveSession() {
      try {
        if (activeSession) localStorage.setItem('n1_active_session_v1', JSON.stringify(activeSession));
        else localStorage.removeItem('n1_active_session_v1');
      } catch (e) {}
    }
    function sessionTimeLabel() {
      if (!activeSession || !activeSession.savedAt) {
        return currentLang === 'jp' ? (activeSession?.timeJp || '') : (activeSession?.timeVi || '');
      }
      const mins = Math.max(0, Math.floor((Date.now() - activeSession.savedAt) / 60000));
      if (mins < 60) return currentLang === 'jp' ? 'たった今' : 'Vừa xong';
      const hours = Math.floor(mins / 60);
      if (hours < 24) return currentLang === 'jp' ? hours + '時間前' : hours + ' giờ trước';
      const days = Math.floor(hours / 24);
      return currentLang === 'jp' ? days + '日前' : days + ' ngày trước';
    }"""
html, _n = re.subn(r"let activeSession = \{.*?\n    \};", lambda m: SESSION_JS,
                   html, count=1, flags=re.S)
assert _n == 1
html = html.replace('<span id="stat-total-solved">148</span>', '<span id="stat-total-solved">0</span>')

# stats drawer: sample numbers (streak 5, accuracy 78%, 32 lessons, weekly
# bars, +24/+6% notes) must not show as the learner's record. Give every
# value/note an id and neutral placeholder; integration.js refreshStats()
# fills them from real progress. Layout/fonts/colours unchanged. The 4th
# card becomes 復習待ち (wrong questions waiting), which progress can
# actually derive, instead of completed lessons, which it cannot.
for _old, _new in [
    ('>5 <span class="text-xs font-sansUi font-normal text-hai" data-i18n="statDays">',
     '><span id="stat-streak">0</span> <span class="text-xs font-sansUi font-normal text-hai" data-i18n="statDays">'),
    ('<p class="text-[11px] text-hai mt-1" data-i18n="statStreakNote">最長 14日</p>',
     '<p class="text-[11px] text-hai mt-1" id="stat-streak-note">—</p>'),
    ('<p class="text-[11px] text-hai mt-1" data-i18n="statSolvedNote">7日間 +24</p>',
     '<p class="text-[11px] text-hai mt-1" id="stat-solved-note">—</p>'),
    ('<div class="font-serifJp text-2xl font-bold text-sumi">78%</div>',
     '<div class="font-serifJp text-2xl font-bold text-sumi" id="stat-accuracy">—</div>'),
    ('<p class="text-[11px] text-hai mt-1" data-i18n="statAccuracyNote">前週比 +6%</p>',
     '<p class="text-[11px] text-hai mt-1" id="stat-accuracy-note">—</p>'),
    ('>32 <span class="text-xs font-sansUi font-normal text-hai" data-i18n="statLessons">',
     '><span id="stat-review-waiting">0</span> <span class="text-xs font-sansUi font-normal text-hai" data-i18n="statLessons">'),
    ('<p class="text-[11px] text-hai mt-1" data-i18n="statMasteredNote">文法 20 · 語彙 12</p>',
     '<p class="text-[11px] text-hai mt-1" id="stat-review-note">—</p>'),
    ("statMasteredLabel: '完了単元',", "statMasteredLabel: '復習待ち',"),
    ("statLessons: '課',", "statLessons: '問',"),
    ("statMasteredLabel: 'Hoàn thành',", "statMasteredLabel: 'Chờ ôn lại',"),
    ("statLessons: 'bài',", "statLessons: 'câu',"),
    ('<div class="grid grid-cols-7 gap-2 text-center">',
     '<div class="grid grid-cols-7 gap-2 text-center" id="stat-weekly">'),
]:
    assert html.count(_old) == 1, _old
    html = html.replace(_old, _new)

# Continue card wiring (see SESSION_JS above): static sample text hidden
# and neutralised so it never flashes, visibility driven by the real
# session, dismiss/restore respected across language toggles, the session
# persisted when leaving practice unfinished and cleared when that same
# session is completed. Layout/fonts/colours unchanged.
for _old, _new in [
    ('<div id="active-session-card" class="relative max-w-[960px]',
     '<div id="active-session-card" class="hidden relative max-w-[960px]'),
    ('<div id="empty-session-banner" class="hidden max-w-[960px]',
     '<div id="empty-session-banner" class="max-w-[960px]'),
    ('<button onclick="restoreSession()" class="text-xs font-semibold',
     '<button onclick="restoreSession()" class="hidden text-xs font-semibold'),
    ('<span id="session-time" class="text-[11px] font-medium text-hai">2時間前</span>',
     '<span id="session-time" class="text-[11px] font-medium text-hai"></span>'),
    ('<span id="session-progress-text">1/4 問解答済み</span>',
     '<span id="session-progress-text">0/0</span>'),
    ('<span id="session-progress-percent" class="font-semibold text-ai">25%</span>',
     '<span id="session-progress-percent" class="font-semibold text-ai">0%</span>'),
    ('<div id="session-progress-bar" class="h-full bg-sakura rounded-full transition-all duration-500" style="width: 25%;">',
     '<div id="session-progress-bar" class="h-full bg-sakura rounded-full transition-all duration-500" style="width: 0%;">'),
    ("""    function updateSessionUI() {
      const t = i18n[currentLang];
      const skill = currentLang === 'jp' ? activeSession.skillJp : activeSession.skillVi;
      const time = currentLang === 'jp' ? activeSession.timeJp : activeSession.timeVi;""",
     """    function updateSessionUI() {
      const card = document.getElementById('active-session-card');
      const banner = document.getElementById('empty-session-banner');
      if (!activeSession || sessionDismissed) {
        card.classList.add('hidden');
        banner.classList.remove('hidden');
        const restoreBtn = banner.querySelector('button');
        if (restoreBtn) restoreBtn.classList.toggle('hidden', !activeSession);
        return;
      }
      card.classList.remove('hidden');
      banner.classList.add('hidden');
      const t = i18n[currentLang];
      const skill = currentLang === 'jp' ? activeSession.skillJp : activeSession.skillVi;
      const time = sessionTimeLabel();"""),
    ("""    function dismissSession() {
      document.getElementById('active-session-card').classList.add('hidden');
      document.getElementById('empty-session-banner').classList.remove('hidden');
      showToast(currentLang === 'jp' ? '非表示にしました' : 'Đã ẩn');
    }

    function restoreSession() {
      document.getElementById('active-session-card').classList.remove('hidden');
      document.getElementById('empty-session-banner').classList.add('hidden');
    }""",
     """    function dismissSession() {
      sessionDismissed = true;
      updateSessionUI();
      showToast(currentLang === 'jp' ? '非表示にしました' : 'Đã ẩn');
    }

    function restoreSession() {
      if (!activeSession) return;
      sessionDismissed = false;
      updateSessionUI();
    }"""),
    ("""    function resumeActiveSession() {
      startPractice({""",
     """    function resumeActiveSession() {
      if (!activeSession) return;
      startPractice({"""),
    # lesson num already equals the lesson name in the real book shells,
    # so "num: name" printed the same title twice on the card
    ("lessonTitle: `${lesson.num}: ${lesson.name}`,",
     "lessonTitle: lesson.name,"),
    # exiting wrong-answer review used to fall into the random_all branch
    # and mislabel the card; keep it as its own resumable mode
    ("""        } else {
          activeSession = {
            bookId: null,
            lessonId: null,
            mode: 'random_all',""",
     """        } else if (practiceState.mode === 'wrong') {
          activeSession = {
            bookId: null,
            lessonId: null,
            mode: 'wrong',
            bookTitle: '間違えた問題 · Ôn câu sai',
            lessonTitle: '',
            level: 'N1',
            skillVi: 'Ôn câu sai',
            skillJp: '復習',
            done: doneCount,
            total: total,
            timeVi: 'Vừa xong',
            timeJp: 'たった今'
          };
        } else {
          activeSession = {
            bookId: null,
            lessonId: null,
            mode: 'random_all',"""),
    ("""        updateSessionUI();
        restoreSession();
      }
""",
     """        activeSession.savedAt = Date.now();
        sessionDismissed = false;
        persistActiveSession();
        updateSessionUI();
      } else if (total > 0 && activeSession &&
                 activeSession.mode === practiceState.mode &&
                 (activeSession.bookId || null) === (practiceState.bookId || null) &&
                 (activeSession.lessonId || null) === (practiceState.lessonId || null)) {
        // that same session just finished: no longer anything to resume
        activeSession = null;
        persistActiveSession();
        updateSessionUI();
      }
"""),
]:
    assert html.count(_old) == 1, _old[:80]
    html = html.replace(_old, _new)
# sample book/lesson titles inside the (now hidden) card
html, _n = re.subn(r'(<h2 id="session-book-title"[^>]*>).*?(</h2>)',
                   r'\1\2', html, count=1, flags=re.S)
assert _n == 1
html, _n = re.subn(r'(<p id="session-lesson-title"[^>]*>).*?(</p>)',
                   r'\1\2', html, count=1, flags=re.S)
assert _n == 1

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
    #explanation-translation, #explanation-detail { font-size: calc(var(--reading-font-size) - 1px); line-height: 1.8; white-space: pre-line; }
    #explanation-verdict { font-size: 0.88rem; }
    #explanation-box button { font-size: 0.95rem; padding: 0.65rem 1.4rem; }
    #practice-header-lesson { font-size: 0.98rem; }
    /* Practice header: lesson dropdown + ☰ + theme form one centered cluster
       with small gaps (justify-between pushed the buttons to the far edge).
       Auto margins center the cluster; on mobile they collapse and the
       dropdown truncates instead of overflowing. */
    #practice-view header > div { justify-content: flex-start; gap: 0.5rem; }
    #lesson-dropdown-container { flex: 0 1 28rem; margin-left: auto; min-width: 0; }
    #practice-view .theme-toggle-btn { margin-right: auto; }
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
        .reading-font-slider {
      -webkit-appearance: none; appearance: none;
      width: clamp(6.5rem, 22vw, 10rem); height: 0.45rem;
      border-radius: 9999px; background: #D8E1EE; outline: none; cursor: pointer;
    }
        .reading-font-slider::-webkit-slider-thumb {
      -webkit-appearance: none; appearance: none;
      width: 1.15rem; height: 1.15rem; border-radius: 9999px;
      background: #192B52; border: 3px solid #FFD43B;
      box-shadow: 0 2px 6px rgba(25, 43, 82, 0.25); cursor: pointer;
    }
        .reading-font-slider::-moz-range-thumb {
      width: 0.8rem; height: 0.8rem; border-radius: 9999px;
      background: #192B52; border: 3px solid #FFD43B;
      box-shadow: 0 2px 6px rgba(25, 43, 82, 0.25); cursor: pointer;
    }
        .reading-font-slider::-moz-range-track {
      height: 0.45rem; border-radius: 9999px; background: #D8E1EE;
    }
        .reading-font-slider:focus-visible {
      outline: 2px solid #FFD43B; outline-offset: 3px;
    }
    #reading-q-options button { padding: 0.85rem 1.1rem; font-size: 1.05rem; }
    #reading-explanation-detail { font-size: calc(var(--reading-font-size) - 1px); line-height: 1.8; white-space: pre-line; }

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

    /* Passage-like text anywhere (theory examples, listening script,
       Anki examples) follows the shared reading size */
    .passage-text { font-size: var(--reading-font-size) !important; line-height: 1.9; }

    /* === Theme palette as CSS variables (Tailwind colors reference these) === */
    :root {
      --c-gofun: 234 240 248; --c-shiro: 251 252 254; --c-washiWarm: 230 237 247;
      --c-sumi: 30 41 59; --c-hai: 90 107 130; --c-ai: 25 43 82; --c-aiHover: 35 59 110;
      --c-sakura: 255 212 59; --c-sakuraLight: 255 246 214; --c-suna: 203 216 234;
      --c-matcha: 21 128 61; --c-matchaLight: 220 252 231;
      --c-beni: 190 18 60; --c-beniLight: 255 228 230;
      color-scheme: light;
    }
    html.dark {
      --c-gofun: 14 22 38;        /* #0E1626 page */
      --c-shiro: 26 39 64;        /* #1A2740 cards (also dark text on light accents) */
      --c-washiWarm: 30 44 71;    /* #1E2C47 callouts */
      --c-sumi: 232 238 247;      /* #E8EEF7 primary text / light filled pills */
      --c-hai: 159 176 199;       /* #9FB0C7 secondary text */
      --c-ai: 138 170 224;        /* #8AAAE0 brand blue readable on dark */
      --c-aiHover: 163 190 235;   /* #A3BEEB */
      --c-sakura: 255 212 59;     /* accent kept */
      --c-sakuraLight: 58 50 20;  /* #3A3214 dark amber tint */
      --c-suna: 46 64 95;         /* #2E405F borders */
      --c-matcha: 74 222 128;     /* #4ADE80 correct */
      --c-matchaLight: 20 52 36;  /* #143424 */
      --c-beni: 251 113 133;      /* #FB7185 incorrect */
      --c-beniLight: 64 26 38;    /* #401A26 */
      color-scheme: dark;
    }
    /* Theme toggle button (sun in dark, moon in light) */
    .theme-toggle-btn .icon-sun { display: none; }
    html.dark .theme-toggle-btn .icon-sun { display: block; }
    html.dark .theme-toggle-btn .icon-moon { display: none; }

    /* Dark fixes for hardcoded light surfaces / accents */
    html.dark #question-prompt-card { background-color: #16223A; box-shadow: 0 6px 20px rgba(0,0,0,0.35); }
    html.dark #question-options button { box-shadow: 0 3px 12px rgba(0,0,0,0.3); }
    html.dark #question-options button.bg-shiro { background-color: #1C2A47; }
    html.dark #question-options button.bg-shiro:hover { background-color: #24365A; }
    html.dark #auth-modal { background-color: rgba(4, 8, 16, 0.65); }
    html.dark #auth-modal > div { background-color: #16223A; }
    html.dark #theory-backdrop, html.dark #stats-backdrop { background-color: rgba(4, 8, 16, 0.6); }
    html.dark .reading-font-control { background-color: #1C2A47; border-color: #2E405F; }
    html.dark .reading-font-control label,
    html.dark .reading-font-control .rf-a-large,
    html.dark .reading-font-control output { color: #A9C2EC; }
    html.dark .reading-font-control .rf-a-small { color: #9FB0C7; }
    html.dark .reading-font-slider { background: #2E405F; }
    html.dark .reading-font-slider::-webkit-slider-thumb { background: #FFD43B; border-color: #192B52; }
    html.dark .reading-font-slider::-moz-range-thumb { background: #FFD43B; border-color: #192B52; }
    html.dark .reading-font-slider::-moz-range-track { background: #2E405F; }
    /* Yellow filled surfaces keep navy text (light-blue ai would wash out) */
    html.dark .bg-sakura, html.dark .bg-sakura .text-ai,
    html.dark .hover\\:bg-sakura:hover, html.dark .hover\\:bg-sakura:hover .text-ai { color: #192B52; }
    /* Sakura star/logo on light-blue ai fill -> navy for contrast */
    html.dark .bg-ai .text-sakura, html.dark .bg-ai.text-sakura { color: #192B52; }
    /* Navy pill banner stays navy; soften its shadow edge on dark */
    html.dark .navy-pill-banner { background-color: #1E3560; }
    /* Reading highlights / furigana / scrollbar / waveform / scrub bar */
    html.dark ruby rt { color: #9FB0C7; }
    html.dark .editorial-marker { background: linear-gradient(transparent 64%, rgba(251,113,133,0.28) 64%); }
    html.dark .show-keywords .kw-mark { background: linear-gradient(transparent 55%, rgba(251,113,133,0.28) 55%); box-shadow: inset 0 -2px 0 #FB7185; }
    html.dark .reading-para-active { background-color: rgba(251,113,133,0.12); border-left-color: #FB7185; }
    html.dark .reading-underline { text-decoration-color: #FFD43B; }
    html.dark ::-webkit-scrollbar-track { background: #0E1626; }
    html.dark ::-webkit-scrollbar-thumb { background: #2E405F; }
    html.dark ::-webkit-scrollbar-thumb:hover { background: #3D567E; }
    html.dark .is-playing .wave-bar { background-color: #FFD43B; }
    html.dark input[type="range"].audio-scrub::-webkit-slider-runnable-track { background: rgba(232,238,247,0.22); }
    html.dark input[type="range"].audio-scrub::-webkit-slider-thumb { background: #FFD43B; border-color: #0E1626; box-shadow: 0 0 0 1px #FFD43B; }
    /* Book covers: dim pastel covers slightly so they don't glare */
    html.dark .book-cover { filter: brightness(0.82) saturate(0.9); }
    html.dark .shadow-washi, html.dark .shadow-dropdown { box-shadow: 0 6px 20px rgba(0,0,0,0.35); }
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
                <label>文字サイズ</label>
                <span class="rf-a-small" aria-hidden="true">A</span>
                <input class="reading-font-slider" type="range" min="14" max="28" step="1" value="17"
                       oninput="setReadingFontSize(this.value)" aria-label="文字サイズ">
                <span class="rf-a-large" aria-hidden="true">A</span>
                <output class="reading-font-size-value">17px</output>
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
      document.querySelectorAll('.reading-font-slider').forEach(el => { el.value = size; });
      document.querySelectorAll('.reading-font-size-value').forEach(el => { el.textContent = `${size}px`; });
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


# --- Dark mode + reading slider everywhere (2026-12-22) ---
# Tailwind palette -> CSS variables so html.dark remaps every component
for _name, _hex in [("gofun","#EAF0F8"),("shiro","#FBFCFE"),("washiWarm","#E6EDF7"),
                    ("sumi","#1E293B"),("hai","#5A6B82"),("ai","#192B52"),("aiHover","#233B6E"),
                    ("sakura","#FFD43B"),("sakuraLight","#FFF6D6"),("suna","#CBD8EA"),
                    ("matcha","#15803D"),("matchaLight","#DCFCE7"),("beni","#BE123C"),("beniLight","#FFE4E6")]:
    html = html.replace(f"{_name}: '{_hex}'", f"{_name}: 'rgb(var(--c-{_name}) / <alpha-value>)'", 1)
html = html.replace("background-color: #EAF0F8;", "background-color: rgb(var(--c-gofun));", 1)
html = html.replace("color: #1E293B;", "color: rgb(var(--c-sumi));", 1)

# no-FOUC theme init + toggle (persisted; first visit follows OS)
theme_script = """<script>
    (function () {
      try {
        var t = localStorage.getItem('washu_theme_v1');
        if (t === 'dark' || (!t && window.matchMedia('(prefers-color-scheme: dark)').matches))
          document.documentElement.classList.add('dark');
      } catch (e) {}
    })();
    function toggleTheme() {
      var dark = document.documentElement.classList.toggle('dark');
      try { localStorage.setItem('washu_theme_v1', dark ? 'dark' : 'light'); } catch (e) {}
      document.querySelectorAll('.theme-toggle-btn').forEach(function (b) {
        b.setAttribute('aria-pressed', dark ? 'true' : 'false');
        b.title = dark ? 'ライトモード' : 'ダークモード';
      });
    }
  </script>
  """
html = html.replace("<!-- Google Fonts", theme_script + "<!-- Google Fonts", 1)

THEME_BTN = """<button onclick="toggleTheme()" class="theme-toggle-btn inline-flex items-center justify-center w-9 h-9 rounded-full text-ai bg-shiro hover:bg-washiWarm border border-suna shadow-washi transition-all cursor-pointer shrink-0" aria-label="ダークモード切替" aria-pressed="false" title="ダークモード">
            <svg class="icon-moon w-4.5 h-4.5 w-[18px] h-[18px]" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" /></svg>
            <svg class="icon-sun w-[18px] h-[18px]" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><circle cx="12" cy="12" r="4" /><path stroke-linecap="round" d="M12 2v2m0 16v2M4.93 4.93l1.41 1.41m11.32 11.32l1.41 1.41M2 12h2m16 0h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41" /></svg>
          </button>
          """
# home header: before language switch
html = html.replace("<!-- Language Switch (JP / VI) -->", THEME_BTN + "<!-- Language Switch (JP / VI) -->", 1)
# practice header: after theory toggle button
html = html.replace("""<span data-i18n="theoryBtn">ノート</span>
        </button>""",
"""<span data-i18n="theoryBtn">ノート</span>
        </button>
        """ + THEME_BTN.strip(), 1)
# anki header: before mastered pill wrapper
html = html.replace("""<div class="flex items-center gap-2 text-xs font-bold text-hai">
          <span class="px-2.5 py-1 rounded-full bg-sakuraLight text-ai border border-sakura" id="anki-mastered-pill">""",
"""<div class="flex items-center gap-2 text-xs font-bold text-hai">
          """ + THEME_BTN.strip() + """
          <span class="px-2.5 py-1 rounded-full bg-sakuraLight text-ai border border-sakura" id="anki-mastered-pill">""", 1)

# reusable font control (same markup/style as reading workspace)
FONT_CONTROL = """<div class="reading-font-control">
                <label>文字サイズ</label>
                <span class="rf-a-small" aria-hidden="true">A</span>
                <input class="reading-font-slider" type="range" min="14" max="28" step="1" value="17"
                       oninput="setReadingFontSize(this.value)" aria-label="文字サイズ">
                <span class="rf-a-large" aria-hidden="true">A</span>
                <output class="reading-font-size-value">17px</output>
              </div>"""
# per-question skillCategory (listening in yosou) wins over the book's
html = html.replace("skillCategory: book.skillCategory || 'grammar',",
                    "skillCategory: q.skillCategory || book.skillCategory || 'grammar',")
# standard quiz: row above prompt card, shown when passage/context/script present
html = html.replace("<!-- Question Prompt Card -->",
  '<div id="quiz-font-row" class="hidden justify-end mb-3">' + FONT_CONTROL + "</div>\n        <!-- Question Prompt Card -->", 1)
html = html.replace("document.getElementById('question-prompt').innerHTML = q.prompt;",
  """document.getElementById('question-prompt').innerHTML = q.prompt;
      const _fontRow = document.getElementById('quiz-font-row');
      if (_fontRow) {
        const _hasPassage = (q.prompt && q.prompt.includes('reading-context')) || (q.skillCategory === 'listening' && q.script);
        _fontRow.classList.toggle('hidden', !_hasPassage);
        _fontRow.classList.toggle('flex', !!_hasPassage);
      }""", 1)
# theory drawer: control above content
html = html.replace('<div id="theory-content-area"',
  '<div class="px-5 sm:px-6 pt-4 flex justify-end">' + FONT_CONTROL + '</div>\n    <div id="theory-content-area"', 1)
# anki: control above stage
html = html.replace('<!-- Active Anki Stage -->',
  '<div class="flex justify-end mb-3">' + FONT_CONTROL + '</div>\n      <!-- Active Anki Stage -->', 1)

# passage-like text follows shared size: listening script, theory, anki examples
html = html.replace('<div id="listening-script-box" class="hidden mt-2 max-h-24',
                    '<div id="listening-script-box" class="hidden mt-2 max-h-[40vh]', 1)
html = html.replace('<p class="text-sumi">${line.text}</p>',
                    '<p class="text-sumi passage-text">${line.text}</p>', 1)
html = html.replace('<p class="font-serifJp text-sm text-sumi leading-relaxed">${ex.jp}</p>',
                    '<p class="font-serifJp text-sm text-sumi leading-relaxed passage-text">${ex.jp}</p>', 1)
html = html.replace('<p class="text-xs text-hai leading-relaxed mb-4">${item.nuance}</p>',
                    '<p class="text-xs text-hai leading-relaxed mb-4 passage-text">${item.nuance}</p>', 1)
html = html.replace('<p class="font-serifJp text-xs text-hai bg-gofun/80 px-3 py-2 rounded-lg border border-suna/30">${v.example}</p>',
                    '<p class="font-serifJp text-xs text-hai bg-gofun/80 px-3 py-2 rounded-lg border border-suna/30 passage-text">${v.example}</p>', 1)
html = html.replace('<div class="text-sm text-sumi bg-gofun border border-suna rounded-xl px-4 py-3">${card.fullExample}</div>',
                    '<div class="text-sm text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 passage-text">${card.fullExample}</div>', 1)
html = html.replace('<p class="text-base text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 mb-5">${card.example}</p>',
                    '<p class="text-base text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 mb-5 passage-text">${card.example}</p>', 1)
# book cover hook for dark dimming
html = html.replace('class="relative aspect-[3/4] w-full rounded-lg overflow-hidden',
                    'class="book-cover relative aspect-[3/4] w-full rounded-lg overflow-hidden', 1)
# real cover image over the placeholder (placeholder shows again if image fails)
html = html.replace(
    'style="background-color: ${book.coverAccent};">',
    'style="background-color: ${book.coverAccent};">'
    '<img src="assets/covers/${book.id}.jpg" alt="${book.titleJp}" loading="lazy" '
    'onerror="this.remove()" '
    'class="absolute inset-0 z-20 h-full w-full rounded-lg object-cover">', 1)

# Anki card back: Hán Việt + formation/note + example translation (enrichment)
# enrich2: numbered senses list + all 3 examples (jp+vi) when present
# Section labels 意味 / 例文 / 解説 are always Japanese (both UI modes);
# raw book gloss (context) / old explanation never reach the card back —
# integration.js only passes enrichment fields + explanationJp (enrich3).
html = html.replace(
    '<div class="text-lg font-bold text-sumi mb-4">${card.meaning}</div>',
    '${card.sensesVi && card.sensesVi.length > 1'
    ' ? `<div class="text-left mb-1"><div class="text-[10px] font-bold uppercase tracking-[0.18em] text-hai mb-1">意味</div>'
    '<ol class="list-decimal pl-5 space-y-1 text-base font-bold text-sumi">${card.sensesVi.map(s => `<li>${s}</li>`).join(\'\')}</ol></div>`'
    ' : `<div class="text-left mb-1"><div class="text-[10px] font-bold uppercase tracking-[0.18em] text-hai mb-1">意味</div>'
    '<div class="text-lg font-bold text-sumi">${card.meaning}</div></div>`}'
    '${card.hanViet ? `<div class="text-sm font-bold text-ai mb-3">${currentLang === \'vi\' ? \'Hán Việt\' : \'漢越\'}：${card.hanViet}</div>` : \'<div class="mb-3"></div>\'}'
    '${card.formationVi ? `<div class="text-sm text-hai mb-2">${card.formationVi}</div>` : \'\'}',
    1)
html = html.replace(
    '<div class="text-sm text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 passage-text">${card.fullExample}</div>',
    '${card.examples && card.examples.length'
    ' ? `<div class="text-left"><div class="text-[10px] font-bold uppercase tracking-[0.18em] text-hai mb-1.5">例文</div>'
    '<div class="space-y-2">${card.examples.map(ex => `<div class="text-sm text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 passage-text">${ex.jp}<span class="block text-hai mt-1.5">${ex.vi}</span></div>`).join(\'\')}</div></div>`'
    ' : (card.fullExample || card.exampleVi'
    ' ? `<div class="text-left"><div class="text-[10px] font-bold uppercase tracking-[0.18em] text-hai mb-1.5">例文</div>'
    '<div class="text-sm text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 passage-text">${card.fullExample}'
    '${card.exampleVi ? `<span class="block text-hai mt-1.5">${card.exampleVi}</span>` : \'\'}</div></div>` : \'\')}'
    '${card.noteVi ? `<div class="text-xs text-hai leading-relaxed mt-3 text-left">${card.noteVi}</div>` : \'\'}'
    '${card.explanationJp ? `<div class="text-left mt-4"><div class="text-[10px] font-bold uppercase tracking-[0.18em] text-hai mb-1.5">解説</div>'
    '<div class="text-sm text-sumi leading-relaxed passage-text">${card.explanationJp}</div></div>` : \'\'}',
    1)

# --- Previous / Next question navigation (2026-12-22) ---
# Persistent nav row under the choices in standard (incl. listening) and
# reading layouts; labels follow JP/VI via data-i18n. Answers are remembered
# per question index (practiceState.answers) so navigating back/forth never
# resets a question: answered ones re-render marked + explanation, unanswered
# ones stay answerable. The explanation box's 次の問題へ / 結果を見る button
# (nextQuestion) is unchanged; the nav 次の問題 is disabled on the last
# question instead of finishing the session.
html = html.replace("selectedOptionIndex: null,",
                    "selectedOptionIndex: null,\n      answers: [],", 1)
html = html.replace("nextQuestionBtn: '次の問題へ',",
                    "nextQuestionBtn: '次の問題へ',\n        prevQuestionNavBtn: '前の問題',\n        nextQuestionNavBtn: '次の問題',", 1)
html = html.replace("nextQuestionBtn: 'Tiếp theo',",
                    "nextQuestionBtn: 'Tiếp theo',\n        prevQuestionNavBtn: 'Câu trước',\n        nextQuestionNavBtn: 'Câu tiếp',", 1)
html = html.replace("keyboardHint: '1–4 · Enter / →',",
                    "keyboardHint: '1–4 · ← / →',", 2)
# new session (incl. restart / next lesson) starts with no remembered answers
html = html.replace("""      practiceState.score = 0;
      practiceState.answered = false;
      practiceState.selectedOptionIndex = null;""",
"""      practiceState.score = 0;
      practiceState.answered = false;
      practiceState.selectedOptionIndex = null;
      practiceState.answers = [];""", 1)

def _nav_row(prev_id, next_id):
    btn = ("inline-flex items-center gap-1.5 px-4 py-2 rounded-full border "
           "text-xs sm:text-sm font-bold shadow-washi transition-all cursor-pointer "
           "disabled:opacity-40 disabled:cursor-not-allowed disabled:shadow-none")
    return (
        '<div class="flex items-center justify-between gap-3 mb-4">'
        f'<button id="{prev_id}" type="button" onclick="navigateQuestion(-1)" disabled '
        f'class="{btn} bg-shiro hover:bg-washiWarm border-suna text-ai disabled:hover:bg-shiro" '
        'aria-label="前の問題">'
        '<svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">'
        '<path stroke-linecap="round" stroke-linejoin="round" d="M11 17l-5-5m0 0l5-5m-5 5h12" /></svg>'
        '<span data-i18n="prevQuestionNavBtn">前の問題</span></button>'
        f'<button id="{next_id}" type="button" onclick="navigateQuestion(1)" disabled '
        f'class="{btn} bg-sakuraLight hover:bg-sakura border-sakura text-ai disabled:hover:bg-sakuraLight" '
        'aria-label="次の問題">'
        '<span data-i18n="nextQuestionNavBtn">次の問題</span>'
        '<svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">'
        '<path stroke-linecap="round" stroke-linejoin="round" d="M13 7l5 5m0 0l-5 5m5-5H6" /></svg>'
        '</button></div>')

# standard + listening: nav row between choices and explanation box
html = html.replace(
    '<div id="question-options" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 mb-3"></div>',
    '<div id="question-options" class="grid grid-cols-1 sm:grid-cols-2 gap-2.5 mb-3"></div>\n        '
    + _nav_row("question-prev-btn", "question-next-btn"), 1)
# reading: same row under the reading choices
html = html.replace(
    '<div id="reading-q-options" class="space-y-2.5 mb-4"></div>',
    '<div id="reading-q-options" class="space-y-2.5 mb-3"></div>\n          '
    + _nav_row("reading-prev-btn", "reading-next-btn"), 1)

# helpers + answer recording (score/total only on first answer per question)
html = html.replace("""    function selectAnswer(optionIdx) {
      if (practiceState.answered) return;
      const q = practiceState.questions[practiceState.currentIndex];
      practiceState.answered = true;
      practiceState.selectedOptionIndex = optionIdx;
      if (optionIdx === q.answerIndex) practiceState.score += 1;""",
"""    function ensureAnswers() {
      if (!Array.isArray(practiceState.answers)) practiceState.answers = [];
      return practiceState.answers;
    }

    function answeredCount() {
      return ensureAnswers().filter(a => a !== null && a !== undefined).length;
    }

    // restore answered/selected for the current index from remembered answers
    function syncCurrentAnswerState() {
      const saved = ensureAnswers()[practiceState.currentIndex];
      practiceState.answered = saved !== null && saved !== undefined;
      practiceState.selectedOptionIndex = practiceState.answered ? saved : null;
    }

    function updateQuestionNav() {
      const total = practiceState.questions.length;
      const idx = practiceState.currentIndex;
      const t = i18n[currentLang] || {};
      [['question-prev-btn', idx <= 0, t.prevQuestionNavBtn],
       ['reading-prev-btn', idx <= 0, t.prevQuestionNavBtn],
       ['question-next-btn', idx >= total - 1, t.nextQuestionNavBtn],
       ['reading-next-btn', idx >= total - 1, t.nextQuestionNavBtn]].forEach(([id, disabled, label]) => {
        const btn = document.getElementById(id);
        if (!btn) return;
        btn.disabled = disabled;
        if (label) btn.setAttribute('aria-label', label);
      });
      const bar = document.getElementById('practice-progress-bar');
      if (bar && total > 0) bar.style.width = `${Math.max(8, Math.round((answeredCount() / total) * 100))}%`;
    }

    function goToQuestion(idx) {
      const total = practiceState.questions.length;
      if (!total) return;
      const target = Math.max(0, Math.min(total - 1, idx));
      if (target === practiceState.currentIndex) return;
      practiceState.currentIndex = target;
      syncCurrentAnswerState();
      renderPracticeQuestion();
    }

    function navigateQuestion(delta) {
      goToQuestion(practiceState.currentIndex + delta);
    }

    function prevQuestion() {
      navigateQuestion(-1);
    }

    function selectAnswer(optionIdx) {
      if (practiceState.answered) return;
      const q = practiceState.questions[practiceState.currentIndex];
      if (!q) return;
      practiceState.answered = true;
      practiceState.selectedOptionIndex = optionIdx;
      ensureAnswers()[practiceState.currentIndex] = optionIdx;
      if (optionIdx === q.answerIndex) practiceState.score += 1;""", 1)

# explanation-box next keeps its flow (incl. finish on last), but moving on
# now restores any remembered answer instead of resetting the question
html = html.replace("""    function nextQuestion() {
      if (practiceState.currentIndex < practiceState.questions.length - 1) {
        practiceState.currentIndex += 1;
        practiceState.answered = false;
        practiceState.selectedOptionIndex = null;
        renderPracticeQuestion();
      } else {
        showSessionSummary();
      }
    }""",
"""    function nextQuestion() {
      if (practiceState.currentIndex < practiceState.questions.length - 1) {
        practiceState.currentIndex += 1;
        syncCurrentAnswerState();
        renderPracticeQuestion();
      } else {
        showSessionSummary();
      }
    }""", 1)

# reading pills jump without wiping answers either
html = html.replace("""    function jumpToQuestion(idx) {
      practiceState.currentIndex = idx;
      practiceState.answered = false;
      practiceState.selectedOptionIndex = null;
      renderPracticeQuestion();
    }""",
"""    function jumpToQuestion(idx) {
      goToQuestion(idx);
    }""", 1)

# nav disabled state + progress follow every render (standard/listening/reading)
html = html.replace("""    function renderPracticeQuestion() {
      const q = practiceState.questions[practiceState.currentIndex];
      if (!q) return;""",
"""    function renderPracticeQuestion() {
      const q = practiceState.questions[practiceState.currentIndex];
      if (!q) return;
      syncCurrentAnswerState();
      updateQuestionNav();""", 1)
html = html.replace(
    "const pct = Math.round(((practiceState.currentIndex + (practiceState.answered ? 1 : 0)) / total) * 100);",
    "const pct = Math.round((answeredCount() / total) * 100);", 1)
html = html.replace("""    function renderReadingQuestion(q) {
      const total = practiceState.questions.length;""",
"""    function renderReadingQuestion(q) {
      syncCurrentAnswerState();
      updateQuestionNav();
      const total = practiceState.questions.length;""", 1)
# reading pills: mark already-answered questions
html = html.replace(
    "return `<button onclick=\"jumpToQuestion(${idx})\" class=\"px-2.5 py-1 rounded-lg text-xs font-semibold border transition-all cursor-pointer ${isCurrent ? 'bg-sumi text-shiro border-sumi' : 'bg-gofun text-hai border-suna hover:text-sumi'}\">問${idx + 1}</button>`;",
    "const isAnswered = ensureAnswers()[idx] !== null && ensureAnswers()[idx] !== undefined;\n"
    "        return `<button onclick=\"jumpToQuestion(${idx})\" class=\"px-2.5 py-1 rounded-lg text-xs font-semibold border transition-all cursor-pointer ${isCurrent ? 'bg-sumi text-shiro border-sumi' : (isAnswered ? 'bg-matchaLight text-matcha border-matcha hover:text-matcha' : 'bg-gofun text-hai border-suna hover:text-sumi')}\">問${idx + 1}${isAnswered && !isCurrent ? ' ✓' : ''}</button>`;", 1)

# exit-to-home "done" count = questions actually answered, wherever you are
html = html.replace(
    "const doneCount = practiceState.currentIndex + (practiceState.answered ? 1 : 0);",
    "const doneCount = answeredCount();", 1)

# keyboard: ← prev, → next (answered → existing next/finish flow; unanswered
# → nav next, disabled-equivalent on last). Ignored while typing, with
# modifiers, or while a modal/drawer/dropdown is open.
html = html.replace("""    function setupKeyboardShortcuts() {
      document.addEventListener('keydown', (e) => {
        const inPractice = !document.getElementById('practice-view').classList.contains('hidden');
        const inSummary = !document.getElementById('session-summary-card').classList.contains('hidden');
        if (!inPractice || inSummary) return;

        if (['1', '2', '3', '4'].includes(e.key) && !practiceState.answered) selectAnswer(parseInt(e.key, 10) - 1);
        else if ((e.key === 'Enter' || e.key === 'ArrowRight') && practiceState.answered) nextQuestion();
        else if (e.key === 'Escape') { toggleTheoryDrawer(false); closeLessonDropdown(); }
      });
    }""",
"""    function setupKeyboardShortcuts() {
      document.addEventListener('keydown', (e) => {
        const inPractice = !document.getElementById('practice-view').classList.contains('hidden');
        const inSummary = !document.getElementById('session-summary-card').classList.contains('hidden');
        if (!inPractice || inSummary) return;
        if (e.metaKey || e.ctrlKey || e.altKey) return;
        const el = e.target;
        const typing = el && (el.isContentEditable ||
          ['INPUT', 'TEXTAREA', 'SELECT'].includes(el.tagName));
        if (typing) return;
        const overlayOpen =
          (document.getElementById('auth-modal') &&
            !document.getElementById('auth-modal').classList.contains('hidden')) ||
          (document.getElementById('vg-drawer') &&
            document.getElementById('vg-drawer').classList.contains('vg-show')) ||
          (document.getElementById('theory-drawer') &&
            !document.getElementById('theory-drawer').classList.contains('translate-x-full')) ||
          (document.getElementById('lesson-dropdown-menu') &&
            !document.getElementById('lesson-dropdown-menu').classList.contains('hidden'));
        if (overlayOpen && e.key !== 'Escape') return;

        if (['1', '2', '3', '4'].includes(e.key) && !practiceState.answered) selectAnswer(parseInt(e.key, 10) - 1);
        else if (e.key === 'ArrowLeft') { e.preventDefault(); navigateQuestion(-1); }
        else if (e.key === 'ArrowRight') {
          e.preventDefault();
          if (practiceState.answered) nextQuestion();
          else navigateQuestion(1);
        }
        else if (e.key === 'Enter' && practiceState.answered) nextQuestion();
        else if (e.key === 'Escape') { toggleTheoryDrawer(false); closeLessonDropdown(); }
      });
    }""", 1)

# --- Explanation immediately after answering (2026-12-25) ---
# Root cause found: the supplied UI contains TWO nested divs with
# id="explanation-box" (an empty unclosed outer one wrapping the real box).
# getElementById returned the empty outer div, so selecting an answer only
# unhid an empty padded box and the verdict/translation/explanation inside
# stayed hidden in standard + listening + review-wrong modes. Remove the
# stray outer div so the real box is the one toggled.
def _rep(old, new):
    global html
    assert old in html, f"patch anchor missing: {old[:80]!r}"
    html = html.replace(old, new, 1)

_rep('''        <!-- Explanation Box -->
        <div id="explanation-box" class="hidden bg-washiWarm border border-suna rounded-2xl p-4 shadow-washi">

        <!-- Explanation Box -->''',
     '''        <!-- Explanation Box -->''')
assert html.count('id="explanation-box"') == 1

# standard/listening box: explicit correct-answer line above translation
_rep('<p id="explanation-translation" class="text-xs sm:text-sm font-medium text-sumi mb-2"></p>',
     '<p id="explanation-answer" class="text-sm sm:text-base font-bold text-ai mb-2"></p>\n'
     '          <p id="explanation-translation" class="text-xs sm:text-sm font-medium text-sumi mb-2"></p>')
_rep("""        document.getElementById('explanation-translation').textContent = q.translation;""",
     """        document.getElementById('explanation-answer').textContent =
          (currentLang === 'jp' ? '正解：' : 'Đáp án đúng: ') + (q.answerIndex + 1) +
          (q.answerText ? '. ' + q.answerText : '');
        document.getElementById('explanation-translation').textContent = q.translation;""")

# reading box: same correct answer + translation (was explanation only, and
# evidence badge printed "第undefined段落" when no evidence paragraph)
_rep('<p id="reading-explanation-detail" class="text-xs text-hai leading-relaxed mb-3"></p>',
     '<p id="reading-explanation-answer" class="text-sm font-bold text-ai mb-2"></p>\n'
     '            <p id="reading-explanation-translation" class="text-xs sm:text-sm font-medium text-sumi mb-2"></p>\n'
     '            <p id="reading-explanation-detail" class="text-xs text-hai leading-relaxed mb-3"></p>')
_rep("""        document.getElementById('reading-evidence-badge').textContent = `根拠: 第${q.evidenceParagraph}段落`;
        document.getElementById('reading-explanation-detail').textContent = q.explanation;""",
     """        const evBadge = document.getElementById('reading-evidence-badge');
        evBadge.textContent = q.evidenceParagraph ? `根拠: 第${q.evidenceParagraph}段落` : '';
        evBadge.classList.toggle('hidden', !q.evidenceParagraph);
        document.getElementById('reading-explanation-answer').textContent =
          (currentLang === 'jp' ? '正解：' : 'Đáp án đúng: ') + (q.answerIndex + 1) +
          (q.answerText ? '. ' + q.answerText : '');
        document.getElementById('reading-explanation-translation').textContent = q.translation || '';
        document.getElementById('reading-explanation-detail').textContent = q.explanation;""")

# Anki quiz/listening: explanation panel below the options, filled on answer
# (previously only the clicked button changed colour). Correct option is
# also highlighted when the pick was wrong.
_rep('<div id="anki-quiz-next" class="hidden mt-5 flex justify-end">',
     '<div id="anki-quiz-explanation" class="hidden mt-5 bg-washiWarm border border-suna rounded-2xl p-4 sm:p-5 text-left"></div>\n'
     '            <div id="anki-quiz-next" class="hidden mt-5 flex justify-end">')
_rep("""      saveAnkiSrs();
      document.getElementById('anki-quiz-next').classList.remove('hidden');
    }""",
     """      saveAnkiSrs();
      const optsBox = document.getElementById('anki-quiz-options');
      if (optsBox) {
        [...optsBox.children].forEach(b => { b.disabled = true; b.classList.add('cursor-default'); });
        const correctBtn = [...optsBox.children].find(b =>
          (b.getAttribute('onclick') || '').includes(`answerAnkiQuiz('${correctId}'`));
        if (correctBtn && !ok)
          correctBtn.className = 'p-4 rounded-xl bg-matchaLight border-2 border-matcha text-left text-sm font-bold text-matcha cursor-default';
      }
      const panel = document.getElementById('anki-quiz-explanation');
      if (panel && card) {
        panel.innerHTML = '';
        const add = (tag, cls, text) => {
          const el = document.createElement(tag);
          el.className = cls; el.textContent = text; panel.appendChild(el); return el;
        };
        add('div', `text-xs font-bold uppercase tracking-wider mb-2 ${ok ? 'text-matcha' : 'text-beni'}`,
            ok ? '正解' : '不正解');
        add('div', 'text-lg font-bold text-ai mb-1',
            card.word + (card.reading && card.reading !== card.word ? `（${card.reading}）` : ''));
        const senses = (card.sensesVi && card.sensesVi.length) ? card.sensesVi
          : (card.meaning ? [card.meaning] : []);
        if (senses.length) {
          add('div', 'text-[10px] font-bold uppercase tracking-[0.18em] text-hai mt-3 mb-1', '意味');
          if (senses.length > 1) {
            const ol = add('ol', 'list-decimal pl-5 space-y-1 text-sm font-bold text-sumi', '');
            senses.forEach(s => { const li = document.createElement('li');
              li.textContent = s; ol.appendChild(li); });
          } else add('div', 'text-sm font-bold text-sumi', senses[0]);
        }
        if (card.hanViet) add('div', 'text-sm font-bold text-ai mt-2',
          (currentLang === 'vi' ? 'Hán Việt：' : '漢越：') + card.hanViet);
        if (card.formationVi) add('div', 'text-sm text-hai mt-2', card.formationVi);
        const exs = (card.examples && card.examples.length) ? card.examples
          : (card.fullExample ? [{ jp: card.fullExample, vi: card.exampleVi || '' }] : []);
        if (exs.length) {
          add('div', 'text-[10px] font-bold uppercase tracking-[0.18em] text-hai mt-3 mb-1.5', '例文');
          exs.forEach(ex => {
            const box = add('div', 'text-sm text-sumi bg-gofun border border-suna rounded-xl px-4 py-3 mb-2 passage-text', ex.jp || '');
            if (ex.vi) { const sp = document.createElement('span');
              sp.className = 'block text-hai mt-1.5'; sp.textContent = ex.vi; box.appendChild(sp); }
          });
        }
        if (card.noteVi) add('div', 'text-xs text-hai leading-relaxed mt-2', card.noteVi);
        if (card.explanationJp) {
          add('div', 'text-[10px] font-bold uppercase tracking-[0.18em] text-hai mt-3 mb-1.5', '解説');
          // explanationJp is pre-escaped/formatted by integration.js fmt()
          add('div', 'text-sm text-sumi leading-relaxed passage-text', '').innerHTML = card.explanationJp;
        }
        panel.classList.remove('hidden');
      }
      document.getElementById('anki-quiz-next').classList.remove('hidden');
    }""")

# Listening questions: no explanation for now (user, 2026-12-25). Text
# questions (vocab/grammar/reading) keep the box above unchanged. For
# listening, hide the whole explanation box (and clear its text so nothing
# stale can surface); the correct/wrong highlighting on the options stays.
# The box also held the next/finish button, so enable the persistent nav
# next button for an answered listening question (incl. the last one, where
# it finishes the session via nextQuestion()).
_rep("""        document.getElementById('explanation-answer').textContent =
          (currentLang === 'jp' ? '正解：' : 'Đáp án đúng: ') + (q.answerIndex + 1) +
          (q.answerText ? '. ' + q.answerText : '');
        document.getElementById('explanation-translation').textContent = q.translation;
        document.getElementById('explanation-detail').textContent = q.explanation;

        const nextLabel = document.getElementById('next-question-label');
        nextLabel.textContent = (practiceState.currentIndex === total - 1) ? t.finishSessionBtn : t.nextQuestionBtn;

        expBox.classList.remove('hidden');
      } else {
        expBox.classList.add('hidden');
      }""",
     """        const isListeningQuestion = q.skillCategory === 'listening' ||
          /^Listening/.test(q.instructionVi || '') ||
          /聴解/.test(q.lessonName || q.lesson || '');
        const answerEl = document.getElementById('explanation-answer');
        const translationEl = document.getElementById('explanation-translation');
        const detailEl = document.getElementById('explanation-detail');
        answerEl.textContent = isListeningQuestion ? '' :
          (currentLang === 'jp' ? '正解：' : 'Đáp án đúng: ') + (q.answerIndex + 1) +
          (q.answerText ? '. ' + q.answerText : '');
        translationEl.textContent = isListeningQuestion ? '' : q.translation;
        detailEl.textContent = isListeningQuestion ? '' : q.explanation;
        [answerEl, translationEl, detailEl].forEach(el =>
          el.classList.toggle('hidden', isListeningQuestion));

        const nextLabel = document.getElementById('next-question-label');
        nextLabel.textContent = (practiceState.currentIndex === total - 1) ? t.finishSessionBtn : t.nextQuestionBtn;

        expBox.classList.toggle('hidden', isListeningQuestion);
        const navNextBtn = document.getElementById('question-next-btn');
        if (navNextBtn) {
          navNextBtn.disabled = !isListeningQuestion &&
            practiceState.currentIndex >= total - 1;
          navNextBtn.onclick = isListeningQuestion
            ? () => nextQuestion() : () => navigateQuestion(1);
        }
      } else {
        expBox.classList.add('hidden');
        const navNextBtn = document.getElementById('question-next-btn');
        if (navNextBtn) {
          navNextBtn.disabled = practiceState.currentIndex >= total - 1;
          navNextBtn.onclick = () => navigateQuestion(1);
        }
      }""")

# Anki listening mode: same rule — no explanation panel; option highlighting
# and the separate next-card button stay. Anki quiz (text) is unchanged.
_rep("""      const panel = document.getElementById('anki-quiz-explanation');
      if (panel && card) {""",
     """      const panel = document.getElementById('anki-quiz-explanation');
      if (panel && ankiState.mode === 'listening') {
        panel.innerHTML = '';
        panel.classList.add('hidden');
      } else if (panel && card) {""")

# Listening: keep questions + choices, but no TTS player / script /
# explanation until real audio is added later (user, 2026-12-25).
# integration.js no longer sets q.script, and the player card is forced
# hidden here so it can never render; answering still highlights
# correct/wrong and nav works (explanation box hidden by the patch above).
_rep("if (q.skillCategory === 'listening' && q.script) {",
     "if (false) { // listening player disabled until real audio is added")
# dead player/script functions in the supplied UI: make them no-ops too
_rep("function toggleListeningScript() {",
     "function toggleListeningScript() { return; // disabled: no script display")
_rep("function startAudioPlayback() {",
     "function startAudioPlayback() { return; // disabled: no TTS player")

# Anki listening mode: no TTS (no replay button, no autoplay), no script,
# no explanation panel (patch above). Show the word + reading and meaning
# choices, same as text quiz, until real audio exists.
_rep("""<button onclick="speakAnkiText('${card.word}。${card.fullExample}')" class="px-3.5 py-1.5 rounded-full bg-ai text-shiro text-xs font-bold cursor-pointer">🔊 もう一度聞く</button>""",
     """${isListening ? '' : `<button onclick="speakAnkiText('${card.word}。${card.fullExample}')" class="px-3.5 py-1.5 rounded-full bg-ai text-shiro text-xs font-bold cursor-pointer">🔊 もう一度聞く</button>`}""")
_rep("""            ${isListening
              ? `<div class="text-center py-6 mb-5 bg-gofun border border-suna rounded-2xl"><div class="text-2xl font-bold text-ai mb-1">音声を聞いて意味を選んでください</div><p class="text-xs text-hai">「もう一度聞く」ボタンで再生できます</p></div>`
              : `<div class="text-center py-6 mb-5 bg-gofun border border-suna rounded-2xl"><div class="text-3xl sm:text-4xl font-bold text-ai">${card.word}</div><div class="text-xs text-hai mt-1">${card.reading}</div></div>`
            }""",
     """            <div class="text-center py-6 mb-5 bg-gofun border border-suna rounded-2xl"><div class="text-3xl sm:text-4xl font-bold text-ai">${card.word}</div><div class="text-xs text-hai mt-1">${card.reading}</div></div>""")
_rep("""                  ${isListening ? `${opt.meaning} <span class="block text-xs font-normal text-hai mt-0.5">${opt.word}</span>` : opt.meaning}""",
     """                  ${opt.meaning}""")
_rep("""        if (isListening) {
          setTimeout(() => speakAnkiText(`${card.word}。${card.fullExample}`), 200);
        }
""",
     """        // no TTS autoplay in Anki listening mode (real audio comes later)
""")

# Lesson status is progress-derived (integration.js refreshLessonStatus:
# 'done' only when every question in the lesson is correct, recomputed on
# every answer and on load). The sample UI also forced status='done' in
# showSessionSummary(), so finishing a lesson with wrong/skipped questions
# counted it as finished on the home card (and skipped it in
# openBookDirectly) until a reload flipped it back to in-progress.
_rep("""        const lessonIdx = book.lessons.findIndex(l => l.id === practiceState.lessonId);
        if (lessonIdx !== -1) book.lessons[lessonIdx].status = 'done';
        if (lessonIdx + 1 < book.lessons.length) nextLessonBtn.classList.remove('hidden');""",
     """        const lessonIdx = book.lessons.findIndex(l => l.id === practiceState.lessonId);
        // Lesson status comes from saved progress (integration.js
        // refreshLessonStatus on every answer: 'done' only when every
        // question is correct). Reaching this summary — with wrong or
        // skipped questions — must not mark the lesson done; that made
        // the home card count it as finished until the next reload
        // recomputed it back to in-progress.
        if (lessonIdx + 1 < book.lessons.length) nextLessonBtn.classList.remove('hidden');""")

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

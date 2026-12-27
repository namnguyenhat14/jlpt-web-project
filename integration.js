/* Integration layer: real data + username/password auth + progress sync.
   UI/design from user's original file is untouched; this only wires data/auth. */
(function () {
  'use strict';
  const cfg = window.N1_CONFIG || {};
  const sb = (cfg.SUPABASE_URL && !cfg.SUPABASE_URL.includes('YOUR_') && window.supabase)
    ? window.supabase.createClient(cfg.SUPABASE_URL, cfg.SUPABASE_ANON_KEY) : null;
  let user = null;
  const loaded = {};
  const PROGRESS_KEY = 'n1_progress_v1';
  let progress = {};
  try { progress = JSON.parse(localStorage.getItem(PROGRESS_KEY) || '{}'); } catch (e) { progress = {}; }

  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const fmt = s => esc(s).replace(/【([^】]+)】/g, '<strong class="underline decoration-sakura decoration-2 underline-offset-4">$1</strong>').replace(/\n/g, '<br>');

  /* ---------- UI language (follows index.html JP/VI toggle) ---------- */
  const lang = () => (typeof currentLang !== 'undefined' && currentLang === 'vi') ? 'vi' : 'jp';
  const I18N = {
    jp: { reviewWrong:'間違えた問題', login:'ログイン', register:'新規登録', logout:'ログアウト',
      authSub:'ログインすると進捗が全デバイスで保存されます。ユーザー名とパスワードだけです。',
      username:'ユーザー名', password:'パスワード（6文字以上）',
      noAccount:'アカウントがありませんか？新規登録', hasAccount:'アカウントをお持ちですか？ログイン',
      hello:'こんにちは', account:'アカウント', loadFail:'データを読み込めませんでした。',
      noWrong:'復習する間違いがまだありません。', answer:'答え：',
      badUsername:'ユーザー名：3〜30文字、英小文字・数字・._- のみ',
      shortPassword:'パスワードは6文字以上です。',
      badLogin:'ユーザー名またはパスワードが違います。',
      confirmEmail:'登録できましたが入れません：Supabaseで「Confirm email」をオフにしてください。',
      noSupabase:'Supabaseが未設定です（config.js）。',
      panelKicker:'このレッスンの語彙・文法', panelTitle:'語彙・文法',
      search:'検索…', loading:'読み込み中…', loadError:'データを読み込めませんでした。',
      vocab:'語彙', grammar:'文法', onScreen:'表示中', backToList:'一覧に戻る',
      meaning:'意味', formation:'接続', example:'例文', note:'注意',
      explanation:'解説', source:'出典', hanViet:'漢越',
      emptyLesson:'このレッスンの語彙・文法が見つかりませんでした。',
      emptySearch:'検索に一致する項目がありません。', close:'閉じる' },
    vi: { reviewWrong:'Ôn câu sai', login:'Đăng nhập', register:'Đăng ký', logout:'Đăng xuất',
      authSub:'Đăng nhập để lưu tiến trình trên mọi thiết bị. Chỉ cần tên đăng nhập + mật khẩu.',
      username:'Tên đăng nhập', password:'Mật khẩu (tối thiểu 6 ký tự)',
      noAccount:'Chưa có tài khoản? Đăng ký', hasAccount:'Đã có tài khoản? Đăng nhập',
      hello:'Xin chào', account:'Tài khoản', loadFail:'Không tải được dữ liệu sách.',
      noWrong:'Chưa có câu sai nào để ôn.', answer:'Đáp án: ',
      badUsername:'Tên đăng nhập: 3–30 ký tự, chỉ chữ thường/số/._-',
      shortPassword:'Mật khẩu tối thiểu 6 ký tự.',
      badLogin:'Sai tên đăng nhập hoặc mật khẩu.',
      confirmEmail:'Đăng ký xong nhưng chưa vào được: hãy tắt "Confirm email" trong Supabase.',
      noSupabase:'Chưa cấu hình Supabase (config.js).',
      panelKicker:'Từ vựng・Ngữ pháp của bài này', panelTitle:'Từ vựng・Ngữ pháp',
      search:'Tìm từ・mẫu…', loading:'Đang tải…', loadError:'Không tải được dữ liệu.',
      vocab:'Từ vựng', grammar:'Ngữ pháp', onScreen:'Đang hiển thị', backToList:'Quay lại danh sách',
      meaning:'意味', formation:'Cách nối', example:'例文', note:'Lưu ý',
      explanation:'解説', source:'Nguồn', hanViet:'Hán Việt',
      emptyLesson:'Không tìm thấy từ vựng / mẫu ngữ pháp cho bài này.',
      emptySearch:'Không có mục nào khớp tìm kiếm.', close:'Đóng' }
  };
  const tr = k => I18N[lang()][k] || k;

  function saveLocal() { try { localStorage.setItem(PROGRESS_KEY, JSON.stringify(progress)); } catch (e) {} }
  async function syncRow(itemId) {
    if (!sb || !user) return;
    const p = progress[itemId]; if (!p) return;
    try { await sb.from('progress').upsert({ user_id: user.id, item_id: itemId, book: p.book || '', correct: !!p.correct, attempts: p.attempts || 1, last_seen: p.last_seen }); } catch (e) {}
  }
  function record(itemId, book, correct) {
    const old = progress[itemId] || { attempts: 0 };
    progress[itemId] = { book, correct, attempts: old.attempts + 1, last_seen: new Date().toISOString() };
    saveLocal(); syncRow(itemId); refreshStats();
  }

  /* ---------- data loading (lazy per book) ---------- */
  // q.explanation mixes real book 解説 with extraction/provenance notes
  // ("解答 printed p.242", "choices copied in source order", "正解：b", …).
  // Only learner-facing parts may reach the explanation box: the book's own
  // 解説 (yosou), completed sentences (【語順】/正しい語順/完成文), and
  // tettei's 言い換え例 / ※ notes. Everything else stays in the data only.
  function cleanBookExplanation(slug, raw) {
    const e = String(raw || '').trim();
    if (!e) return '';
    if (slug === 'yosou') return e;
    if (e.startsWith('【語順】')) return e;
    if (e.startsWith('正しい語順')) return '【語順】' + e.replace(/^正しい語順(?:（派生）)?[:：]/, '');
    if (e.startsWith('完成文')) return '【語順】' + e.replace(/^完成文(?:（derived）)?[:：]/, '');
    if (slug === 'tettei') {
      const parts = [];
      const ii = e.match(/言い換え例[:： ]?[^※]*/);
      if (ii) parts.push(ii[0].trim().replace(/^言い換え例[:： ]?/, '言い換え例：').replace(/[;；]\s*$/, ''));
      const note = e.match(/※[^]*$/);
      if (note) parts.push(note[0].trim()
        .replace(/原文どおり転記[、，。]?\s*/g, '')
        .replace(/要判断[）)]?/g, '')
        .replace(/（(?=。)/g, '')
        .replace(/（\s*$/g, '').trim());
      return parts.filter(Boolean).join('\n');
    }
    return '';
  }
  // Listening questions (yosou 第2部): keep the question + choices only
  // for now — no TTS player, no script display, no explanation (user,
  // 2026-12-25; real audio will be added later). The script stays untouched
  // in data/*.json for that future audio; here we only pull [図：…] figure
  // descriptions out of q.context into the prompt (needed to answer).
  function listeningFigures(q) {
    return String(q.context || '').split('\n')
      .map(line => line.trim())
      .filter(line => line.startsWith('[図'));
  }
  async function loadBook(slug) {
    if (loaded[slug]) return loaded[slug];
    const res = await fetch('data/' + slug + '.json');
    const data = await res.json();
    const book = booksData.find(b => b.id === slug);
    const byLesson = {};
    data.quiz.forEach(q => { (byLesson[q.lesson] = byLesson[q.lesson] || []).push(q); });
    book.lessons.forEach(lesson => {
      lesson.questions = (byLesson[lesson.name] || []).map(q => {
        const opts = [], map = [];
        (q.choices || []).forEach((c, i) => { if (String(c).trim()) { opts.push(c); map.push(i); } });
        const isListening = /^Listening/.test(q.type || '');
        const ctxText = isListening ? listeningFigures(q).join('\n') : q.context;
        const ctx = ctxText ? '<span class="reading-context block text-hai mb-3">' + fmt(ctxText) + '</span>' : '';
        return { id: q.id, prompt: ctx + fmt(q.question), options: opts.map(esc),
                 // skillCategory marks it listening (hides explanation box);
                 // deliberately no script/durationSec, so no player renders.
                 ...(isListening ? { skillCategory: 'listening' } : {}),
                 answerIndex: Math.max(0, map.indexOf(parseInt(q.answer, 10) - 1)),
                 answerText: q.answerText || '',
                 translation: isListening ? '' : (q.translationVi || ''),
                 explanation: isListening ? '' :
                   ([q.explanationVi, cleanBookExplanation(slug, q.explanation)]
                     .filter(Boolean).join('\n\n') || (tr('answer') + (q.answerText || ''))),
                 instructionVi: q.type || '' };
      });
    });
    loaded[slug] = data;
    refreshLessonStatus(book);
    return data;
  }
  function refreshLessonStatus(book) {
    book.lessons.forEach(l => {
      // Before a book's data file loads, l.questions is empty; fall back
      // to the lesson's qids (baked into booksData) so home book cards
      // and openBookDirectly reflect saved progress on first load too.
      const ids = l.questions.length ? l.questions.map(q => q.id) : (l.qids || []);
      if (!ids.length) return;
      const done = ids.filter(id => progress[id]).length;
      const right = ids.filter(id => progress[id] && progress[id].correct).length;
      l.status = done === 0 ? 'not-started' : (right === ids.length ? 'done' : 'in-progress');
    });
  }
  // Anki SRS entries share the progress store (cloud sync) under an
  // 'anki:' prefix; shinkanzen grammar cards recorded before the prefix
  // are recognisable by their G ids. Neither is a solved quiz question,
  // so stats and review-wrong must exclude them.
  const isAnkiProgress = id => id.startsWith('anki:') || /^shinkanzen:G/.test(id);
  function refreshStats() {
    const entries = Object.entries(progress);
    const quiz = entries.filter(([id]) => !isAnkiProgress(id));
    const ankiWeak = entries.filter(([id, p]) => isAnkiProgress(id) && !p.correct).length;
    const solved = quiz.length;
    const correct = quiz.filter(([, p]) => p.correct).length;
    const wrong = solved - correct;
    totalSolvedCount = solved;
    const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    const vi = lang() === 'vi';
    // local-day activity from each item's last_seen (the only timestamp
    // progress keeps): streak ending today/yesterday, active days,
    // last-7-days count, and this week's Mon-Sun bars.
    const dayKey = d => d.getFullYear() + '-' + (d.getMonth() + 1) + '-' + d.getDate();
    const days = new Set(), weekCounts = [0, 0, 0, 0, 0, 0, 0];
    const now = new Date();
    const monday = new Date(now.getFullYear(), now.getMonth(), now.getDate() - ((now.getDay() + 6) % 7));
    let last7 = 0;
    quiz.forEach(([, p]) => {
      const d = new Date(p.last_seen);
      if (isNaN(d)) return;
      days.add(dayKey(d));
      if (now - d < 7 * 864e5) last7++;
      const idx = Math.floor((new Date(d.getFullYear(), d.getMonth(), d.getDate()) - monday) / 864e5);
      if (idx >= 0 && idx < 7) weekCounts[idx]++;
    });
    let streak = 0;
    const cursor = new Date(now.getFullYear(), now.getMonth(), now.getDate());
    if (!days.has(dayKey(cursor))) cursor.setDate(cursor.getDate() - 1);
    while (days.has(dayKey(cursor))) { streak++; cursor.setDate(cursor.getDate() - 1); }
    set('stat-total-solved', solved);
    set('stat-streak', streak);
    set('stat-streak-note', vi ? 'Hoạt động ' + days.size + ' ngày' : '活動 ' + days.size + '日');
    set('stat-solved-note', vi ? '7 ngày qua +' + last7 : '7日間 +' + last7);
    set('stat-accuracy', solved ? Math.round(correct / solved * 100) + '%' : '—');
    set('stat-accuracy-note', vi ? 'Đúng ' + correct + ' câu' : '正解 ' + correct + '問');
    set('stat-review-waiting', wrong);
    set('stat-review-note', vi ? 'Anki yếu ' + ankiWeak + ' thẻ' : 'Anki 弱点 ' + ankiWeak + '枚');
    const weekly = document.getElementById('stat-weekly');
    if (weekly) {
      const max = Math.max(...weekCounts);
      [...weekly.children].forEach((col, i) => {
        const bar = col.firstElementChild;
        if (!bar) return;
        const n = weekCounts[i];
        bar.className = 'w-full h-8 rounded-md ' + (n === 0
          ? 'bg-gofun border border-suna/30'
          : n === max ? 'bg-sakura' : n / max > 0.66 ? 'bg-ai' : n / max > 0.33 ? 'bg-ai/60' : 'bg-ai/20');
        bar.title = String(n);
      });
    }
    booksData.forEach(refreshLessonStatus);
    if (typeof renderBooks === 'function' && !document.getElementById('home-view').classList.contains('hidden')) renderBooks();
  }

  /* ---------- wrap original practice flow ---------- */
  const origStart = window.startPractice;
  window.startPractice = async function (opts) {
    try {
      if (opts.mode === 'random_all' || opts.mode === 'wrong') { for (const b of booksData) await loadBook(b.id); }
      else if (opts.bookId) await loadBook(opts.bookId);
    } catch (e) { showToast(tr('loadFail')); return; }
    if (opts.mode === 'wrong') {
      const wrongIds = Object.keys(progress).filter(id => !progress[id].correct && !isAnkiProgress(id));
      const pool = [];
      booksData.forEach(b => b.lessons.forEach(l => l.questions.forEach(q => {
        if (wrongIds.includes(q.id)) pool.push({ ...q, bookId: b.id, bookTitleShort: b.titleShort, bookTitleJp: b.titleJp, level: b.level, skillCategory: q.skillCategory || b.skillCategory, skillVi: b.skillVi, skillJp: b.skillJp, lessonId: l.id, lessonNum: l.num, lessonName: l.name, passage: null, theory: null });
      })));
      // No wrong quiz questions (e.g. only weak Anki cards): say so
      // instead of opening an empty practice view.
      if (!pool.length) { showToast(tr('noWrong')); return; }
      origStart({ mode: 'random_all' });
      practiceState.mode = 'wrong'; practiceState.questions = shuffleArray(pool).slice(0, 50);
      practiceState.currentIndex = 0; practiceState.score = 0; practiceState.answered = false;
      practiceState.selectedOptionIndex = null; practiceState.answers = [];
      renderPracticeQuestion(); return;
    }
    origStart(opts);
  };
  const origSelect = window.selectAnswer;
  window.selectAnswer = function (idx) {
    const q = practiceState.questions[practiceState.currentIndex];
    const wasAnswered = practiceState.answered;
    origSelect(idx);
    if (q && !wasAnswered) record(q.id, q.bookId || practiceState.bookId || '', idx === q.answerIndex);
  };
  window.reviewWrong = function () { window.startPractice({ mode: 'wrong' }); };

  /* ---------- Anki: real cards ---------- */
  let ankiLoaded = false;
  async function loadAnki() {
    if (ankiLoaded) return; ankiLoaded = true;
    const cards = [];
    // The tettei book repeats the same word in several lessons (same reading,
    // meaning, senses, examples and 解説); in a shuffled Anki deck those exact
    // copies only inflate the deck, split SRS progress across ids, and can
    // appear as an identical-meaning distractor in quiz/listening mode.
    // Dedup on word+reading+meaning only: shinkanzen patterns that repeat
    // with a different sense (〜をもって…) keep every card. The lesson panel
    // reads data.cards directly and still lists each lesson as printed.
    const seenCards = new Set();
    for (const slug of ['tettei', 'shinkanzen']) {
      const data = await loadBook(slug);
      (data.cards || []).forEach(c => {
        const key = slug + '|' + c.question + '|' + (c.reading || '') + '|' + (c.meaningVi || '');
        if (seenCards.has(key)) return;
        seenCards.add(key);
        cards.push({
        id: c.id, level: slug, word: c.question, reading: c.reading || c.question,
        meaning: (c.sensesVi && c.sensesVi[0]) || c.meaningVi || '',
        meaningVi: c.meaningVi || '', hanViet: c.hanViet || '',
        sensesVi: c.sensesVi || [], examples: c.examples || [],
        formationVi: c.formationVi || '', noteVi: c.noteVi || '',
        // pre-formatted (escaped, 【…】 underlined) for the Anki template,
        // which inserts card fields as raw HTML
        explanationJp: c.explanationJp ? fmt(c.explanationJp) : '',
        exampleJp: c.exampleJp || '', exampleVi: c.exampleVi || '',
        importance: c.importance || '', pos: c.pos || '',
        example: (c.examples && c.examples[0] && c.examples[0].jp) || c.exampleJp || '',
        fullExample: (c.examples && c.examples[0] && c.examples[0].jp) || c.exampleJp || ''
        });
      });
    }
    ankiSeedCards.length = 0; cards.forEach(c => ankiSeedCards.push(c));
    // repurpose deck pills: ALL / tettei / shinkanzen / WEAK (same styling)
    document.querySelectorAll('.anki-deck-pill').forEach(btn => {
      const d = btn.getAttribute('data-deck');
      if (d === 'N1') { btn.setAttribute('data-deck', 'tettei'); btn.textContent = '徹底トレーニング'; btn.setAttribute('onclick', "selectAnkiDeck('tettei')"); }
      if (d === 'N2') { btn.setAttribute('data-deck', 'shinkanzen'); btn.textContent = '新完全マスター'; btn.setAttribute('onclick', "selectAnkiDeck('shinkanzen')"); }
      if (d === 'N3' || d === 'N4') btn.remove();
    });
  }
  const origOpenAnki = window.openAnkiView;
  window.openAnkiView = async function () { try { await loadAnki(); } catch (e) {} origOpenAnki(); };
  const origSaveSrs = window.saveAnkiSrs;
  window.saveAnkiSrs = function () {
    origSaveSrs();
    Object.entries(ankiSrsMap).forEach(([id, v]) => {
      const key = 'anki:' + id;
      if (!progress[key] || progress[key].correct !== (v.status === 'mastered'))
        record(key, id.split(':')[0], v.status === 'mastered');
    });
  };

  /* ---------- auth UI (same design language) ---------- */
  function injectAuth() {
    const nav = document.querySelector('header nav');
    if (!nav) return;
    const wrap = document.createElement('span');
    wrap.className = 'inline-flex items-center gap-1.5';
    wrap.innerHTML =
      '<button id="review-wrong-btn" onclick="reviewWrong()" class="px-3 py-1.5 rounded-full text-xs sm:text-sm font-medium text-sumi hover:bg-shiro border border-transparent hover:border-suna transition-all cursor-pointer">Ôn câu sai</button>' +
      '<button id="auth-btn" onclick="toggleAuthModal(true)" class="px-3.5 py-1.5 rounded-full text-xs sm:text-sm font-bold text-shiro bg-ai shadow-washi hover:bg-aiHover transition-all cursor-pointer">Đăng nhập</button>';
    nav.appendChild(wrap);
    const modal = document.createElement('div');
    modal.id = 'auth-modal';
    modal.className = 'fixed inset-0 z-50 hidden items-center justify-center bg-ai/40 backdrop-blur-sm px-4';
    modal.innerHTML =
      '<div class="bg-shiro border border-suna rounded-2xl shadow-washi w-full max-w-sm p-6">' +
      '<div class="flex items-center justify-between mb-1"><h3 class="font-serifJp text-lg font-bold text-ai">和習</h3>' +
      '<button onclick="toggleAuthModal(false)" class="text-hai hover:text-sumi text-lg leading-none cursor-pointer">✕</button></div>' +
      '<p id="auth-sub" class="text-xs text-hai mb-4">Đăng nhập để lưu tiến trình trên mọi thiết bị. Chỉ cần tên đăng nhập + mật khẩu.</p>' +
      '<div id="auth-form">' +
      '<input id="auth-username" autocomplete="username" placeholder="Tên đăng nhập" class="w-full px-3.5 py-2.5 mb-2.5 rounded-xl bg-gofun border border-suna text-sm text-sumi placeholder:text-hai/70 focus:outline-none focus:border-ai">' +
      '<input id="auth-password" type="password" autocomplete="current-password" placeholder="Mật khẩu (tối thiểu 6 ký tự)" class="w-full px-3.5 py-2.5 mb-3 rounded-xl bg-gofun border border-suna text-sm text-sumi placeholder:text-hai/70 focus:outline-none focus:border-ai">' +
      '<p id="auth-error" class="hidden text-xs font-bold text-beni mb-3"></p>' +
      '<button id="auth-submit" onclick="submitAuth()" class="w-full py-2.5 rounded-xl bg-ai text-shiro text-sm font-bold shadow-washi hover:bg-aiHover transition-all cursor-pointer">Đăng nhập</button>' +
      '<button id="auth-switch" onclick="switchAuthMode()" class="w-full mt-2.5 text-xs font-medium text-hai hover:text-ai cursor-pointer">Chưa có tài khoản? Đăng ký</button></div>' +
      '<div id="auth-logged" class="hidden"><p class="text-sm text-sumi mb-4"><span id="auth-hello">Xin chào</span> <strong id="auth-name" class="text-ai"></strong></p>' +
      '<button id="auth-logout-btn" onclick="logout()" class="w-full py-2.5 rounded-xl bg-sakuraLight border border-sakura text-ai text-sm font-bold hover:bg-sakura transition-all cursor-pointer">Đăng xuất</button></div></div>';
    document.body.appendChild(modal);
    modal.addEventListener('click', e => { if (e.target === modal) toggleAuthModal(false); });
  }
  let authMode = 'login';
  window.toggleAuthModal = function (show) {
    const m = document.getElementById('auth-modal');
    m.classList.toggle('hidden', !show); m.classList.toggle('flex', show);
    document.getElementById('auth-form').classList.toggle('hidden', !!user);
    document.getElementById('auth-logged').classList.toggle('hidden', !user);
    if (user) document.getElementById('auth-name').textContent = user.user_metadata?.username || '';
  };
  window.switchAuthMode = function () {
    authMode = authMode === 'login' ? 'register' : 'login';
    document.getElementById('auth-submit').textContent = authMode === 'login' ? tr('login') : tr('register');
    document.getElementById('auth-switch').textContent = authMode === 'login' ? tr('noAccount') : tr('hasAccount');
  };
  function authError(msg) { const e = document.getElementById('auth-error'); e.textContent = msg; e.classList.remove('hidden'); }
  window.submitAuth = async function () {
    if (!sb) { authError(tr('noSupabase')); return; }
    const username = document.getElementById('auth-username').value.trim().toLowerCase();
    const password = document.getElementById('auth-password').value;
    if (!/^[a-z0-9_.-]{3,30}$/.test(username)) { authError(tr('badUsername')); return; }
    if (password.length < 6) { authError(tr('shortPassword')); return; }
    const email = username + '@users.n1app.local';
    const fn = authMode === 'login' ? sb.auth.signInWithPassword({ email, password })
                                    : sb.auth.signUp({ email, password, options: { data: { username } } });
    const { data, error } = await fn;
    if (error) { authError(authMode === 'login' ? tr('badLogin') : error.message); return; }
    if (authMode === 'register' && !data.session) { authError(tr('confirmEmail')); return; }
    toggleAuthModal(false); showToast(tr('hello') + ' ' + username + '!');
  };
  window.logout = async function () { if (sb) await sb.auth.signOut(); toggleAuthModal(false); };

  async function pullProgress() {
    if (!sb || !user) return;
    const { data, error } = await sb.from('progress').select('*').eq('user_id', user.id);
    if (error) return;
    (data || []).forEach(r => {
      const local = progress[r.item_id];
      if (!local || new Date(r.last_seen) > new Date(local.last_seen))
        progress[r.item_id] = { book: r.book, correct: r.correct, attempts: r.attempts, last_seen: r.last_seen };
    });
    saveLocal();
    for (const id of Object.keys(progress)) await syncRow(id);
    refreshStats();
  }
  function setUser(u) {
    user = u;
    const btn = document.getElementById('auth-btn');
    if (btn) btn.textContent = u ? (u.user_metadata?.username || tr('account')) : tr('login');
    if (u) pullProgress();
  }


  /* re-label injected UI when JP/VI toggle changes */
  function applyLang() {
    const set = (id, text) => { const el = document.getElementById(id); if (el) el.textContent = text; };
    set('review-wrong-btn', tr('reviewWrong'));
    set('auth-sub', tr('authSub'));
    set('auth-hello', tr('hello'));
    set('auth-logout-btn', tr('logout'));
    const un = document.getElementById('auth-username'); if (un) un.placeholder = tr('username');
    const pw = document.getElementById('auth-password'); if (pw) pw.placeholder = tr('password');
    const submit = document.getElementById('auth-submit');
    if (submit) submit.textContent = authMode === 'login' ? tr('login') : tr('register');
    const sw = document.getElementById('auth-switch');
    if (sw) sw.textContent = authMode === 'login' ? tr('noAccount') : tr('hasAccount');
    const authBtn = document.getElementById('auth-btn');
    if (authBtn && !user) authBtn.textContent = tr('login');
    const vgBtn = document.getElementById('vg-toggle-btn');
    if (vgBtn) { vgBtn.title = tr('panelKicker'); vgBtn.setAttribute('aria-label', tr('panelKicker')); }
    set('vg-kicker', tr('panelKicker'));
    const title = document.getElementById('vg-title');
    if (title && !vgLessonLabel) title.textContent = tr('panelTitle');
    const search = document.getElementById('vg-search');
    if (search) search.placeholder = tr('search');
    const closeBtn = document.getElementById('vg-close-btn');
    if (closeBtn) closeBtn.setAttribute('aria-label', tr('close'));
    if (vgOpen) vgRender();
    refreshStats();
  }
  const origSetLanguage = window.setLanguage;
  if (typeof origSetLanguage === 'function') {
    window.setLanguage = function (l) { origSetLanguage(l); applyLang(); };
  }

  /* ---------- 語彙・文法 panel: whole-lesson list, on-screen items underlined ---------- */
  const VG_STOP = new Set(['より','やら','とて','にて','だけ','ほど','など','まで','から','こと','もの','ため','よう','そう','さん','たち','これ','それ','あれ','ここ','そこ','あそこ','私','彼','彼女','ある','いる','する','なる','できる','ことに','うが','うと','して','した','している','なる','なって']);
  let vgData = null;         // { index, lessonCards } built once
  let vgLoading = null;
  let vgOpen = false;
  let vgDetail = null;
  let vgLesson = { vocab: [], grammar: [] };   // all items of current lesson
  let vgCurrentKeys = new Set();               // entry keys appearing on screen now
  let vgLessonLabel = '';
  let vgSearch = '';
  let vgRenderedKey = '';
  const vgLessonCache = new Map();

  function vgCleanVariants(raw, isGrammar) {
    const out = new Set();
    const add = v => { v = (v || '').trim(); if (v.length >= 2 && !VG_STOP.has(v) && !(isGrammar && ['というもの','いうもの'].includes(v))) out.add(v); };
    if (!isGrammar) {
      String(raw || '').split(/[・／/]/).forEach(part => {
        const w = part.trim();
        add(w.replace(/[〜～]/g, '').replace(/[()（）]/g, ''));
        add(w.replace(/[〜～]/g, '').replace(/[（(][^）)]*[）)]/g, ''));
        const base = w.replace(/[〜～()（）]/g, '');
        // conjugated forms: stem of る-verbs / い-adjectives (衰える→衰え)
        if (/[るい]$/.test(base) && base.length >= 3 && /[一-鿿]/.test(base.slice(0, -1))) add(base.slice(0, -1));
        // する-verbs often appear as bare kanji compound (徹底する→徹底)
        if (base.endsWith('する') && base.length >= 4) add(base.slice(0, -2));
        if (base.endsWith('した') && base.length >= 4) add(base.slice(0, -2));
        // adverbial 〜と/〜に forms appear bare (呆然と→呆然 in 【呆然】と)
        if (/[とに]$/.test(base) && base.length >= 3 && /[一-鿿]/.test(base.slice(0, -1))) add(base.slice(0, -1));
        // passive stem (慕う→慕われ, 読む→読まれ, 食べる→食べられ)
        const passive = { 'う':'われ','く':'かれ','ぐ':'がれ','す':'され','つ':'たれ','ぬ':'なれ','ぶ':'ばれ','む':'まれ','る':'られ' };
        const last = base.slice(-1);
        if (passive[last] && /[一-鿿]/.test(base.slice(0, -1))) add(base.slice(0, -1) + passive[last]);
      });
      return [...out];
    }
    String(raw || '').split(/[・／/]/).forEach(part => {
      if (!part.includes('〜') && !part.includes('～')) return;
      const noOpt = part.replace(/[（(][^）)]*[）)]/g, '');
      [part, noOpt].forEach(p => {
        const joined = p.replace(/[〜～…]/g, '').replace(/[()（）]/g, '');
        // precision first: short pure-kana fragments (なり/からの/ばかり/あって…)
        // coincide with ordinary text far more often than they mark the pattern;
        // only unambiguous ones are kept. というもの alone is generic (〜というものだ),
        // the duration pattern needs というものは.
        const KANA_OK = ['ゆえ','すら','だに','がてら','であれ','まじき','うにも'];
        if (!p.includes('…') && joined !== 'というもの' &&
            !(joined.length <= 3 && /^[ぁ-ん]+$/.test(joined) && !KANA_OK.includes(joined))) add(joined);
        // choice fragments: drop leading particle / trailing ない (に越したことはない→越したことは)
        const noParticle = joined.replace(/^[にをがはもとでへ]/, '');
        if (noParticle !== joined && noParticle.length >= 4) add(noParticle);
        [joined, noParticle].forEach(v => { if (v.endsWith('ない') && v.length >= 6) add(v.slice(0, -2)); });
        if (joined.endsWith('だ') && joined.length >= 4) add(joined.slice(0, -1));
        if (joined.endsWith('である') && joined.length >= 5) add(joined.slice(0, -3));
        p.split(/[〜～…]/).forEach(seg => {
          const s = seg.replace(/[()（）]/g, '').trim();
          if (s.length >= 3 && !(s.length <= 3 && /^[ぁ-ん]+$/.test(s) &&
              !['ゆえ','すら','だに','がてら','であれ','まじき','うにも'].includes(s))) add(s);
          if (s.endsWith('だ') && s.length >= 4) add(s.slice(0, -1));
        });
      });
    });
    return [...out];
  }

  function vgMakeEntry(card, kind, order) {
    return { kind, card, order, key: kind + '|' + card.question,
             variants: vgCleanVariants(card.question, kind === 'grammar') };
  }

  function vgBuildData(tetteiCards, shinkanzenCards) {
    const richness = c => (c.context ? 2 : 0) + (c.importance ? 1 : 0) + (c.reading ? 1 : 0) + (c.explanation ? 1 : 0);
    const lessonCards = { tettei: new Map(), shinkanzen: new Map() };
    const bestByKey = new Map();
    const ingest = (cards, kind, slug, accept) => {
      (cards || []).forEach((card, i) => {
        if (!accept(card)) return;
        const entry = vgMakeEntry(card, kind, i);
        if (!lessonCards[slug].has(card.lesson)) lessonCards[slug].set(card.lesson, []);
        lessonCards[slug].get(card.lesson).push(entry);
        const prev = bestByKey.get(entry.key);
        if (!prev || richness(card) > richness(prev.card)) bestByKey.set(entry.key, entry);
      });
    };
    ingest(tetteiCards, 'vocab', 'tettei', c => c.type === 'Vocabulary');
    ingest(shinkanzenCards, 'grammar', 'shinkanzen', c => /[〜～]/.test(c.question));
    const index = new Map();
    bestByKey.forEach(entry => {
      entry.variants.forEach(v => {
        if (!index.has(v[0])) index.set(v[0], []);
        index.get(v[0]).push({ variant: v, entry });
      });
    });
    index.forEach(list => list.sort((a, b) => b.variant.length - a.variant.length));
    return { index, lessonCards };
  }

  function vgMatchText(text, index, limits) {
    const lim = limits || { vocab: 60, grammar: 30 };
    const found = { vocab: [], grammar: [] };
    if (!text || !index) return found;
    const hits = { vocab: [], grammar: [] };
    for (let i = 0; i < text.length; i++) {
      const cands = index.get(text[i]);
      if (!cands) continue;
      for (const { variant, entry } of cands) {
        if (!text.startsWith(variant, i)) continue;
        const before = text[i - 1] || '', after = text[i + variant.length] || '';
        const rest = text.slice(i + variant.length, i + variant.length + 3);
        // katakana word inside a longer katakana string is a different word
        // (サイクル⊂リサイクル, マスター⊂マスターズ, エントリー⊂エントリーシート)
        if (/^[ァ-ヶー]+$/.test(variant) && (/[ァ-ヶー]/.test(before) || /[ァ-ヶー]/.test(after))) continue;
        if (entry.kind === 'vocab') {
          // pure-hiragana fragment inside kana text: まし⊂ました, まく⊂うまく,
          // いき⊂ないきらい, きり⊂っきり/めっきり, つく⊂つくれない
          if (/^[ぁ-ん]+$/.test(variant) && variant.length <= 2 &&
              (/[ぁ-んっ]/.test(before) || /^[たてらわれい]/.test(after))) continue;
          // ばれる after a kanji is the passive ending (呼ばれる), not the verb ばれる
          if (variant === 'ばれる' && /[一-鿿]/.test(before)) continue;
          // 2-char kanji+kana word glued to a preceding kanji is part of a
          // longer compound (切に⊂大切に)
          if (variant.length === 2 && /^[一-鿿][にへをがは]$/.test(variant) && /[一-鿿]/.test(before)) continue;
          const pos = entry.card.pos || '';
          // noun entry that is really a verb stem here: 教えている/含みます/
          // 遅れる/許しかねない/覚えた/まとめ(る)/出来ました・出来上がり
          if ((pos === '名詞' || variant === '出来') && variant === entry.card.question &&
              /^(て|ます|ました|まし|上が|る|れ|た|切|かね|ない|たい)/.test(rest)) continue;
          // い-adjective stem followed by a particle is a noun use, not the
          // adjective (目覚ましが鳴る, 適切なのは)
          if (pos === 'い形容詞' && variant !== entry.card.question && /^[がはをの]/.test(after)) continue;
          // adverb 〜と stem before adjective ending: 軽々しく ≠ 軽々と
          if (entry.card.question === variant + 'と' && /^[しく]/.test(after)) continue;
          // fixed compounds / alternate-reading senses the card does not cover
          if (variant === '原書' && before === '藤' && after === '店') continue;
          if (variant === '文書' && before === '人') continue;
          if (variant === '株式' && rest.startsWith('会社')) continue;
          if (variant === '上手' && /^[なにだで]/.test(after)) continue;   // じょうず, card is かみて
          if (variant === '人気' && rest.startsWith('が高')) continue;     // にんき, card is ひとけ
        }
        hits[entry.kind].push({ entry, pos: i, len: variant.length, matched: variant });
      }
    }
    for (const kind of ['vocab', 'grammar']) {
      hits[kind].sort((a, b) => a.pos - b.pos || b.len - a.len);
      const seen = new Set(); let coveredUntil = -1;
      for (const h of hits[kind]) {
        if (seen.has(h.entry.key)) continue;
        if (h.pos < coveredUntil) continue;
        seen.add(h.entry.key); coveredUntil = h.pos + h.len;
        found[kind].push(h);
      }
      found[kind] = found[kind].slice(0, lim[kind]);
    }
    return found;
  }

  function vgQuizItemText(q) {
    return [q.context || '', q.question || '', ...(q.choices || []), q.answerText || ''].join('\n');
  }
  // union of matches across every question of a lesson, first-appearance order
  function vgAggregate(quizItems, index) {
    const out = { vocab: [], grammar: [] };
    const seen = { vocab: new Set(), grammar: new Set() };
    (quizItems || []).forEach(q => {
      const m = vgMatchText(vgQuizItemText(q), index, { vocab: 999, grammar: 999 });
      for (const kind of ['vocab', 'grammar']) m[kind].forEach(h => {
        if (!seen[kind].has(h.entry.key)) { seen[kind].add(h.entry.key); out[kind].push(h.entry); }
      });
    });
    return out;
  }
  // whole-lesson list: the lesson's own cards first (when the book has them),
  // then anything else matched across the lesson's questions
  function vgLessonItems(bookId, lessonName, quizItems, data) {
    const out = { vocab: [], grammar: [] };
    const seen = { vocab: new Set(), grammar: new Set() };
    const push = e => { if (!seen[e.kind].has(e.key)) { seen[e.kind].add(e.key); out[e.kind].push(e); } };
    const own = data.lessonCards[bookId] && data.lessonCards[bookId].get(lessonName);
    if (own) own.forEach(push);
    const agg = vgAggregate(quizItems, data.index);
    agg.vocab.forEach(push); agg.grammar.forEach(push);
    return out;
  }

  function vgStripHtml(html) {
    const tmp = document.createElement('div');
    tmp.innerHTML = String(html || '').replace(/<br\s*\/?>/gi, '\n');
    return tmp.textContent || '';
  }
  function vgCurrent() {
    const q = (typeof practiceState !== 'undefined' && practiceState.questions)
      ? practiceState.questions[practiceState.currentIndex] : null;
    if (!q) return { q: null, text: '', bookId: null, lessonName: '' };
    const parts = [vgStripHtml(q.prompt)];
    if (q.passage) {
      const walk = v => { if (typeof v === 'string') parts.push(vgStripHtml(v));
        else if (Array.isArray(v)) v.forEach(walk);
        else if (v && typeof v === 'object') Object.values(v).forEach(walk); };
      walk(q.passage);
    }
    (q.options || []).forEach(o => parts.push(vgStripHtml(o)));
    return { q, text: parts.join('\n'),
             bookId: q.bookId || practiceState.bookId || null,
             lessonName: q.lessonName || '' };
  }

  async function vgEnsureData() {
    if (vgData) return vgData;
    if (!vgLoading) {
      vgLoading = (async () => {
        const [t, s] = await Promise.all([loadBook('tettei'), loadBook('shinkanzen')]);
        vgData = vgBuildData(t.cards, s.cards);
        return vgData;
      })();
    }
    return vgLoading;
  }

  const VG_CSS = `
    #vg-backdrop { position:fixed; inset:0; z-index:60; background:rgba(25,43,82,.28); backdrop-filter:blur(1px);
      opacity:0; pointer-events:none; transition:opacity .3s ease; }
    html.dark #vg-backdrop { background:rgba(4,8,16,.6); }
    #vg-backdrop.vg-show { opacity:1; pointer-events:auto; }
    #vg-drawer { position:fixed; top:0; right:0; z-index:61; height:100%; width:100%; max-width:28rem;
      background:rgb(var(--c-gofun)); border-left:1px solid rgb(var(--c-suna));
      box-shadow:-12px 0 32px rgba(25,43,82,.18); transform:translateX(105%);
      transition:transform .32s cubic-bezier(.16,1,.3,1); display:flex; flex-direction:column; }
    #vg-drawer.vg-show { transform:translateX(0); }
    .vg-item { width:100%; text-align:left; background:rgb(var(--c-shiro)); border:1px solid rgb(var(--c-suna));
      border-radius:1rem; padding:.8rem 1rem; cursor:pointer; transition:all .15s ease; }
    .vg-item:hover { border-color:rgb(var(--c-sakura)); background:rgb(var(--c-sakuraLight) / .45); }
    .vg-item.vg-onscreen { border-left:4px solid #FFD43B; }
    .vg-word-onscreen { text-decoration:underline; text-decoration-color:#FFD43B;
      text-decoration-thickness:3px; text-underline-offset:4px; }
    .vg-chip { display:inline-flex; align-items:center; gap:.25rem; padding:.1rem .55rem; border-radius:9999px;
      font-size:.72rem; font-weight:700; border:1px solid rgb(var(--c-suna));
      background:rgb(var(--c-washiWarm)); color:rgb(var(--c-ai)); }
    .vg-chip-now { background:#FFD43B; border-color:#FFD43B; color:#192B52; }
    .vg-stars { color:#D9A400; letter-spacing:.08em; font-size:.85rem; }
    html.dark .vg-stars { color:rgb(var(--c-sakura)); }
  `;

  function vgInject() {
    if (document.getElementById('vg-drawer')) return;
    const style = document.createElement('style'); style.textContent = VG_CSS; document.head.appendChild(style);
    // hamburger button, top-right of practice header, just before theme toggle
    const headerRow = document.querySelector('#practice-view header .max-w-5xl');
    if (headerRow) {
      const btn = document.createElement('button');
      btn.id = 'vg-toggle-btn';
      btn.className = 'relative inline-flex items-center justify-center w-9 h-9 rounded-full text-ai bg-shiro hover:bg-washiWarm border border-suna shadow-washi transition-all cursor-pointer shrink-0';
      btn.title = tr('panelKicker');
      btn.setAttribute('aria-label', tr('panelKicker'));
      btn.innerHTML = '<svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2">' +
        '<path stroke-linecap="round" d="M4 6h16M4 12h16M4 18h16"/></svg>' +
        '<span id="vg-count-badge" class="hidden absolute -top-1.5 -right-1.5 min-w-[1.15rem] px-1 py-0.5 rounded-full text-[10px] font-bold bg-sakura text-ai border border-shiro leading-none text-center"></span>';
      btn.addEventListener('click', () => vgToggle(true));
      const themeBtn = headerRow.querySelector('.theme-toggle-btn');
      headerRow.insertBefore(btn, themeBtn || null);
    }
    const backdrop = document.createElement('div');
    backdrop.id = 'vg-backdrop';
    backdrop.addEventListener('click', () => vgToggle(false));
    const drawer = document.createElement('aside');
    drawer.id = 'vg-drawer';
    drawer.setAttribute('aria-label', tr('panelTitle'));
    drawer.innerHTML =
      '<div class="px-5 sm:px-6 py-4 bg-shiro border-b border-suna">' +
        '<div class="flex items-center justify-between gap-3">' +
          '<div class="min-w-0"><span id="vg-kicker" class="text-[10px] font-semibold uppercase tracking-[0.18em] text-sakura">' + tr('panelKicker') + '</span>' +
          '<h3 id="vg-title" class="font-serifJp text-base sm:text-lg font-bold text-sumi truncate mt-0.5">' + tr('panelTitle') + '</h3></div>' +
          '<button id="vg-close-btn" class="p-2 rounded-lg text-hai hover:text-sumi hover:bg-gofun border border-transparent hover:border-suna transition-colors shrink-0 cursor-pointer" aria-label="' + tr('close') + '">' +
          '<svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.8"><path stroke-linecap="round" stroke-linejoin="round" d="M6 18L18 6M6 6l12 12"/></svg></button></div>' +
        '<div id="vg-search-row" class="relative mt-3">' +
          '<svg class="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-hai pointer-events-none" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M21 21l-4.35-4.35M17 10.5a6.5 6.5 0 11-13 0 6.5 6.5 0 0113 0z"/></svg>' +
          '<input id="vg-search" type="text" placeholder="' + tr('search') + '" autocomplete="off" ' +
          'class="w-full pl-9 pr-3 py-2 rounded-full bg-gofun border border-suna text-sm text-sumi placeholder:text-hai/70 focus:outline-none focus:border-sakura"></div></div>' +
      '<div id="vg-content" class="p-5 sm:p-6 flex-1 overflow-y-auto"></div>';
    document.body.appendChild(backdrop);
    document.body.appendChild(drawer);
    drawer.querySelector('#vg-close-btn').addEventListener('click', () => vgToggle(false));
    drawer.querySelector('#vg-search').addEventListener('input', e => {
      vgSearch = e.target.value.trim().toLowerCase();
      if (!vgDetail) vgRender();
    });
    document.addEventListener('keydown', e => { if (e.key === 'Escape' && vgOpen) vgToggle(false); });
  }

  function vgToggle(show) {
    vgOpen = show;
    const d = document.getElementById('vg-drawer'), b = document.getElementById('vg-backdrop');
    if (!d) return;
    d.classList.toggle('vg-show', show);
    b.classList.toggle('vg-show', show);
    if (show) { vgDetail = null; vgRefresh(true); }
  }

  function vgUpdateBadge() {
    const badge = document.getElementById('vg-count-badge');
    if (!badge) return;
    const n = vgLesson.vocab.length + vgLesson.grammar.length;
    badge.textContent = n > 99 ? '99+' : n;
    badge.classList.toggle('hidden', !vgData || n === 0);
  }

  async function vgRefresh(force) {
    const cur = vgCurrent();
    const key = cur.q ? (cur.q.id || '') + '|' + practiceState.currentIndex : '';
    if (!force && key === vgRenderedKey) return;
    vgRenderedKey = key;
    const content = document.getElementById('vg-content');
    if (vgOpen && content && !vgData)
      content.innerHTML = '<p class="text-sm text-hai text-center py-10">' + tr('loading') + '</p>';
    try {
      await vgEnsureData();
      if (cur.bookId && !loaded[cur.bookId]) await loadBook(cur.bookId);
    } catch (e) {
      if (vgOpen && content) content.innerHTML = '<p class="text-sm text-beni text-center py-10">' + tr('loadError') + '</p>';
      return;
    }
    const now = vgCurrent();   // question may have changed while loading
    const m = vgMatchText(now.text, vgData.index);
    vgCurrentKeys = new Set([...m.vocab, ...m.grammar].map(h => h.entry.key));
    const cacheKey = (now.bookId || '') + '|' + now.lessonName;
    if (!vgLessonCache.has(cacheKey)) {
      const raw = (loaded[now.bookId] && loaded[now.bookId].quiz || [])
        .filter(q => q.lesson === now.lessonName);
      vgLessonCache.set(cacheKey, vgLessonItems(now.bookId, now.lessonName, raw, vgData));
    }
    vgLesson = vgLessonCache.get(cacheKey);
    // safety net: never show an empty panel when the current question has matches
    if (!vgLesson.vocab.length && !vgLesson.grammar.length && (m.vocab.length || m.grammar.length))
      vgLesson = { vocab: m.vocab.map(h => h.entry), grammar: m.grammar.map(h => h.entry) };
    vgLessonLabel = now.lessonName;
    vgRenderedKey = now.q ? (now.q.id || '') + '|' + practiceState.currentIndex : '';
    const title = document.getElementById('vg-title');
    if (title) title.textContent = vgLessonLabel || tr('panelTitle');
    vgUpdateBadge();
    if (vgOpen) vgRender();
  }

  function vgMatchesSearch(entry) {
    if (!vgSearch) return true;
    const c = entry.card;
    return [c.question, c.reading, c.hanViet, c.meaningVi, c.pos,
            ...(c.sensesVi || [])]
      .some(v => v && String(v).toLowerCase().includes(vgSearch));
  }

  function vgRender() {
    const content = document.getElementById('vg-content');
    if (!content) return;
    const searchRow = document.getElementById('vg-search-row');
    if (searchRow) searchRow.classList.toggle('hidden', !!vgDetail);
    if (vgDetail) { vgRenderDetail(content, vgDetail); return; }
    
    const group = (title, entries, kind) => {
      const shown = entries.filter(vgMatchesSearch)
        .slice().sort((a, b) => (vgCurrentKeys.has(b.key) ? 1 : 0) - (vgCurrentKeys.has(a.key) ? 1 : 0));
      if (!shown.length) return '';
      return '<h4 class="font-serifJp text-sm font-bold text-ai mb-2.5 flex items-center gap-2">' + title +
        '<span class="vg-chip">' + shown.length + (vgSearch ? ' / ' + entries.length : '') + '</span></h4>' +
        '<div class="space-y-2 mb-6">' + shown.map(entry => {
          const c = entry.card, on = vgCurrentKeys.has(entry.key);
          const firstSense = (c.sensesVi && c.sensesVi[0]) || c.meaningVi;
          const sub = kind === 'vocab'
            ? [c.reading, c.hanViet, firstSense || c.pos].filter(Boolean).join(' · ')
            : (firstSense || '');
          return '<button class="vg-item' + (on ? ' vg-onscreen' : '') + '" data-vg-key="' + esc(entry.key) + '">' +
            '<span class="flex items-center justify-between gap-2">' +
            '<span class="font-serifJp font-bold text-sumi' + (on ? ' vg-word-onscreen' : '') + '">' + esc(c.question) + '</span>' +
            '<span class="flex items-center gap-1.5 shrink-0">' +
              (on ? '<span class="vg-chip vg-chip-now">' + tr('onScreen') + '</span>' : '') +
              (c.importance ? '<span class="vg-stars">' + esc(c.importance) + '</span>' : '') + '</span></span>' +
            (sub ? '<span class="block text-xs text-hai mt-0.5 truncate">' + esc(sub) + '</span>' : '') +
            '</button>';
        }).join('') + '</div>';
    };
    const total = vgLesson.vocab.length + vgLesson.grammar.length;
    const html = group(tr('vocab'), vgLesson.vocab, 'vocab') + group(tr('grammar'), vgLesson.grammar, 'grammar');
    content.innerHTML = html || '<div class="text-center py-12"><p class="text-3xl mb-3">🍃</p>' +
      '<p class="text-sm text-hai leading-relaxed">' +
      (total === 0 ? tr('emptyLesson') : tr('emptySearch')) + '</p></div>';
    const byKey = new Map([...vgLesson.vocab, ...vgLesson.grammar].map(e => [e.key, e]));
    content.querySelectorAll('.vg-item').forEach(el => el.addEventListener('click', () => {
      vgDetail = byKey.get(el.dataset.vgKey);
      vgRender();
      content.scrollTop = 0;
    }));
  }

  function vgRenderDetail(content, entry) {
    const c = entry.card, kind = entry.kind;
    const section = (label, body) => body
      ? '<div class="mb-5"><h5 class="text-[10px] font-bold uppercase tracking-[0.18em] text-hai mb-1.5">' + label +
        '</h5><div class="text-sm text-sumi leading-relaxed passage-text">' + body + '</div></div>' : '';
    content.innerHTML =
      '<button id="vg-back-btn" class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold text-ai bg-shiro hover:bg-washiWarm border border-suna shadow-washi transition-all cursor-pointer mb-4">' +
      '<svg class="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="2"><path stroke-linecap="round" stroke-linejoin="round" d="M10 19l-7-7m0 0l7-7m-7 7h18"/></svg>' + tr('backToList') + '</button>' +
      '<div class="bg-shiro border border-suna rounded-2xl shadow-washi p-5 mb-4">' +
        '<div class="flex items-start justify-between gap-3">' +
          '<h4 class="font-serifJp text-2xl font-bold text-sumi leading-snug' +
            (vgCurrentKeys.has(entry.key) ? ' vg-word-onscreen' : '') + '">' + esc(c.question) + '</h4>' +
          (c.importance ? '<span class="vg-stars shrink-0 mt-1">' + esc(c.importance) + '</span>' : '') + '</div>' +
        (c.reading && c.reading !== c.question
          ? '<p class="font-serifJp text-base text-ai mt-1">' + esc(c.reading) + '</p>' : '') +
        '<div class="flex flex-wrap gap-1.5 mt-3">' +
          '<span class="vg-chip">' + (kind === 'vocab' ? tr('vocab') : tr('grammar')) + '</span>' +
          (vgCurrentKeys.has(entry.key) ? '<span class="vg-chip vg-chip-now">' + tr('onScreen') + '</span>' : '') +
          (c.hanViet ? '<span class="vg-chip">' + tr('hanViet') + ' ' + esc(c.hanViet) + '</span>' : '') +
          (c.pos ? '<span class="vg-chip">' + esc(c.pos) + '</span>' : '') +
          '<span class="vg-chip">' + esc(kind === 'vocab' ? '徹底トレーニング' : '新完全マスター') + '</span></div>' +
      '</div>' +
      section(tr('meaning'), (c.sensesVi && c.sensesVi.length)
        ? (c.sensesVi.length > 1
            ? '<ol class="list-decimal pl-5 space-y-1">' +
              c.sensesVi.map(s => '<li>' + esc(s) + '</li>').join('') + '</ol>'
            : esc(c.sensesVi[0]))
        : (c.meaningVi ? esc(c.meaningVi) : '')) +
      section(tr('formation'), c.formationVi ? esc(c.formationVi) : '') +
      section(tr('example'), (c.examples && c.examples.length)
        ? c.examples.map(ex =>
            '<div class="mb-2.5 last:mb-0"><span class="font-serifJp">' + fmt(ex.jp) + '</span>' +
            '<span class="block text-hai mt-0.5">' + esc(ex.vi) + '</span></div>').join('')
        : ((c.exampleJp || c.exampleVi)
            ? (c.exampleJp ? '<span class="font-serifJp">' + fmt(c.exampleJp) + '</span>' : '') +
              (c.exampleVi ? '<span class="block text-hai mt-1">' + esc(c.exampleVi) + '</span>' : '') : '')) +
      section(tr('note'), c.noteVi ? esc(c.noteVi) : '') +
      section(tr('explanation'), c.explanationJp ? fmt(c.explanationJp) : '') +
      section(tr('source'), esc(c.lesson || ''));
    content.querySelector('#vg-back-btn').addEventListener('click', () => { vgDetail = null; vgRender(); });
  }

  // refresh lesson list + on-screen highlight whenever the question changes
  ['renderPracticeQuestion', 'renderReadingQuestion'].forEach(name => {
    const orig = window[name];
    if (typeof orig !== 'function') return;
    window[name] = function () {
      const r = orig.apply(this, arguments);
      if (vgData || vgOpen) { vgDetail = null; vgRefresh(false); }
      return r;
    };
  });
  window.__vg = { buildData: vgBuildData, matchText: vgMatchText, variants: vgCleanVariants,
                  aggregate: vgAggregate, lessonItems: vgLessonItems, quizItemText: vgQuizItemText };

  document.addEventListener('DOMContentLoaded', async () => {
    injectAuth(); vgInject(); applyLang(); refreshStats();
    if (sb) {
      const { data } = await sb.auth.getSession();
      setUser(data.session?.user || null);
      sb.auth.onAuthStateChange((_e, session) => setUser(session?.user || null));
    }
  });
})();

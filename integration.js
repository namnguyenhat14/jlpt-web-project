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
        const ctx = q.context ? '<span class="block text-sm text-hai mb-3 leading-relaxed">' + fmt(q.context) + '</span>' : '';
        return { id: q.id, prompt: ctx + fmt(q.question), options: opts.map(esc),
                 answerIndex: Math.max(0, map.indexOf(parseInt(q.answer, 10) - 1)),
                 translation: '', explanation: q.explanation || ('Đáp án: ' + (q.answerText || '')),
                 instructionVi: q.type || '' };
      });
    });
    loaded[slug] = data;
    refreshLessonStatus(book);
    return data;
  }
  function refreshLessonStatus(book) {
    book.lessons.forEach(l => {
      if (!l.questions.length) return;
      const done = l.questions.filter(q => progress[q.id]).length;
      const right = l.questions.filter(q => progress[q.id] && progress[q.id].correct).length;
      l.status = done === 0 ? 'not-started' : (right === l.questions.length ? 'done' : 'in-progress');
    });
  }
  function refreshStats() {
    const items = Object.values(progress);
    totalSolvedCount = items.length;
    const el = document.getElementById('stat-total-solved');
    if (el) el.textContent = totalSolvedCount;
    booksData.forEach(refreshLessonStatus);
    if (typeof renderBooks === 'function' && !document.getElementById('home-view').classList.contains('hidden')) renderBooks();
  }

  /* ---------- wrap original practice flow ---------- */
  const origStart = window.startPractice;
  window.startPractice = async function (opts) {
    try {
      if (opts.mode === 'random_all' || opts.mode === 'wrong') { for (const b of booksData) await loadBook(b.id); }
      else if (opts.bookId) await loadBook(opts.bookId);
    } catch (e) { showToast('Không tải được dữ liệu sách.'); return; }
    if (opts.mode === 'wrong') {
      const wrongIds = Object.keys(progress).filter(id => !progress[id].correct);
      if (!wrongIds.length) { showToast('Chưa có câu sai nào để ôn.'); return; }
      origStart({ mode: 'random_all' });
      const pool = [];
      booksData.forEach(b => b.lessons.forEach(l => l.questions.forEach(q => {
        if (wrongIds.includes(q.id)) pool.push({ ...q, bookId: b.id, bookTitleShort: b.titleShort, bookTitleJp: b.titleJp, level: b.level, skillCategory: b.skillCategory, skillVi: b.skillVi, skillJp: b.skillJp, lessonId: l.id, lessonNum: l.num, lessonName: l.name, passage: null, theory: null });
      })));
      practiceState.mode = 'wrong'; practiceState.questions = shuffleArray(pool).slice(0, 50);
      practiceState.currentIndex = 0; practiceState.score = 0; practiceState.answered = false;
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
    for (const slug of ['tettei', 'shinkanzen']) {
      const data = await loadBook(slug);
      (data.cards || []).forEach(c => cards.push({
        id: c.id, level: slug, word: c.question, reading: c.reading || c.question,
        meaning: [c.importance, c.pos, c.meaning].filter(Boolean).join(' · ') || (c.explanation || '').slice(0, 200),
        example: (c.context || '').split('\n')[0] || '', fullExample: c.context || c.explanation || ''
      }));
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
      if (!progress[id] || progress[id].correct !== (v.status === 'mastered'))
        record(id, id.split(':')[0], v.status === 'mastered');
    });
  };

  /* ---------- auth UI (same design language) ---------- */
  function injectAuth() {
    const nav = document.querySelector('header nav');
    if (!nav) return;
    const wrap = document.createElement('span');
    wrap.className = 'inline-flex items-center gap-1.5';
    wrap.innerHTML =
      '<button onclick="reviewWrong()" class="px-3 py-1.5 rounded-full text-xs sm:text-sm font-medium text-sumi hover:bg-shiro border border-transparent hover:border-suna transition-all cursor-pointer">Ôn câu sai</button>' +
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
      '<div id="auth-logged" class="hidden"><p class="text-sm text-sumi mb-4">Xin chào <strong id="auth-name" class="text-ai"></strong></p>' +
      '<button onclick="logout()" class="w-full py-2.5 rounded-xl bg-sakuraLight border border-sakura text-ai text-sm font-bold hover:bg-sakura transition-all cursor-pointer">Đăng xuất</button></div></div>';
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
    document.getElementById('auth-submit').textContent = authMode === 'login' ? 'Đăng nhập' : 'Đăng ký';
    document.getElementById('auth-switch').textContent = authMode === 'login' ? 'Chưa có tài khoản? Đăng ký' : 'Đã có tài khoản? Đăng nhập';
  };
  function authError(msg) { const e = document.getElementById('auth-error'); e.textContent = msg; e.classList.remove('hidden'); }
  window.submitAuth = async function () {
    if (!sb) { authError('Chưa cấu hình Supabase (config.js).'); return; }
    const username = document.getElementById('auth-username').value.trim().toLowerCase();
    const password = document.getElementById('auth-password').value;
    if (!/^[a-z0-9_.-]{3,30}$/.test(username)) { authError('Tên đăng nhập: 3–30 ký tự, chỉ chữ thường/số/._-'); return; }
    if (password.length < 6) { authError('Mật khẩu tối thiểu 6 ký tự.'); return; }
    const email = username + '@users.n1app.local';
    const fn = authMode === 'login' ? sb.auth.signInWithPassword({ email, password })
                                    : sb.auth.signUp({ email, password, options: { data: { username } } });
    const { data, error } = await fn;
    if (error) { authError(authMode === 'login' ? 'Sai tên đăng nhập hoặc mật khẩu.' : error.message); return; }
    if (authMode === 'register' && !data.session) { authError('Đăng ký xong nhưng chưa vào được: hãy tắt "Confirm email" trong Supabase.'); return; }
    toggleAuthModal(false); showToast('Xin chào ' + username + '!');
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
    if (btn) btn.textContent = u ? (u.user_metadata?.username || 'Tài khoản') : 'Đăng nhập';
    if (u) pullProgress();
  }

  document.addEventListener('DOMContentLoaded', async () => {
    injectAuth(); refreshStats();
    if (sb) {
      const { data } = await sb.auth.getSession();
      setUser(data.session?.user || null);
      sb.auth.onAuthStateChange((_e, session) => setUser(session?.user || null));
    }
  });
})();

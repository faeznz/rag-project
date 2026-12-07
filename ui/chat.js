'use strict';

const get = id => document.getElementById(id);
const theme = get('theme');
const form = get('chat');
const mode = get('mode');
const input = get('question');
const transcript = get('transcript');
const status = get('status');
const error = get('error');
const reset = get('reset');
const send = get('send');
const history = [];
const conversation = document.querySelector('.conversation');
const prompts = document.querySelector('.prompts');
const motion = matchMedia('(prefers-reduced-motion: reduce)');
let toastTimer;
function notify(text, problem = false) {
  const toast = get('toast');
  clearTimeout(toastTimer);
  toast.dataset.problem = String(problem);
  toast.textContent = text;
  toastTimer = setTimeout(() => { toast.textContent = ''; }, 6000);
}
const modeHelp = {
  mandiri: 'Cari berdasarkan pertanyaan saat ini saja.',
  lanjutan: 'Gunakan pertanyaan sebelumnya di halaman ini untuk memahami pertanyaan lanjutan.',
};

let dark = false;
function showTheme() {
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  theme.setAttribute('aria-pressed', String(dark));
}
showTheme();
theme.addEventListener('click', () => {
  dark = !dark;
  showTheme();
});
mode.addEventListener('change', () => { get('mode-help').textContent = modeHelp[mode.value]; });
input.addEventListener('input', () => { input.setCustomValidity(''); });

function node(tag, text, className = '') {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function reveal(element, block = 'nearest') {
  if (!get('panel-chat').hidden) {
    element.scrollIntoView({block, behavior: motion.matches ? 'instant' : 'smooth'});
  }
}

function startTurn(question) {
  const turn = node('article', '', 'turn');
  turn.append(node('h2', 'Pertanyaan'), node('p', question, 'message'));
  const pending = node('div', '', 'reply pending');
  pending.setAttribute('aria-hidden', 'true');
  pending.append(node('span', 'Menelusuri pedoman'), node('span', '', 'typing-dots'));
  for (let i = 0; i < 3; i++) pending.lastElementChild.append(node('i', ''));
  turn.append(pending);
  get('empty').hidden = true;
  transcript.append(turn);
  reveal(pending, 'end');
  return pending;
}

function appendAnswer(container, result, title, heading = 'h2') {
  const ids = new Map(result.sources.map((source, i) => [source.id, `[${i + 1}]`]));
  const text = result.answer.replace(/\[([a-z0-9_]+-\d{4,})\]/g, (match, id) => ids.get(id) ?? match);
  container.append(node(heading, title), node('p', text, 'message'));
  if (result.sources.length) {
    const list = node('ol', '');
    for (const source of result.sources) {
      const location = [source.title, source.page ? `hlm. ${source.page}` : null, source.section,
        `${source.file}, baris ${source.start}–${source.end}`].filter(Boolean).join(' · ');
      list.append(node('li', location));
    }
    container.append(node(heading, 'Sumber'), list);
  }
}

function finishTurn(pending, result) {
  const conversationBounds = conversation.getBoundingClientRect();
  const bounds = pending.getBoundingClientRect();
  const follow = bounds.bottom > Math.max(0, conversationBounds.top)
    && bounds.top < Math.min(innerHeight, conversationBounds.bottom);
  const reply = node('div', '', 'reply reply-arrival');
  appendAnswer(reply, result, 'Jawaban');
  pending.replaceWith(reply);
  if (follow) reveal(reply.firstElementChild, 'nearest');
}

reset.addEventListener('click', () => {
  history.length = 0;
  transcript.replaceChildren();
  get('empty').hidden = false;
  input.value = '';
  input.setCustomValidity('');
  error.hidden = true;
  status.textContent = 'Percakapan dihapus.';
  notify('Percakapan dihapus.');
  reset.disabled = true;
  input.focus();
  refreshSuggestions();
});

form.addEventListener('submit', async event => {
  event.preventDefault();
  if (send.disabled) return;
  const question = input.value.trim();
  if (!question) {
    input.setCustomValidity('Tulis pertanyaan terlebih dahulu.');
    input.reportValidity();
    return;
  }
  const selected = mode.value;
  error.hidden = true;
  status.textContent = 'Menelusuri pedoman.';
  send.disabled = reset.disabled = mode.disabled = true;
  input.readOnly = true;
  input.value = '';
  const pending = startTurn(question);
  try {
    const response = await fetch('/api/chat', {
      method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({question, mode: selected, history: selected === 'lanjutan' ? history : []}),
    });
    if (response.status === 401) throw new Error('Akses ditolak. Muat ulang halaman dan masuk kembali.');
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Pertanyaan tidak dapat diproses.');
    finishTurn(pending, data);
    history.push(question);
    if (history.length > 6) history.shift();
    status.textContent = '';
  } catch (failure) {
    pending.parentElement.remove();
    get('empty').hidden = transcript.childElementCount > 0;
    input.value = question;
    status.textContent = '';
    const message = failure instanceof TypeError || failure instanceof SyntaxError
      ? 'Server tidak dapat dihubungi. Periksa koneksi lalu coba lagi.' : failure.message;
    error.textContent = `Gagal menjawab. ${message} Pertanyaan tetap ada di kolom.`;
    error.hidden = false;
  } finally {
    send.disabled = mode.disabled = false;
    input.readOnly = false;
    reset.disabled = !history.length;
  }
});

const tabs = [...document.querySelectorAll('[role="tab"]')];
const filter = get('source-doc');
const statusNames = {starting: 'Disiapkan', building: 'Sedang dibangun', ready: 'Siap', failed: 'Gagal'};
const pages = {embedding: 1, sources: 1, config: 1};
const requests = {};
let embeddingTimer;
let embeddingState;
let embeddingSnapshot;

function renderBuildEvents(events) {
  const list = get('build-events');
  get('build-log-empty').hidden = events.length > 0;
  const ids = new Set(events.map(event => String(event.id)));
  for (const item of [...list.children]) {
    if (!ids.has(item.dataset.id)) item.remove();
  }
  const existing = new Set([...list.children].map(item => item.dataset.id));
  for (const event of events) {
    if (existing.has(String(event.id))) continue;
    const item = node('li', '');
    item.dataset.id = event.id;
    const time = node('time', new Date(event.at).toLocaleTimeString('id-ID'));
    time.dateTime = event.at;
    const title = node('strong', [event.message, event.chunk, event.model].filter(Boolean).join(' · '));
    item.append(time, title);
    if (event.context) {
      item.append(node('p', event.context, 'message'));
    }
    if (event.vectors?.length) {
      const details = node('details', '');
      details.append(node('summary', `${event.vectors.length} vektor · ${event.dimension} dimensi`));
      for (const vector of event.vectors) {
        const row = node('div', '', 'build-vector');
        row.append(node('span', vector.chunk), node('code', vector.values.map(v => v.toPrecision(5)).join(', ')));
        details.append(row);
      }
      item.append(details);
    }
    list.prepend(item);
  }
}

for (const button of document.querySelectorAll('[data-refresh]')) {
  button.addEventListener('click', () => inspect(button.dataset.refresh));
}

async function inspect(view, background = false) {
  if (view === 'embedding') clearTimeout(embeddingTimer);
  requests[view]?.abort();
  const request = new AbortController();
  requests[view] = request;
  const panel = document.querySelector(`[data-view="${view}"]`);
  let message = panel.querySelector('[role="status"]');
  let body = panel.querySelector('.inspect-body');
  if (!message) {
    message = node('p', '', 'muted');
    message.setAttribute('role', 'status');
    body = node('div', '', 'inspect-body');
    panel.append(message, body);
  }
  if (!background && !(view === 'embedding' && ['starting', 'building'].includes(embeddingState))) {
    message.textContent = 'Memuat data…';
  }
  const params = new URLSearchParams({page: pages[view], doc: view === 'sources' ? filter.value : ''});
  try {
    const response = await fetch(`/api/inspect/${view}?${params}`, {signal: request.signal});
    if (!response.ok) throw new Error(response.status === 401 ? 'Masuk kembali untuk melihat data.' : 'Data tidak bisa dimuat.');
    const data = await response.json();
    if (request.signal.aborted) return;
    if (view === 'embedding') {
      const building = ['starting', 'building'].includes(data.state);
      if (!get('panel-embedding').hidden) {
        embeddingTimer = setTimeout(() => inspect('embedding', true), building ? 2000 : 5000);
      }
      const snapshot = JSON.stringify(data);
      if (background && embeddingSnapshot === snapshot) return;
      embeddingSnapshot = snapshot;
      renderBuildEvents(data.events || []);
      if (data.state === 'ready' && ['starting', 'building'].includes(embeddingState)) {
        notify('Indeks embedding sudah siap.');
      } else if (data.state === 'failed' && embeddingState !== 'failed') {
        notify('Pembuatan indeks gagal. Periksa detail di tab Embedding.', true);
      }
      embeddingState = data.state;
    }
    body.replaceChildren();
    if (view === 'config') {
      message.textContent = data.detail || '';
      const list = node('dl', '');
      for (const [label, value] of Object.entries({
        'Strategi RAG': data.strategy, 'Status indeks': statusNames[data.state], 'Model chat': data.chat_model,
        'Model embedding': data.embedding_model, 'Model reranker': data.rerank_model,
        'Model pengayaan di indeks': data.enrichment_model, 'Dimensi vektor': data.dimension,
        Tokenizer: data.tokenizer, 'Target token': data.target, 'Overlap token': data.overlap,
      })) {
        const row = node('div', '');
        row.append(node('dt', label), node('dd', String(value ?? 'Tidak tersedia')));
        list.append(row);
      }
      body.append(list);
      return;
    }
    if (view === 'sources' && filter.options.length === 1) {
      for (const doc of data.documents) filter.add(new Option(doc.title, doc.id));
    }
    if (!data.rows?.length) {
      const detail = data.detail || 'Tidak ada potongan pada halaman ini.';
      if (message.textContent !== detail) message.textContent = detail;
      if (view === 'embedding' && ['starting', 'building'].includes(data.state) && !get('panel-embedding').hidden) {
        const progress = node('progress', '', 'index-progress');
        progress.setAttribute('aria-label', data.progress?.stage || 'Menyiapkan indeks');
        if (data.progress?.total > 0) {
          progress.max = data.progress.total;
          progress.value = data.progress.done;
        }
        body.append(progress);
      }
      return;
    }
    message.textContent = view === 'embedding'
      ? `${data.model} · ${data.dimension} dimensi · ${data.total} vektor`
      : `${data.total} potongan sumber`;
    const list = node('ul', '', 'inspect-list');
    for (const row of data.rows) {
      const item = node('li', '');
      if (view === 'embedding') {
        item.append(node('strong', row.id), node('div', [row.title, row.section].filter(Boolean).join(' · ')),
          node('code', row.values.map(v => v.toPrecision(5)).join(', ')));
      } else {
        const details = node('details', '');
        details.append(node('summary', [row.title, row.page ? `hlm. ${row.page}` : '', row.section,
          row.id].filter(Boolean).join(' · ')), node('p', `${row.file}, baris ${row.start}–${row.end}`, 'muted'),
          node('p', row.text, 'message'));
        item.append(details);
      }
      list.append(item);
    }
    const pager = node('div', '', 'actions');
    for (const [label, delta, disabled] of [
      ['Sebelumnya', -1, pages[view] <= 1], ['Berikutnya', 1, pages[view] * data.page_size >= data.total],
    ]) {
      const button = node('button', label);
      button.type = 'button';
      button.disabled = disabled;
      button.addEventListener('click', () => {
        pages[view] += delta;
        get(`panel-${view}`).querySelector('[data-refresh]').focus();
        inspect(view);
      });
      if (delta === 1) pager.append(node('span', `Halaman ${pages[view]} dari ${Math.ceil(data.total / data.page_size)}`));
      pager.append(button);
    }
    body.append(list, pager);
  } catch (failure) {
    if (request.signal.aborted) return;
    if (view === 'embedding') embeddingSnapshot = undefined;
    body.replaceChildren();
    message.textContent = `${failure.message} Pilih Muat ulang untuk mencoba lagi.`;
    notify(message.textContent, true);
  }
}

function selectTab(selected) {
  clearTimeout(embeddingTimer);
  for (const tab of tabs) {
    const active = tab === selected;
    tab.setAttribute('aria-selected', String(active));
    tab.tabIndex = active ? 0 : -1;
    get(tab.getAttribute('aria-controls')).hidden = !active;
  }
  const view = selected.id.slice(4);
  get('room-name').textContent = view === 'chat' ? 'Asisten pedoman' : selected.textContent;
  if (view === 'qa') {
    if (!qaLoaded && !qaRequest) loadQa();
  } else if (view !== 'chat') inspect(view);
}

for (const [i, tab] of tabs.entries()) {
  tab.addEventListener('click', () => selectTab(tab));
  tab.addEventListener('keydown', event => {
    const next = {ArrowLeft: (i - 1 + tabs.length) % tabs.length, ArrowRight: (i + 1) % tabs.length,
      ArrowUp: (i - 1 + tabs.length) % tabs.length, ArrowDown: (i + 1) % tabs.length,
      Home: 0, End: tabs.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    tabs[next].focus();
    selectTab(tabs[next]);
  });
}
filter.addEventListener('change', () => { pages.sources = 1; inspect('sources'); });

const qaSummary = get('qa-summary');
const qaList = get('qa-list');
const qaStatusNames = {answer: 'Menjawab', abstain: 'Tidak menjawab', correct_premise: 'Mengoreksi premis', clarify: 'Meminta klarifikasi'};
const qaReviews = new Map();
const qaTests = new Map();
let qaRequest;
let qaLoaded = false;
let qaPage = 1;
let qaFilters = {split: 'all', language: 'id', q: ''};

async function qaJson(url, options) {
  const response = await fetch(url, options);
  if (response.status === 401) throw new Error('Masuk kembali untuk membuka Uji QA.');
  const data = await response.json();
  if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Permintaan QA gagal.');
  return data;
}

function qaReviewControls(review) {
  const panel = node('section', '', 'qa-review');
  panel.append(node('h4', 'Penilaian manual'));
  const facts = review.reference.key_facts;
  if (facts.length) {
    const checklist = node('fieldset', '', 'qa-checklist');
    const tally = node('p', '', 'muted');
    tally.setAttribute('role', 'status');
    const updateTally = () => { tally.textContent = `${review.checked.size}/${facts.length} fakta ditandai.`; };
    checklist.append(node('legend', 'Fakta acuan (Inggris)'));
    facts.forEach((fact, i) => {
      const label = node('label', '');
      const box = node('input', '');
      box.type = 'checkbox';
      box.checked = review.checked.has(i);
      box.addEventListener('change', () => {
        if (box.checked) review.checked.add(i);
        else review.checked.delete(i);
        updateTally();
      });
      label.append(box, node('span', fact));
      checklist.append(label);
    });
    updateTally();
    panel.append(checklist, tally);
  } else {
    panel.append(node('p', 'Soal ini tidak memiliki daftar fakta acuan. Bandingkan perilaku dengan jawaban acuan.', 'muted'));
  }
  const grade = node('label', 'Penilaian keseluruhan', 'qa-grade');
  const select = node('select', '');
  for (const choice of ['', 'Sesuai', 'Sebagian sesuai', 'Tidak sesuai']) {
    select.add(new Option(choice || 'Belum dinilai', choice));
  }
  select.value = review.grade;
  select.addEventListener('change', () => { review.grade = select.value; });
  grade.append(select);
  panel.append(node('p', facts.length
    ? 'Centang fakta acuan yang disebut dengan benar. Periksa juga apakah sitasi mendukung klaimnya.'
    : 'Nilai apakah model menahan diri atau meminta klarifikasi sesuai acuan.', 'muted'), grade);
  return panel;
}

function renderQaResult(host, review) {
  const {result, reference} = review;
  const matches = result.status === reference.status;
  const badge = node('p', matches ? 'Status sesuai' : 'Status tidak sesuai', 'qa-verdict');
  badge.dataset.match = String(matches);
  const comparison = node('div', '', 'qa-comparison');
  const model = node('section', '');
  appendAnswer(model, result, 'Hasil model', 'h4');
  model.children[0].after(node('p', `Status: ${qaStatusNames[result.status] ?? result.status}`, 'muted'));
  const expected = node('section', '');
  expected.append(node('h4', 'Jawaban acuan (Inggris)'),
    node('p', `Status yang diharapkan: ${qaStatusNames[reference.status] ?? reference.status}`, 'muted'),
    node('p', reference.answer || 'Tidak ada jawaban acuan.', 'message'));
  if (reference.evidence.length) {
    const evidence = node('ul', '');
    for (const source of reference.evidence) {
      const location = [source.doc, source.page ? `hlm. ${source.page}` : '', source.locator].filter(Boolean).join(' · ');
      const item = node('li', location);
      if (source.quote) item.append(node('blockquote', source.quote, 'message'));
      evidence.append(item);
    }
    expected.append(node('h4', 'Bukti acuan'), evidence);
  }
  comparison.append(model, expected);
  host.replaceChildren(badge, comparison, qaReviewControls(review));
}

function qaRow(row, language) {
  const item = node('li', '', 'qa-card');
  const header = node('div', '', 'qa-row-heading');
  const info = node('div', '');
  info.append(node('p', `${row.id} · ${row.split} · ${row.type}`, 'muted'), node('h3', row.question));
  const test = node('button', 'Tes');
  test.type = 'button';
  test.setAttribute('aria-label', `Tes ${row.id}`);
  const status = node('p', '', 'muted qa-status');
  status.setAttribute('role', 'status');
  const result = node('div', '');
  const key = `${row.id}:${language}`;
  const saved = qaReviews.get(key);
  if (saved) renderQaResult(result, saved);
  async function showTest(task) {
    test.disabled = true;
    status.textContent = 'Menjalankan tes…';
    try {
      renderQaResult(result, await task);
      status.textContent = 'Tes selesai.';
    } catch (failure) {
      status.textContent = `Tes gagal. ${failure.message}`;
    } finally {
      test.disabled = false;
    }
  }
  const pending = qaTests.get(key);
  if (pending) showTest(pending);
  test.addEventListener('click', () => {
    if (qaTests.has(key)) return;
    const task = qaJson(`/api/qa/${encodeURIComponent(row.id)}/test`, {
      method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({language}),
    }).then(data => {
      const review = {...data, checked: new Set(), grade: ''};
      qaReviews.set(key, review);
      return review;
    }).finally(() => qaTests.delete(key));
    qaTests.set(key, task);
    showTest(task);
  });
  header.append(info, test);
  item.append(header, status, result);
  return item;
}

async function loadQa() {
  qaRequest?.abort();
  const request = new AbortController();
  qaRequest = request;
  const filters = qaFilters;
  qaSummary.textContent = 'Memuat soal QA…';
  qaList.replaceChildren();
  get('qa-pages').hidden = true;
  try {
    const data = await qaJson(`/api/qa?${new URLSearchParams({page: qaPage, ...filters})}`, {signal: request.signal});
    if (request.signal.aborted) return;
    const lastPage = Math.ceil(data.total / data.page_size);
    qaSummary.textContent = data.total ? `${data.total} soal ditemukan.` : 'Tidak ada soal yang cocok.';
    qaList.replaceChildren(...data.rows.map(row => qaRow(row, filters.language)));
    get('qa-page').textContent = `Halaman ${qaPage} dari ${lastPage}`;
    get('qa-prev').disabled = qaPage <= 1;
    get('qa-next').disabled = qaPage >= lastPage;
    get('qa-pages').hidden = lastPage < 2;
    qaLoaded = true;
  } catch (failure) {
    if (!request.signal.aborted) {
      qaLoaded = false;
      qaSummary.textContent = failure.message;
    }
  } finally {
    if (qaRequest === request) qaRequest = undefined;
  }
}

get('qa-filters').addEventListener('submit', event => {
  event.preventDefault();
  qaFilters = {split: get('qa-split').value, language: get('qa-language').value, q: get('qa-query').value};
  qaPage = 1;
  loadQa();
});
for (const [id, delta] of [['qa-prev', -1], ['qa-next', 1]]) {
  get(id).addEventListener('click', () => {
    qaPage += delta;
    qaSummary.focus();
    loadQa();
  });
}

const deskRefresh = get('desk-refresh');
const deskStatus = get('desk-status');
const deskModel = get('desk-model');

async function refreshDesk(event) {
  if (deskRefresh.disabled) return;
  deskRefresh.disabled = true;
  deskStatus.textContent = 'Memeriksa status indeks…';
  deskStatus.dataset.state = 'starting';
  deskModel.hidden = true;
  try {
    const response = await fetch('/health', {signal: AbortSignal.timeout(8000)});
    if (!response.ok) throw new Error('Status tidak tersedia');
    const data = await response.json();
    deskStatus.dataset.state = data.index_status;
    deskStatus.textContent = statusNames[data.index_status] ?? 'Status belum diketahui';
    if (event) notify(`Status indeks: ${deskStatus.textContent}.`, data.index_status === 'failed');
    if (data.embedding_model) {
      deskModel.textContent = data.embedding_model;
      deskModel.hidden = false;
    }
  } catch {
    deskStatus.textContent = 'Status tidak tersedia. Coba periksa lagi.';
    deskStatus.dataset.state = 'failed';
    if (event) notify(deskStatus.textContent, true);
  } finally {
    deskRefresh.disabled = false;
  }
}

deskRefresh.addEventListener('click', refreshDesk);
get('desk-sources').addEventListener('click', () => {
  const tab = get('tab-sources');
  selectTab(tab);
  tab.focus();
});
refreshDesk();

let loadingSuggestions = false;
async function refreshSuggestions() {
  if (loadingSuggestions) return;
  loadingSuggestions = true;
  try {
    const response = await fetch('/api/suggestions');
    if (!response.ok) return;
    const {questions} = await response.json();
    const buttons = [...prompts.querySelectorAll('button')];
    if (!Array.isArray(questions) || questions.length !== buttons.length
        || !questions.every(question => typeof question === 'string' && question.trim())) return;
    if (prompts.contains(document.activeElement)) return;
    buttons.forEach((button, i) => { button.textContent = questions[i]; });
  } catch {
    // Contoh bawaan tetap bisa dipilih jika jaringan atau server bermasalah.
  } finally {
    loadingSuggestions = false;
  }
}

prompts.addEventListener('click', event => {
  if (!event.target.matches('button') || input.readOnly) return;
  input.value = event.target.textContent;
  input.setCustomValidity('');
  input.focus();
});
refreshSuggestions();

get('compose').addEventListener('click', () => {
  selectTab(get('tab-chat'));
  input.focus();
});

async function showCoverage() {
  const panel = get('coverage');
  try {
    const response = await fetch('/api/inspect/config', {signal: AbortSignal.timeout(8000)});
    if (!response.ok) throw new Error();
    const data = await response.json();
    get('desk-chat-model').textContent = data.chat_model || 'Tidak tersedia';
    const counts = Object.values(data.chunks_by_doc || {});
    panel.textContent = counts.length ? `${counts.length} dokumen · ${counts.reduce((a, b) => a + b, 0)} potongan teks` : 'Korpus belum tersedia.';
  } catch {
    panel.textContent = 'Ringkasan korpus belum dapat dimuat.';
    get('desk-chat-model').textContent = 'Tidak tersedia';
  }
}
showCoverage();

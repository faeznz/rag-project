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
theme.addEventListener('click', () => { dark = !dark; showTheme(); });
mode.addEventListener('change', () => { get('mode-help').textContent = modeHelp[mode.value]; });
input.addEventListener('input', () => { input.setCustomValidity(''); });

function node(tag, text, className = '') {
  const element = document.createElement(tag);
  element.textContent = text;
  element.className = className;
  return element;
}

function addTurn(question, result) {
  const turn = node('article', '');
  turn.append(node('h2', 'Pertanyaan'), node('p', question, 'message'));
  const reply = node('div', '', 'reply');
  const ids = new Map(result.sources.map((source, i) => [source.id, `[${i + 1}]`]));
  const text = result.answer.replace(/\[([a-z0-9_]+-\d{4,})\]/g, (match, id) => ids.get(id) ?? match);
  reply.append(node('h2', 'Jawaban'), node('p', text, 'message'));
  if (result.sources.length) {
    const list = node('ol', '');
    for (const source of result.sources) {
      const location = [source.title, source.page ? `hlm. ${source.page}` : null, source.section,
        `${source.file}, baris ${source.start}–${source.end}`].filter(Boolean).join(' · ');
      list.append(node('li', location));
    }
    reply.append(node('h2', 'Sumber'), list);
  }
  turn.append(reply);
  transcript.append(turn);
  get('empty').hidden = true;
  turn.scrollIntoView({block: 'nearest'});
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
  status.textContent = 'Mencari bukti dalam pedoman dan menyusun jawaban…';
  send.disabled = reset.disabled = mode.disabled = true;
  input.readOnly = true;
  try {
    const response = await fetch('/api/chat', {
      method: 'POST', credentials: 'same-origin', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({question, mode: selected, history: selected === 'lanjutan' ? history : []}),
    });
    if (response.status === 401) throw new Error('Akses ditolak. Muat ulang halaman dan masuk kembali.');
    const data = await response.json();
    if (!response.ok) throw new Error(typeof data.detail === 'string' ? data.detail : 'Pertanyaan tidak dapat diproses.');
    addTurn(question, data);
    history.push(question);
    if (history.length > 6) history.shift();
    input.value = '';
    status.textContent = 'Jawaban tersedia di bagian percakapan.';
    notify('Jawaban tersedia.');
  } catch (failure) {
    status.textContent = '';
    const message = failure instanceof TypeError || failure instanceof SyntaxError
      ? 'Server tidak dapat dihubungi. Periksa koneksi lalu coba lagi.' : failure.message;
    error.textContent = `Gagal menjawab. ${message} Pertanyaan tetap ada di kolom.`;
    error.hidden = false;
    notify('Gagal menjawab. Detail tersedia di bawah kolom pertanyaan.', true);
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
  if (view !== 'chat') inspect(view);
}

for (const [i, tab] of tabs.entries()) {
  tab.addEventListener('click', () => selectTab(tab));
  tab.addEventListener('keydown', event => {
    const next = {ArrowLeft: (i - 1 + tabs.length) % tabs.length, ArrowRight: (i + 1) % tabs.length,
      Home: 0, End: tabs.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    tabs[next].focus();
    selectTab(tabs[next]);
  });
}
filter.addEventListener('change', () => { pages.sources = 1; inspect('sources'); });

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

document.querySelector('.prompts').addEventListener('click', event => {
  if (!event.target.matches('button') || input.readOnly) return;
  input.value = event.target.textContent;
  input.setCustomValidity('');
  input.focus();
});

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

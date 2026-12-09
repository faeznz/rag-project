import React, { useLayoutEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const methods = {
  A: 'A · Tanpa RAG',
  B0: 'B0 · RAG standar',
  B: 'B · RAG kontekstual',
};

function Composer({ draft, setDraft, busy, arm, setArm, onSend, inputRef }) {
  useLayoutEffect(() => {
    const input = inputRef.current;
    const resize = () => {
      input.style.height = '0';
      input.style.height = `${input.scrollHeight}px`;
    };
    resize();
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, [draft, inputRef]);

  return (
    <form className="composer-frame" onSubmit={onSend}>
      <div className="composer-surface">
        <label className="sr-only" htmlFor="question">Pertanyaan Anda</label>
        <textarea id="question" ref={inputRef} rows={1} maxLength={2000} enterKeyHint="send"
          readOnly={busy} value={draft} placeholder="Tulis pertanyaan…" aria-describedby="privacy"
          onChange={event => setDraft(event.target.value)}
          onKeyDown={event => {
            if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
              event.preventDefault();
              event.currentTarget.form.requestSubmit();
            }
          }} />
        <div className="composer-actions">
          <label className="sr-only" htmlFor="arm">Metode jawaban</label>
          <select id="arm" value={arm} disabled={busy} onChange={event => setArm(event.target.value)}>
            {Object.entries(methods).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
          <button type="submit" id="send" aria-label="Kirim" disabled={busy || !draft.trim()}>
            <svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="none"
              stroke="currentColor" strokeWidth="1.8" strokeLinejoin="round" strokeLinecap="round">
              <path d="m21 3-7 18-4-7-7-4 18-7ZM10 14l6-6" />
            </svg>
          </button>
        </div>
      </div>
    </form>
  );
}

function Answer({ result, headingRef }) {
  const ids = new Map(result.sources.map((source, i) => [source.id, `[${i + 1}]`]));
  const text = result.answer.replace(/\[([^\[\]]+)\]/g, (match, id) => ids.get(id) ?? match);
  return (
    <div className="reply">
      <h2 ref={headingRef}>Jawaban · {methods[result.arm]}</h2>
      <p className="message">{text}</p>
      {result.sources.length > 0 && <>
        <h3>Sumber</h3>
        <ol>
          {result.sources.map(source => (
            <li key={source.id}>
              {[source.title, source.page ? `hlm. ${source.page}` : null, source.section,
                source.file, source.id].filter(Boolean).join(' · ')}
            </li>
          ))}
        </ol>
      </>}
    </div>
  );
}

function Chat() {
  const [draft, setDraft] = useState('');
  const [arm, setArm] = useState('B0');
  const [turns, setTurns] = useState([]);
  const [pending, setPending] = useState('');
  const [error, setError] = useState('');
  const [status, setStatus] = useState('');
  const inputRef = useRef(null);
  const conversationRef = useRef(null);
  const pendingRef = useRef(null);
  const answerRef = useRef(null);
  const follow = useRef(false);

  useLayoutEffect(() => {
    const conversation = conversationRef.current;
    if (pending) conversation.scrollTop = conversation.scrollHeight;
    else if (follow.current) answerRef.current?.scrollIntoView({ block: 'nearest' });
    follow.current = false;
  }, [pending, turns]);

  function reset() {
    setTurns([]);
    setDraft('');
    setError('');
    setStatus('Percakapan dihapus.');
    inputRef.current.focus();
  }

  async function send(event) {
    event.preventDefault();
    const question = draft.trim();
    if (!question || pending) return;
    setDraft('');
    setError('');
    setStatus(arm === 'A' ? 'Menyiapkan jawaban.' : 'Menelusuri pedoman.');
    setPending(question);
    inputRef.current.focus({ preventScroll: true });
    try {
      const response = await fetch('/api/chat', {
        method: 'POST', credentials: 'same-origin', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question, arm }),
      });
      if (response.status === 401) throw new Error('Akses ditolak. Muat ulang halaman dan masuk kembali.');
      const result = await response.json();
      if (!response.ok) throw new Error(typeof result.detail === 'string' ? result.detail : 'Pertanyaan tidak dapat diproses.');
      if (typeof result.answer !== 'string' || !Array.isArray(result.sources)) throw new Error('Jawaban dari server tidak dapat dibaca.');
      const bounds = pendingRef.current?.getBoundingClientRect();
      const viewport = conversationRef.current.getBoundingClientRect();
      follow.current = bounds && bounds.bottom > Math.max(0, viewport.top) && bounds.top < Math.min(innerHeight, viewport.bottom);
      setTurns(previous => [...previous, { question, result }]);
    } catch (failure) {
      setDraft(draft);
      const message = failure instanceof TypeError || failure instanceof SyntaxError
        ? 'Server tidak dapat dihubungi. Periksa koneksi lalu coba lagi.' : failure.message;
      setError(`Gagal menjawab. ${message} Pertanyaan tetap ada di kolom.`);
    } finally {
      setStatus('');
      setPending('');
    }
  }

  return (
    <main className="chat-page">
      <header className="room-heading">
        <h1>Chat Pedoman Nodul Paru</h1>
        <button id="reset" type="button" disabled={!!pending || !turns.length} onClick={reset}>Hapus percakapan</button>
      </header>
      <section className="conversation" ref={conversationRef} aria-label="Percakapan" tabIndex={0}>
        {!turns.length && !pending && <div className="welcome">
          <h2>Tanyakan tentang pedoman nodul paru</h2>
          <p>Misalnya, kapan pedoman Fleischner digunakan?</p>
        </div>}
        <div role="log" aria-label="Riwayat percakapan">
          {turns.map(({ question, result }, i) => (
            <article className="turn" key={i}>
              <h2>Pertanyaan</h2>
              <p className="message">{question}</p>
              <Answer result={result} headingRef={i === turns.length - 1 ? answerRef : undefined} />
            </article>
          ))}
          {pending && <article className="turn">
            <h2>Pertanyaan</h2>
            <p className="message">{pending}</p>
            <p ref={pendingRef} className="reply pending" aria-hidden="true">{status}</p>
          </article>}
        </div>
        <p className="sr-only" role="status">{status}</p>
      </section>
      <footer className="composer">
        <p id="error" role="alert">{error}</p>
        <Composer draft={draft} setDraft={setDraft} busy={!!pending} arm={arm} setArm={setArm} onSend={send} inputRef={inputRef} />
        <p id="privacy">Untuk penelitian. Jangan masukkan identitas pasien.</p>
      </footer>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<Chat />);

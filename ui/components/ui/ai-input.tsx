"use client";

import { useLayoutEffect, type FormEvent, type RefObject } from 'react';
import { AnimatePresence, motion, useReducedMotion } from 'framer-motion';
import { Send } from 'lucide-react';
import { Textarea } from '@/components/ui/textarea';

export const methods = { A: 'A · Tanpa RAG', B0: 'B0 · RAG standar', B: 'B · RAG kontekstual' } as const;
export type Arm = keyof typeof methods;
type Props = {
  draft: string; setDraft: (value: string) => void;
  arm: Arm; setArm: (value: Arm) => void;
  busy?: boolean; inputRef: RefObject<HTMLTextAreaElement | null>;
  onSend: (event: FormEvent<HTMLFormElement>) => Promise<boolean> | boolean;
};

export function AiInput({ draft, setDraft, arm, setArm, busy, inputRef, onSend }: Props) {
  const search = arm !== 'A';
  const reduced = useReducedMotion();

  useLayoutEffect(() => {
    const area = inputRef.current;
    if (!area) return;
    const resize = () => {
      area.style.height = '48px';
      area.style.height = `${Math.min(164, Math.max(48, area.scrollHeight))}px`;
    };
    resize();
    window.addEventListener('resize', resize);
    return () => window.removeEventListener('resize', resize);
  }, [draft, inputRef]);

  return (
    <form className="w-full rounded-[22px] bg-neutral-100 p-1" onSubmit={event => {
      event.preventDefault();
      if (!busy && draft.trim()) onSend(event);
    }}>
        <div className="relative">
          <label className="sr-only" htmlFor="question">Pertanyaan Anda</label>
          <Textarea id="question" ref={inputRef} rows={1} maxLength={2000} enterKeyHint="send" value={draft}
            readOnly={busy} aria-describedby="privacy" className="block min-h-12 max-h-[min(164px,max(48px,27dvh))] resize-none border-0 bg-transparent px-4 py-3 text-base leading-snug focus-visible:outline-none focus-visible:ring-0"
            onChange={event => setDraft(event.target.value)} onKeyDown={event => {
              if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
                event.preventDefault(); event.currentTarget.form?.requestSubmit();
              }
            }} />
          <AnimatePresence mode="wait" initial={false}>
            {!draft && <motion.span key={search ? 'search' : 'ask'} aria-hidden="true"
              initial={{ opacity: 0, y: reduced ? 0 : 4 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0 }} transition={{ duration: reduced ? 0 : .1 }}
              className="pointer-events-none absolute inset-x-4 top-3 text-neutral-600">
              {search ? 'Tanyakan tentang pedoman…' : 'Tulis pertanyaan…'}
            </motion.span>}
          </AnimatePresence>
        </div>
        <div className="flex flex-wrap items-center gap-1 px-2 pb-2">
          <select aria-label="Metode jawaban" disabled={busy} value={arm} onChange={event => setArm(event.target.value as Arm)}
            className="min-h-11 min-w-0 max-w-full flex-1 border-0 bg-transparent px-2 text-sm text-neutral-700 focus-visible:outline-none focus-visible:underline focus-visible:underline-offset-4 sm:flex-none">
            {Object.entries(methods).map(([key, label]) => <option key={key} value={key}>{label}</option>)}
          </select>
          <button type="submit" className="ml-auto grid size-11 place-items-center rounded-full text-neutral-700 enabled:hover:text-black disabled:text-neutral-400 focus-visible:outline-neutral-700" disabled={busy || !draft.trim()} aria-label="Kirim"><Send size={17} /></button>
        </div>
    </form>
  );
}

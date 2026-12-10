import { useRef, useState } from 'react';
import { AiInput, type Arm } from './ai-input';

export default function Demo() {
  const [draft, setDraft] = useState('');
  const [arm, setArm] = useState<Arm>('B0');
  const [sent, setSent] = useState('');
  const inputRef = useRef<HTMLTextAreaElement>(null);
  return <>
    <AiInput {...{ draft, setDraft, arm, setArm, inputRef }} onSend={() => { setSent(draft); setDraft(''); return true; }} />
    <p id="privacy">Demo lokal. Pilih metode lalu kirim pertanyaan.</p>
    <p role="status">{sent && `Pesan demo: ${sent}`}</p>
  </>;
}

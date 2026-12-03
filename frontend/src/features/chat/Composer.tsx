import { ArrowUp, Mic, Square } from 'lucide-react';
import { forwardRef, useEffect, useImperativeHandle, useRef, useState, type FormEvent } from 'react';

import { useSpeechRecognition } from '@/shared/hooks/useSpeechRecognition';
import { useToast } from '@/shared/ui/Toasts';

export const MAX_MESSAGE_LENGTH = 2000; // = MessageCreate côté backend

export type ComposerHandle = { setText: (text: string) => void; focus: () => void; startVoice: () => void };

type Props = { busy: boolean; onSend: (text: string) => void; onStop: () => void; placeholder?: string };

/** Zone de saisie : texte, dictée vocale (fr-FR), envoyer / arrêter. */
export const Composer = forwardRef<ComposerHandle, Props>(function Composer({ busy, onSend, onStop, placeholder = 'Écris ta question…' }, ref) {
  const notify = useToast();
  const [text, setText] = useState('');
  const textareaRef = useRef<HTMLTextAreaElement>(null);
  const voiceBaseRef = useRef('');

  const speech = useSpeechRecognition({
    onTranscript: (transcript) => setText((voiceBaseRef.current + transcript).slice(0, MAX_MESSAGE_LENGTH)),
    onError: (message) => notify('warning', message),
  });

  const toggleVoice = () => {
    if (!speech.listening) voiceBaseRef.current = text ? `${text} ` : '';
    speech.toggle();
  };

  useImperativeHandle(ref, () => ({
    setText: (value: string) => {
      setText(value);
      requestAnimationFrame(() => {
        const el = textareaRef.current;
        el?.focus();
        el?.setSelectionRange(value.length, value.length);
      });
    },
    focus: () => textareaRef.current?.focus(),
    startVoice: toggleVoice,
  }));

  // Hauteur ajustée au contenu.
  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [text]);

  const content = text.trim();

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    if (busy || !content) return;
    if (speech.listening) speech.stop();
    onSend(content);
    setText('');
  };

  return (
    <form className="kt-ai-composer" autoComplete="off" onSubmit={submit}>
      <textarea
        ref={textareaRef}
        className="form-control form-control-flush fs-5 p-0"
        rows={2}
        placeholder={placeholder}
        aria-label="Ton message"
        maxLength={MAX_MESSAGE_LENGTH}
        value={text}
        onChange={(e) => setText(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.nativeEvent.isComposing) submit(e);
        }}
      />
      <div className="d-flex flex-stack mt-3">
        <span className={`fs-8 ${text.length > MAX_MESSAGE_LENGTH * 0.9 ? 'text-warning' : 'text-muted'}`}>
          {text.length > MAX_MESSAGE_LENGTH * 0.75 ? `${text.length} / ${MAX_MESSAGE_LENGTH}` : 'Entrée pour envoyer · Maj+Entrée pour aller à la ligne'}
        </span>
        <div className="d-flex align-items-center gap-2">
          {/* Clés distinctes : React ne doit pas réutiliser le même <button>. */}
          {busy ? (
            <button key="stop" type="button" className="btn btn-icon btn-dark kt-ai-icon-btn" title="Arrêter la réponse" onClick={onStop}>
              <Square size={16} fill="currentColor" />
            </button>
          ) : content ? (
            <button key="send" type="submit" className="btn btn-icon btn-primary kt-ai-icon-btn" title="Envoyer">
              <ArrowUp size={20} />
            </button>
          ) : (
            <button
              key="voice"
              type="button"
              className={`btn btn-icon btn-light kt-ai-icon-btn ${speech.listening ? 'kt-ai-listening' : ''}`}
              title={speech.listening ? 'Arrêter la dictée' : 'Dicter mon message'}
              onClick={toggleVoice}
            >
              <Mic size={18} strokeWidth={1.8} />
            </button>
          )}
        </div>
      </div>
    </form>
  );
});

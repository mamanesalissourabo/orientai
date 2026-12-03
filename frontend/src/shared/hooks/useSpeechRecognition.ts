import { useCallback, useEffect, useRef, useState } from 'react';

// API Web Speech (Chrome, Edge) : absente des types DOM standard.
type RecognitionEvent = { results: ArrayLike<ArrayLike<{ transcript: string }>> };
type Recognition = {
  lang: string;
  interimResults: boolean;
  onresult: ((event: RecognitionEvent) => void) | null;
  onerror: ((event: { error: string }) => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
  abort: () => void;
};
type RecognitionConstructor = new () => Recognition;

const SpeechRecognition: RecognitionConstructor | undefined =
  typeof window === 'undefined'
    ? undefined
    : ((window as unknown as Record<string, RecognitionConstructor | undefined>).SpeechRecognition ??
      (window as unknown as Record<string, RecognitionConstructor | undefined>).webkitSpeechRecognition);

type Options = { onTranscript: (text: string) => void; onError?: (message: string) => void; lang?: string };

/** Dictée vocale : `onTranscript` reçoit la transcription complète de la session en cours. */
export function useSpeechRecognition({ onTranscript, onError, lang = 'fr-FR' }: Options) {
  const recognitionRef = useRef<Recognition | null>(null);
  const [listening, setListening] = useState(false);
  const callbacks = useRef({ onTranscript, onError });
  useEffect(() => {
    callbacks.current = { onTranscript, onError };
  });

  const stop = useCallback(() => recognitionRef.current?.stop(), []);

  const start = useCallback(() => {
    if (!SpeechRecognition) {
      callbacks.current.onError?.("La dictée vocale n'est pas disponible dans ce navigateur.");
      return;
    }
    if (recognitionRef.current) return;
    const recognition = new SpeechRecognition();
    recognition.lang = lang;
    recognition.interimResults = true;
    recognition.onresult = (event) => {
      let transcript = '';
      for (let i = 0; i < event.results.length; i += 1) transcript += event.results[i]?.[0]?.transcript ?? '';
      callbacks.current.onTranscript(transcript);
    };
    recognition.onerror = (event) => callbacks.current.onError?.(`Dictée vocale : ${event.error}`);
    recognition.onend = () => {
      recognitionRef.current = null;
      setListening(false);
    };
    recognitionRef.current = recognition;
    setListening(true);
    recognition.start();
  }, [lang]);

  const toggle = useCallback(() => (recognitionRef.current ? stop() : start()), [start, stop]);

  useEffect(() => () => recognitionRef.current?.abort(), []);

  return { supported: Boolean(SpeechRecognition), listening, start, stop, toggle };
}

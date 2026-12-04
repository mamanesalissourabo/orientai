import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { act, renderHook, waitFor } from '@testing-library/react';
import type { ReactNode } from 'react';
import { MemoryRouter } from 'react-router';

import type { ChatEvent } from './model';
import { useChat } from './useChat';

const savedMessages: { id: string; role: string; content: string; sources: []; verification: null }[] = [];
let events: ChatEvent[] = [];

vi.mock('./api', async (importOriginal) => {
  const actual = await importOriginal<typeof import('./api')>();
  return {
    ...actual,
    useConversation: () => ({ data: { id: 'c1', title: 'Test', funnel_step: 'profil', messages: savedMessages }, isPending: false, error: null }),
    createConversation: vi.fn(),
    streamReply: async function* () {
      for (const event of events) yield event;
    },
  };
});

const wrapper = ({ children }: { children: ReactNode }) => (
  <QueryClientProvider client={new QueryClient()}>
    <MemoryRouter>{children}</MemoryRouter>
  </QueryClientProvider>
);

describe('useChat', () => {
  beforeEach(() => {
    savedMessages.length = 0;
  });

  it("garde l'erreur affichée sans dupliquer la question déjà enregistrée", async () => {
    events = [
      { type: 'step', step: 'profil', title: 'Ton profil' },
      { type: 'error', code: 'service_unavailable', message: 'Ollama injoignable (ReadTimeout)' },
    ];
    const { result } = renderHook(() => useChat('c1'), { wrapper });

    // Le serveur enregistre la question avant de générer la réponse.
    savedMessages.push({ id: 'm1', role: 'user', content: 'Ma question', sources: [], verification: null });
    await act(() => result.current.send('Ma question'));

    await waitFor(() => expect(result.current.busy).toBe(false));
    const shown = result.current.messages;
    expect(shown.map((m) => m.role)).toEqual(['user', 'assistant']);
    expect(shown[1]).toMatchObject({ error: true, pending: false });
    expect(shown[1]?.content).toMatch(/trop de temps/);
    expect(result.current.failedQuestion).toBe('Ma question');
  });

  it("n'affiche plus l'échange local une fois la réponse enregistrée", async () => {
    events = [
      { type: 'token', text: 'Bonjour' },
      { type: 'done', answer: 'Bonjour !', intent: 'salutation', in_scope: true },
      { type: 'saved', message_id: 'm2' },
    ];
    const { result } = renderHook(() => useChat('c1'), { wrapper });
    await act(() => result.current.send('Salut'));

    await waitFor(() => expect(result.current.busy).toBe(false));
    expect(result.current.messages).toEqual([]); // la version serveur (rechargée) fait foi
    expect(result.current.failedQuestion).toBeNull();
  });
});

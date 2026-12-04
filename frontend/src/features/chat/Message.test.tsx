import { render, screen } from '@testing-library/react';

import { Message } from './Message';

vi.mock('@/features/auth/AuthProvider', () => ({
  useCurrentUser: () => ({ id: 'u', email: 'e@example.com', full_name: 'Aïcha Moussa', roles: ['bachelier'], created_at: '' }),
}));

describe('Message', () => {
  it('rend le Markdown sans interpréter le HTML de la réponse', () => {
    const { container } = render(
      <Message message={{ id: '1', role: 'assistant', content: '**Important** <img src=x onerror="alert(1)">', sources: [] }} />,
    );
    expect(screen.getByText('Important').tagName).toBe('STRONG');
    expect(container.querySelector('img')).toBeNull();
  });

  it('affiche les sources et l’avertissement de vérification', () => {
    render(
      <Message
        message={{
          id: '2',
          role: 'assistant',
          content: 'Réponse',
          sources: [{ label: 'Bourses au Maroc', kind: 'document', country: 'Maroc' }],
          unverified: true,
        }}
      />,
    );
    expect(screen.queryByText('Bourses au Maroc')).not.toBeNull();
    expect(screen.queryByText('À vérifier')).not.toBeNull();
  });
});

describe('Message en attente ou en échec', () => {
  it('explique ce que fait l’assistant avant le premier mot', () => {
    const { rerender } = render(<Message message={{ id: '3', role: 'assistant', content: '', sources: [], pending: true }} />);
    expect(screen.getByRole('status').textContent).toContain('Analyse de ta question');
    rerender(
      <Message message={{ id: '3', role: 'assistant', content: '', sources: [{ label: 'A', kind: 'document' }, { label: 'B', kind: 'document' }], pending: true }} />,
    );
    expect(screen.getByRole('status').textContent).toContain('Rédaction à partir de 2 sources');
  });

  it('propose de reprendre la question après une erreur', () => {
    const onRetry = vi.fn();
    render(<Message message={{ id: '4', role: 'assistant', content: 'Indisponible', sources: [], error: true }} onRetry={onRetry} />);
    screen.getByRole('button', { name: /Reprendre ma question/ }).click();
    expect(onRetry).toHaveBeenCalledOnce();
  });
});

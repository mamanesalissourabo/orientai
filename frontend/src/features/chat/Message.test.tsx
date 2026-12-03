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
    expect(screen.getByText('Bourses au Maroc')).toBeInTheDocument();
    expect(screen.getByText('À vérifier')).toBeInTheDocument();
  });
});

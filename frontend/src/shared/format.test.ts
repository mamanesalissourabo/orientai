import { formatRelative } from './format';

describe('formatRelative', () => {
  const now = new Date(2026, 11, 5, 14, 0);
  const ago = (ms: number) => new Date(now.getTime() - ms).toISOString();

  it('donne une ancienneté lisible', () => {
    expect(formatRelative(ago(20_000), now)).toBe("à l'instant");
    expect(formatRelative(ago(5 * 60_000), now)).toBe('il y a 5 min');
    expect(formatRelative(ago(3 * 3_600_000), now)).toBe('il y a 3 h');
    expect(formatRelative(new Date(2026, 11, 4, 22, 0).toISOString(), now)).toBe('hier');
    expect(formatRelative(new Date(2026, 10, 20, 9, 0).toISOString(), now)).toBe('le 20 novembre 2026');
  });
});

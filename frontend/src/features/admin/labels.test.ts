import { formatAge, formatDuration, formatSummary } from './labels';

describe('labels du back-office', () => {
  it('résume une opération dans un ordre stable, au singulier comme au pluriel', () => {
    expect(formatSummary({ programs: 412, institutions: 219, sources: 1 })).toBe('219 établissements · 412 formations · 1 source');
    expect(formatSummary({ collection: 'kb', empty_sources: [] })).toBe('');
  });

  it("donne la durée d'une opération terminée", () => {
    expect(formatDuration({ started_at: '2026-12-05T10:00:00Z', finished_at: '2026-12-05T10:00:42Z' })).toBe('42 s');
    expect(formatDuration({ started_at: '2026-12-05T10:00:00Z', finished_at: '2026-12-05T10:31:10Z' })).toBe('31 min');
    expect(formatDuration({ started_at: '2026-12-05T10:00:00Z', finished_at: null })).toBeNull();
  });

  it("formate l'âge d'une fiche", () => {
    expect(formatAge(12)).toBe('12 j');
    expect(formatAge(400)).toBe('13 mois');
    expect(formatAge(825)).toBe('2 ans');
  });
});

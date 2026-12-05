import { todayIso } from '@/shared/format';

import { serieMatch } from './labels';

describe('serieMatch', () => {
  it('reconnaît une série listée, y compris par sa lettre', () => {
    expect(serieMatch(['C', 'D', 'E'], 'D')).toBe('listed');
    expect(serieMatch(['F'], 'F3')).toBe('listed');
  });

  it("signale une série absente, sans confondre les sous-séries", () => {
    expect(serieMatch(['F3'], 'F2')).toBe('not_listed');
    expect(serieMatch(['A'], 'D')).toBe('not_listed');
  });

  it('ne conclut pas sans série connue ni liste publiée', () => {
    expect(serieMatch([], 'D')).toBe('unknown');
    expect(serieMatch(['C'], null)).toBe('unknown');
  });
});

it('donne la date du jour en heure locale', () => {
  expect(todayIso(new Date(2026, 0, 5, 23, 30))).toBe('2026-01-05');
});

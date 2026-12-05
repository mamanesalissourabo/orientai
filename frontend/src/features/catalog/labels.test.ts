import { todayIso } from '@/shared/format';

import { cityLabel, serieMatch, typeBadge } from './labels';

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

describe('cityLabel', () => {
  it('affiche la ville, ou les premières villes du réseau suivies de +N', () => {
    expect(cityLabel({ city: 'Niamey', cities: ['Niamey'] })).toBe('Niamey');
    expect(cityLabel({ city: null, cities: ['Agadir', 'Fès'] })).toBe('Agadir, Fès');
    expect(cityLabel({ city: null, cities: ['A', 'B', 'C', 'D', 'E'] })).toBe('A, B, C +2');
    expect(cityLabel({ city: null, cities: ['A', 'B', 'C', 'D'] }, Infinity)).toBe('A, B, C, D');
    expect(cityLabel({ city: null, cities: [] })).toBeNull();
  });
});

describe('typeBadge', () => {
  it('colore le public et le privé différemment', () => {
    expect(typeBadge('public')).not.toBe(typeBadge('prive'));
    expect(typeBadge('prive')).not.toBe('badge-light');
  });
});

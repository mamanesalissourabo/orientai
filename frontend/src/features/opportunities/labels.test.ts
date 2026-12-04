import { countdown, daysUntil, formatDate, missingLabel, statusInfo } from './labels';

describe('dates', () => {
  const today = new Date(2026, 11, 4); // 4 décembre 2026

  it('formate une date ISO en français', () => {
    expect(formatDate('2026-04-02')).toBe('2 avril 2026');
  });

  it("compte les jours jusqu'à l'échéance", () => {
    expect(daysUntil('2026-12-14', today)).toBe(10);
    expect(daysUntil('2026-12-01', today)).toBe(-3);
    expect(countdown('2026-12-04', today)).toBe("aujourd'hui");
    expect(countdown('2026-12-05', today)).toBe('demain');
    expect(countdown('2027-01-03', today)).toBe('dans 30 jours');
    expect(countdown('2026-11-30', today)).toBeNull();
  });
});

describe('libellés', () => {
  it('traduit les champs manquants et retombe sur la valeur brute', () => {
    expect(missingLabel('moyenne')).toBe('ta moyenne au bac');
    expect(missingLabel('inconnu')).toBe('inconnu');
  });

  it('trouve le statut de candidature', () => {
    expect(statusInfo('deposee').label).toBe('Candidature déposée');
  });
});

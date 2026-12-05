import { render, screen } from '@testing-library/react';

import type { StudentProfile } from './api';
import { ProfileSummary } from './ProfileSummary';

const profile: StudentProfile = {
  serie: 'D', annee_bac: 2026, moyenne: '12.50', matieres_preferees: ['SVT'], centres_interet: [],
  aisance_maths: 'a_l_aise', aisance_expression: null, niveau_vise: 'Bac+5', filiere: null, type_formation: null,
  destination: null, pays_envisages: ['Maroc'], budget_mensuel_fcfa: 75000,
  resultats: [{ matiere: 'SVT', note: '15.00' }], completion: 75,
};

it('présente le profil en clair, avec les champs vides signalés', () => {
  render(<ProfileSummary profile={profile} />);
  expect(screen.getByText('D — maths et sciences naturelles')).toBeTruthy();
  expect(screen.getByText('12,5/20')).toBeTruthy();
  expect(screen.getByText('SVT : 15/20')).toBeTruthy();
  expect(screen.getByText('À l’aise')).toBeTruthy();
  expect(screen.getByText(/75\s000 FCFA par mois/)).toBeTruthy();
  expect(screen.getAllByText('Non renseigné').length).toBeGreaterThan(0);
});

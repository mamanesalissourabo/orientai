import { toApiError } from './client';

describe('toApiError', () => {
  it("reprend le message d'erreur métier", () => {
    const error = toApiError(409, { error: { code: 'conflict', message: 'Adresse déjà utilisée' } });
    expect([error.status, error.code, error.message]).toEqual([409, 'conflict', 'Adresse déjà utilisée']);
  });

  it('résume une erreur de validation FastAPI', () => {
    const error = toApiError(422, { detail: [{ loc: ['body', 'password'], msg: 'String should have at least 8 characters' }] });
    expect(error.message).toBe('password : String should have at least 8 characters');
  });

  it('donne un message générique sans corps exploitable', () => {
    expect(toApiError(503, null).message).toMatch(/indisponible/);
  });
});

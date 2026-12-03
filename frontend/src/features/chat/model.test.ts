import { decodeEvent, stepIndex } from './model';

describe('decodeEvent', () => {
  it('décode un événement connu en imposant son type', () => {
    expect(decodeEvent('token', '{"type":"autre","text":"Bonjour"}')).toEqual({ type: 'token', text: 'Bonjour' });
  });

  it('ignore les types inconnus et le JSON invalide', () => {
    expect(decodeEvent('nouveau', '{}')).toBeNull();
    expect(decodeEvent('token', '{oups')).toBeNull();
  });
});

describe('stepIndex', () => {
  it("donne la position de l'étape, 0 par défaut", () => {
    expect(stepIndex('destination')).toBe(3);
    expect(stepIndex(undefined)).toBe(0);
    expect(stepIndex('inconnue')).toBe(0);
  });
});

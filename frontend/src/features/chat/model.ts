/**
 * Modèle du chat : étapes du parcours (miroir de backend/.../ai/funnel/funnel.yaml)
 * et événements SSE émis par POST /chat/conversations/{id}/messages.
 */

export const FUNNEL_STEPS = [
  { id: 'profil', title: 'Ton profil' },
  { id: 'filiere', title: 'Choix de la filière' },
  { id: 'formation', title: 'Type de formation' },
  { id: 'destination', title: 'Destination' },
  { id: 'voies_acces', title: "Voies d'accès" },
  { id: 'procedures', title: 'Démarches' },
  { id: 'financement', title: 'Bourses et budget' },
] as const;

export type StepId = (typeof FUNNEL_STEPS)[number]['id'];

export const stepIndex = (step: string | null | undefined): number =>
  Math.max(0, FUNNEL_STEPS.findIndex((s) => s.id === step));

export type SourceRef = {
  label: string;
  kind: 'document' | 'outil';
  country?: string | null;
  file?: string | null;
};

export type VerificationIssue = {
  kind: 'unsupported_number' | 'premature_institution' | 'missing_citation';
  detail: string;
};

export type ChatEvent =
  | { type: 'step'; step: StepId; title: string }
  | { type: 'sources'; sources: SourceRef[] }
  | { type: 'token'; text: string }
  | { type: 'verification'; report: { issues: VerificationIssue[] } }
  | { type: 'done'; answer: string; intent: string; in_scope: boolean }
  | { type: 'saved'; message_id: string }
  | { type: 'error'; code: string; message: string };

const EVENT_TYPES = new Set<ChatEvent['type']>(['step', 'sources', 'token', 'verification', 'done', 'saved', 'error']);

/** Décode un message SSE ; les types inconnus (évolutions futures du serveur) sont ignorés. */
export function decodeEvent(event: string, data: string): ChatEvent | null {
  if (!EVENT_TYPES.has(event as ChatEvent['type'])) return null;
  try {
    return { ...(JSON.parse(data) as object), type: event } as ChatEvent;
  } catch {
    return null;
  }
}

/** Message affiché : enregistré (serveur) ou en cours de réception. */
export type ChatMessage = {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources: SourceRef[];
  unverified?: boolean;
  pending?: boolean;
  error?: boolean;
};

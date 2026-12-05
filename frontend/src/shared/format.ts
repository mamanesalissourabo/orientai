/** Dates au format français (dates seules « AAAA-MM-JJ », sans décalage de fuseau). */

const DATE_FORMAT = new Intl.DateTimeFormat('fr-FR', { day: 'numeric', month: 'long', year: 'numeric' });

/** « 2026-04-02 » → « 2 avril 2026 » (date seule, sans décalage de fuseau). */
export function formatDate(iso: string): string {
  const [y, m, d] = iso.split('-').map(Number);
  return DATE_FORMAT.format(new Date(y!, m! - 1, d!));
}

/** Date du jour au format ISO, en heure locale. */
export function todayIso(today = new Date()): string {
  const pad = (n: number) => String(n).padStart(2, '0');
  return `${today.getFullYear()}-${pad(today.getMonth() + 1)}-${pad(today.getDate())}`;
}

/** Nombre de jours entre aujourd'hui et la date (négatif si passée). */
export function daysUntil(iso: string, today = new Date()): number {
  const [y, m, d] = iso.split('-').map(Number);
  const start = Date.UTC(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((Date.UTC(y!, m! - 1, d!) - start) / 86_400_000);
}

/** Horodatage ISO (« 2026-12-05T01:19:19Z ») → jour local, « 5 décembre 2026 ». */
export const formatDay = (isoDateTime: string): string => DATE_FORMAT.format(new Date(isoDateTime));

/** Ancienneté lisible : « à l'instant », « il y a 5 min », « il y a 3 h », « hier », puis la date. */
export function formatRelative(isoDateTime: string, now = new Date()): string {
  const then = new Date(isoDateTime);
  const minutes = Math.floor((now.getTime() - then.getTime()) / 60_000);
  if (minutes < 1) return "à l'instant";
  if (minutes < 60) return `il y a ${minutes} min`;
  const days = daysUntil(todayIso(then), now) * -1;
  if (days === 0) return `il y a ${Math.floor(minutes / 60)} h`;
  if (days === 1) return 'hier';
  return `le ${DATE_FORMAT.format(then)}`;
}

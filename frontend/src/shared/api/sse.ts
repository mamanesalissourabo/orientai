/**
 * Lecture d'un flux Server-Sent Events reçu par fetch (EventSource ne permet ni POST
 * ni en-tête Authorization). Format : lignes `event:` / `data:`, bloc terminé par une
 * ligne vide.
 */

export type SSEMessage = { event: string; data: string };

export async function* readSSE(body: ReadableStream<Uint8Array>): AsyncGenerator<SSEMessage> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = '';
  let carriageReturn = '';
  try {
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      // stream: true — un caractère UTF-8 peut être coupé entre deux paquets réseau ;
      // un \r final est gardé de côté : il peut former \r\n avec le paquet suivant.
      let text = carriageReturn + decoder.decode(value, { stream: true });
      carriageReturn = text.endsWith('\r') ? '\r' : '';
      if (carriageReturn) text = text.slice(0, -1);
      buffer += normalize(text);
      let boundary = buffer.indexOf('\n\n');
      while (boundary !== -1) {
        const message = parseBlock(buffer.slice(0, boundary));
        buffer = buffer.slice(boundary + 2);
        if (message) yield message;
        boundary = buffer.indexOf('\n\n');
      }
    }
    const last = parseBlock(buffer + normalize(carriageReturn + decoder.decode()));
    if (last) yield last;
  } finally {
    reader.releaseLock();
  }
}

const normalize = (text: string) => text.replace(/\r\n?/g, '\n');

function parseBlock(block: string): SSEMessage | null {
  let event = 'message';
  const data: string[] = [];
  for (const line of block.split('\n')) {
    if (!line || line.startsWith(':')) continue;
    const colon = line.indexOf(':');
    const field = colon === -1 ? line : line.slice(0, colon);
    const value = colon === -1 ? '' : line.slice(colon + 1).replace(/^ /, '');
    if (field === 'event') event = value;
    else if (field === 'data') data.push(value);
  }
  return data.length ? { event, data: data.join('\n') } : null;
}

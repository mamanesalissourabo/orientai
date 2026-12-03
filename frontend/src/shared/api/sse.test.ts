import { readSSE } from './sse';

const encoder = new TextEncoder();

function streamOf(chunks: (string | Uint8Array)[]): ReadableStream<Uint8Array> {
  return new ReadableStream({
    start(controller) {
      for (const chunk of chunks) controller.enqueue(typeof chunk === 'string' ? encoder.encode(chunk) : chunk);
      controller.close();
    },
  });
}

async function collect(chunks: (string | Uint8Array)[]) {
  const out = [];
  for await (const message of readSSE(streamOf(chunks))) out.push(message);
  return out;
}

describe('readSSE', () => {
  it('découpe les événements, même coupés entre deux paquets', async () => {
    const messages = await collect(['event: step\ndata: {"step":"pro', 'fil"}\n\nevent: token\nda', 'ta: {"text":"Salut"}\n\n']);
    expect(messages).toEqual([
      { event: 'step', data: '{"step":"profil"}' },
      { event: 'token', data: '{"text":"Salut"}' },
    ]);
  });

  it('reconstitue un caractère UTF-8 coupé en deux', async () => {
    const bytes = encoder.encode('event: token\ndata: {"text":"é"}\n\n');
    const cut = bytes.indexOf(0xc3) + 1; // milieu du « é »
    const messages = await collect([bytes.slice(0, cut), bytes.slice(cut)]);
    expect(messages).toEqual([{ event: 'token', data: '{"text":"é"}' }]);
  });

  it('accepte les fins de ligne CRLF, y compris coupées entre deux paquets', async () => {
    const messages = await collect(['event: done\r\ndata: {}\r', '\n\r\nevent: saved\r\ndata: {"id":1}\r\n\r\n']);
    expect(messages).toEqual([
      { event: 'done', data: '{}' },
      { event: 'saved', data: '{"id":1}' },
    ]);
  });

  it('ignore les commentaires et rassemble les lignes data multiples', async () => {
    const messages = await collect([': ping\n\ndata: a\ndata: b\n\n', 'event: last\ndata: x']);
    expect(messages).toEqual([
      { event: 'message', data: 'a\nb' },
      { event: 'last', data: 'x' },
    ]);
  });
});

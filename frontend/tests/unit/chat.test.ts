import { afterEach, describe, expect, it, vi } from "vitest";
import { streamChat } from "@/services/chat";

vi.mock("@/services/config", () => ({
  apiUrl: (path: string) => `http://localhost:8000${path}`,
  USE_MOCKS: false,
}));

const request = { message: "Hello" };

function responseFromChunks(chunks: Uint8Array[]): Response {
  return new Response(
    new ReadableStream({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(chunk);
        controller.close();
      },
    }),
    { status: 200 },
  );
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("streamChat", () => {
  it.each(["\r\n", "\n"])("dispatches events separated by %j blank lines", async (newline) => {
    const body = [
      'data: {"type":"route","agent":"tutor"}',
      'data: {"type":"token","text":"Hello"}',
      'data: {"type":"sources","sources":["source"]}',
      'data: {"type":"done","session_id":"session"}',
      'data: {"type":"error","message":"problem"}',
      "",
    ].join(newline + newline);
    const fetchMock = vi
      .fn()
      .mockResolvedValue(responseFromChunks([new TextEncoder().encode(body)]));
    vi.stubGlobal("fetch", fetchMock);
    const callbacks = {
      onRoute: vi.fn(),
      onToken: vi.fn(),
      onSources: vi.fn(),
      onDone: vi.fn(),
      onError: vi.fn(),
    };

    await streamChat(request, callbacks);

    expect(fetchMock).toHaveBeenCalledWith(
      "http://localhost:8000/api/chat/stream",
      expect.objectContaining({ method: "POST", body: JSON.stringify(request) }),
    );
    expect(callbacks.onRoute).toHaveBeenCalledExactlyOnceWith("tutor");
    expect(callbacks.onToken).toHaveBeenCalledExactlyOnceWith("Hello");
    expect(callbacks.onSources).toHaveBeenCalledExactlyOnceWith(["source"]);
    expect(callbacks.onDone).toHaveBeenCalledExactlyOnceWith("session");
    expect(callbacks.onError).toHaveBeenCalledExactlyOnceWith("problem");
  });

  it("dispatches a CRLF frame before the stream ends when its boundary is split", async () => {
    let controller: ReadableStreamDefaultController<Uint8Array> | undefined;
    const stream = new ReadableStream<Uint8Array>({
      start(value) {
        controller = value;
      },
    });
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(stream)));
    const onToken = vi.fn();
    const streaming = streamChat(request, { onToken });
    const encoder = new TextEncoder();
    if (!controller) throw new Error("Stream controller not initialized");
    controller.enqueue(encoder.encode('data: {"type":"token","text":"live"}\r\n\r'));
    controller.enqueue(encoder.encode("\n"));

    await expect.poll(() => onToken.mock.calls.length, { timeout: 500 }).toBe(1);
    expect(onToken).toHaveBeenCalledExactlyOnceWith("live");
    controller.close();
    await streaming;
  });

  it("handles byte-split UTF-8, chunked LF boundaries and a final unterminated frame", async () => {
    const body =
      'data: {"type":"token","text":"café"}\n\n' +
      ": keep-alive\n\n" +
      "data: invalid\n\n" +
      'data: {"type":"done","session_id":"final"}';
    const bytes = new TextEncoder().encode(body);
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(responseFromChunks(Array.from(bytes, (byte) => Uint8Array.of(byte)))),
    );
    const onToken = vi.fn();
    const onDone = vi.fn();
    const onError = vi.fn();

    await streamChat(request, { onToken, onDone, onError });

    expect(onToken).toHaveBeenCalledExactlyOnceWith("café");
    expect(onDone).toHaveBeenCalledExactlyOnceWith("final");
    expect(onError).not.toHaveBeenCalled();
  });

  it("reports non-OK HTTP responses", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response(null, { status: 503 })));
    const onError = vi.fn();

    await streamChat(request, { onError });

    expect(onError).toHaveBeenCalledExactlyOnceWith("Stream failed (503)");
  });

  it("passes the abort signal to fetch and suppresses cancellation errors", async () => {
    const controller = new AbortController();
    const fetchMock = vi.fn((_url: string, init: RequestInit) => {
      return new Promise<Response>((_resolve, reject) => {
        init.signal?.addEventListener("abort", () =>
          reject(new DOMException("Aborted", "AbortError")),
        );
      });
    });
    vi.stubGlobal("fetch", fetchMock);
    const onError = vi.fn();
    const streaming = streamChat(request, { onError }, controller.signal);

    controller.abort();
    await streaming;

    expect(fetchMock).toHaveBeenCalledWith(
      expect.any(String),
      expect.objectContaining({ signal: controller.signal }),
    );
    expect(onError).not.toHaveBeenCalled();
  });
});

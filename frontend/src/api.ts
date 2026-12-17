let csrfToken = "";
let signedOutHandler: (() => void) | null = null;

export function setCsrf(token: string): void {
  csrfToken = token;
}

export function onSignedOut(handler: (() => void) | null): void {
  signedOutHandler = handler;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public messages: string[],
  ) {
    super(messages.join(" "));
  }
}

export function errorMessages(error: unknown): string[] {
  if (error instanceof ApiError) return error.messages;
  return ["처리 중 문제가 발생했습니다."];
}

interface Options {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  body?: unknown;
  signal?: AbortSignal;
  keepSession?: boolean;
}

export async function api<T>(path: string, options: Options = {}): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = {};
  if (method !== "GET") {
    headers["Content-Type"] = "application/json";
    headers["X-CSRF-Token"] = csrfToken;
  }
  let res: Response;
  try {
    res = await fetch(path, {
      method,
      headers,
      body: method === "GET" ? undefined : JSON.stringify(options.body ?? {}),
      signal: options.signal,
      credentials: "same-origin",
    });
  } catch (e) {
    if (e instanceof Error && e.name === "AbortError") throw e;
    throw new ApiError(0, ["서버에 연결할 수 없습니다. 연결 상태를 확인하세요."]);
  }
  if (res.ok) return res.json();

  let messages = ["요청을 처리하지 못했습니다."];
  try {
    const body = await res.json();
    if (Array.isArray(body.detail)) messages = body.detail.map(String);
  } catch {
  }
  if (res.status === 401 && !options.keepSession) signedOutHandler?.();
  throw new ApiError(res.status, messages);
}

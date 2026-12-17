const MAX_FILE = 5 * 1024 * 1024;
const MAX_INFLATED = 30 * 1024 * 1024;

export class UnreadableFile extends Error {}

async function inflate(data: Uint8Array): Promise<Uint8Array> {
  if (typeof DecompressionStream === "undefined") {
    throw new UnreadableFile("이 브라우저에서는 엑셀 파일을 읽을 수 없습니다. 내용을 복사해 붙여넣으십시오.");
  }
  const stream = new Blob([data as BlobPart]).stream().pipeThrough(new DecompressionStream("deflate-raw"));
  return new Uint8Array(await new Response(stream).arrayBuffer());
}

async function unzip(buffer: ArrayBuffer, want: (name: string) => boolean): Promise<Map<string, string>> {
  const view = new DataView(buffer);
  const bytes = new Uint8Array(buffer);
  let end = -1;
  for (let i = bytes.length - 22; i >= Math.max(0, bytes.length - 65557); i--) {
    if (view.getUint32(i, true) === 0x06054b50) {
      end = i;
      break;
    }
  }
  if (end < 0) throw new UnreadableFile("파일을 읽을 수 없습니다.");
  const count = view.getUint16(end + 10, true);
  let at = view.getUint32(end + 16, true);
  const decoder = new TextDecoder();
  const out = new Map<string, string>();
  let total = 0;
  for (let n = 0; n < count && at + 46 <= bytes.length; n++) {
    if (view.getUint32(at, true) !== 0x02014b50) break;
    const method = view.getUint16(at + 10, true);
    const packed = view.getUint32(at + 20, true);
    const size = view.getUint32(at + 24, true);
    const nameLength = view.getUint16(at + 28, true);
    const extraLength = view.getUint16(at + 30, true);
    const commentLength = view.getUint16(at + 32, true);
    const local = view.getUint32(at + 42, true);
    const name = decoder.decode(bytes.subarray(at + 46, at + 46 + nameLength));
    at += 46 + nameLength + extraLength + commentLength;
    if (!want(name) || local + 30 > bytes.length) continue;
    total += size;
    if (total > MAX_INFLATED) throw new UnreadableFile("파일이 너무 큽니다.");
    const start = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
    const raw = bytes.subarray(start, start + packed);
    if (method === 0) out.set(name, decoder.decode(raw));
    else if (method === 8) out.set(name, decoder.decode(await inflate(raw)));
  }
  return out;
}

function xml(text: string): Document {
  return new DOMParser().parseFromString(text, "application/xml");
}

async function xlsxText(buffer: ArrayBuffer): Promise<string> {
  const files = await unzip(buffer, (name) => name === "xl/sharedStrings.xml" || /^xl\/worksheets\/sheet\d+\.xml$/.test(name));
  const shared: string[] = [];
  const strings = files.get("xl/sharedStrings.xml");
  if (strings) {
    for (const item of xml(strings).getElementsByTagName("si")) {
      shared.push([...item.getElementsByTagName("t")].filter((t) => t.parentElement?.tagName !== "rPh").map((t) => t.textContent ?? "").join(""));
    }
  }
  const lines: string[] = [];
  const sheets = [...files.keys()].filter((name) => name !== "xl/sharedStrings.xml").sort((a, b) => a.localeCompare(b, "en", { numeric: true }));
  for (const name of sheets) {
    for (const row of xml(files.get(name) ?? "").getElementsByTagName("row")) {
      const cells: string[] = [];
      for (const cell of row.getElementsByTagName("c")) {
        const kind = cell.getAttribute("t");
        const value = cell.getElementsByTagName("v")[0]?.textContent ?? "";
        if (kind === "s") cells.push(shared[Number(value)] ?? "");
        else if (kind === "inlineStr") cells.push([...cell.getElementsByTagName("t")].map((t) => t.textContent ?? "").join(""));
        else cells.push(value);
      }
      if (cells.some((c) => c.trim())) lines.push(cells.join("\t"));
    }
  }
  if (lines.length === 0) throw new UnreadableFile("파일에서 내용을 찾지 못했습니다.");
  return lines.join("\n");
}

function htmlText(text: string): string {
  const doc = new DOMParser().parseFromString(text, "text/html");
  const rows = [...doc.querySelectorAll("tr")].map((row) =>
    [...row.querySelectorAll("th,td")].map((cell) => (cell.textContent ?? "").replace(/\s+/g, " ").trim()).join("\t"),
  );
  return rows.some((r) => r.trim()) ? rows.join("\n") : (doc.body.textContent ?? "");
}

function decode(buffer: ArrayBuffer): string {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(buffer);
  } catch {
    return new TextDecoder("euc-kr").decode(buffer);
  }
}

export async function fileToText(file: File): Promise<string> {
  if (file.size > MAX_FILE) throw new UnreadableFile("5MB 이하의 파일만 읽을 수 있습니다.");
  const buffer = await file.arrayBuffer();
  const head = new Uint8Array(buffer.slice(0, 8));
  const starts = (...sig: number[]) => sig.every((b, i) => head[i] === b);
  if (starts(0x50, 0x4b, 0x03, 0x04)) return xlsxText(buffer);
  if (starts(0xd0, 0xcf, 0x11, 0xe0) || starts(0x25, 0x50, 0x44, 0x46)) {
    throw new UnreadableFile("이 형식의 파일은 읽을 수 없습니다. 내용을 복사해 붙여넣으십시오.");
  }
  const text = decode(buffer);
  if (/^\s*(<\?xml|<!doctype|<html|<table|<meta)/i.test(text)) return htmlText(text);
  if (text.includes("\u0000")) throw new UnreadableFile("이 형식의 파일은 읽을 수 없습니다. 내용을 복사해 붙여넣으십시오.");
  return text;
}

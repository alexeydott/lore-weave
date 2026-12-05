// Client-side parsing/sorting for the chapter-import review screen.
//
// The OS-provided FileList order is not numeric (and a folder pick via
// webkitdirectory is unordered), so we natural-sort by the leading numeric
// prefix of the filename (e.g. 0001-八百年后.txt → 1). Titles are previewed from
// the content's CJK chapter header (第N章 …) — the backend re-derives/validates,
// and any inline edit here is sent as an override.

export interface ParsedChapter {
  /** stable client id (filename + index) for React keys + selection */
  id: string;
  file: File;
  filename: string;
  /** previewed/edited title sent as an override to the bulk endpoint */
  title: string;
  /** byte size of the file */
  size: number;
  /** full text content (read once, kept in memory for the import) */
  content: string;
  /** excluded from import when false */
  included: boolean;
}

/** Leading integer of a filename ("0012-foo.txt" → 12), or null if none. */
function leadingNumber(name: string): number | null {
  const m = name.match(/^\D*(\d+)/);
  return m ? parseInt(m[1], 10) : null;
}

/** Numeric-aware filename comparator: numeric prefix first, then locale string. */
export function naturalCompare(a: string, b: string): number {
  const na = leadingNumber(a);
  const nb = leadingNumber(b);
  if (na !== null && nb !== null && na !== nb) return na - nb;
  return a.localeCompare(b, undefined, { numeric: true, sensitivity: 'base' });
}

const CJK_HEADER = /^\s*第\s*\d+\s*[章节回卷]\s*(.+?)\s*$/;

/** A heading is short and does not end a sentence; a prose opener ("Караван
 *  выходил из Акташа на рассвете, когда соляные пустоши…") is neither. CJK
 *  headers are matched explicitly, so this only decides whether a NON-header
 *  first line may stand as the title. */
function looksLikeProse(line: string): boolean {
  const words = line.split(/\s+/).length;
  return line.length > 80 || words > 12 || (words >= 6 && /[.!?…]["»”')\]]*\s*$/.test(line));
}

/** Filename sans extension, and without a LEADING numbering segment
 *  ("01 - Караван.txt" / "012. Караван.txt" → "Караван"; "Глава 1. Начало.txt"
 *  is not numbered-led and stays whole). */
function titleFromFilename(filename: string): string {
  const base = filename.replace(/\.[^.]+$/, '');
  const titled = base.replace(/^\s*\d+\s*(?:[-–—.)]\s*)?/, '').trim();
  return titled || base.trim();
}

/** Preview a chapter title: CJK header in content → first line when it reads as
 *  a heading → filename after its numbering → filename (sans extension). Capped
 *  to 120 chars.
 *
 *  The first line used to win unconditionally, so a chapter file that opens on
 *  prose (no "Глава N" heading) was imported with a 120-char sentence for its
 *  title — in every list, the studio tree and the evidence cards (seen live
 *  2026-12-05). A prose opener now falls back to the file name. */
export function parseChapterTitle(filename: string, content: string): string {
  const lines = content.split('\n', 6);
  for (const raw of lines) {
    const line = raw.trim();
    if (!line) continue;
    const m = line.match(CJK_HEADER);
    if (m) return cap(m[1].trim());
    return looksLikeProse(line) ? cap(titleFromFilename(filename)) : cap(line);
  }
  return cap(titleFromFilename(filename));
}

function cap(s: string): string {
  return s.length > 120 ? s.slice(0, 120) : s;
}

const ALLOWED = ['.txt'];

/** Keep only importable plain-text files (folder picks include everything). */
export function filterTxtFiles(files: File[]): File[] {
  return files.filter((f) => ALLOWED.some((ext) => f.name.toLowerCase().endsWith(ext)));
}

/**
 * Read + parse the selected .txt files into sorted ParsedChapter rows, reporting
 * progress (0..1) as files are read. Reads sequentially to keep memory bounded
 * and progress monotonic for very large folders (4000+).
 */
export async function readChapters(
  files: File[],
  onProgress?: (done: number, total: number) => void,
): Promise<ParsedChapter[]> {
  const sorted = [...files].sort((a, b) => naturalCompare(a.name, b.name));
  const out: ParsedChapter[] = [];
  for (let i = 0; i < sorted.length; i++) {
    const file = sorted[i];
    const content = await file.text();
    out.push({
      id: `${file.name}#${i}`,
      file,
      filename: file.name,
      title: parseChapterTitle(file.name, content),
      size: file.size,
      content,
      included: true,
    });
    onProgress?.(i + 1, sorted.length);
  }
  return out;
}

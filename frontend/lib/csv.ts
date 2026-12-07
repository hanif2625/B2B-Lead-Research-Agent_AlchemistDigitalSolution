import { nameFromUrl } from "./format";

/** RFC-4180-style CSV parser (quotes, escaped quotes, CRLF). */
export function parseCsv(text: string): string[][] {
  const s = text.replace(/^\uFEFF/, "");
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let inQuotes = false;
  const pushRow = () => {
    row.push(cell);
    cell = "";
    if (row.some((c) => c.trim() !== "")) rows.push(row);
    row = [];
  };
  for (let i = 0; i < s.length; i++) {
    const c = s[i];
    if (inQuotes) {
      if (c === '"') {
        if (s[i + 1] === '"') {
          cell += '"';
          i++;
        } else {
          inQuotes = false;
        }
      } else {
        cell += c;
      }
    } else if (c === '"') {
      inQuotes = true;
    } else if (c === ",") {
      row.push(cell);
      cell = "";
    } else if (c === "\n" || c === "\r") {
      if (c === "\r" && s[i + 1] === "\n") i++;
      pushRow();
    } else {
      cell += c;
    }
  }
  if (cell !== "" || row.length > 0) pushRow();
  return rows;
}

export interface BatchItem {
  company_name: string;
  website?: string;
}

const NAME_HEADERS = ["company_name", "company", "name", "organization", "organisation"];
const URL_HEADERS = ["website", "url", "domain", "site", "company_url"];

export function csvToBatch(text: string, maxItems: number): { items: BatchItem[]; errors: string[]; truncated: boolean } {
  const rows = parseCsv(text);
  const errors: string[] = [];
  if (rows.length < 2) {
    return { items: [], errors: ["CSV needs a header row plus at least one company row."], truncated: false };
  }
  const header = rows[0].map((h) => h.trim().toLowerCase());
  const nameIdx = header.findIndex((h) => NAME_HEADERS.includes(h));
  const urlIdx = header.findIndex((h) => URL_HEADERS.includes(h));
  if (nameIdx === -1 && urlIdx === -1) {
    return { items: [], errors: ["Header must include company_name and/or website columns."], truncated: false };
  }
  const items: BatchItem[] = [];
  rows.slice(1).forEach((r, i) => {
    const website = (urlIdx >= 0 ? r[urlIdx] ?? "" : "").trim();
    const name = (nameIdx >= 0 ? r[nameIdx] ?? "" : "").trim() || nameFromUrl(website);
    if (!name) {
      errors.push(`Row ${i + 2}: no company name or website, skipped.`);
      return;
    }
    items.push({ company_name: name, website: website || undefined });
  });
  const truncated = items.length > maxItems;
  return { items: items.slice(0, maxItems), errors, truncated };
}

/** Neutralise spreadsheet formula injection in text cells. */
export function safeCell(value: string): string {
  return value.length > 0 && "=+-@\t\r".includes(value[0]) ? `'${value}` : value;
}

export type CellValue = string | number | boolean | null | undefined;

export function toCsv(rows: Record<string, CellValue>[], columns: string[]): string {
  const esc = (v: CellValue): string => {
    if (v === null || v === undefined) return "";
    const s = typeof v === "string" ? safeCell(v) : String(v);
    return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = [columns.join(",")];
  for (const r of rows) lines.push(columns.map((c) => esc(r[c])).join(","));
  return lines.join("\r\n") + "\r\n";
}

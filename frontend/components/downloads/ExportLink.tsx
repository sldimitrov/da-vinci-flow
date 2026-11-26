import { FileSpreadsheet } from "lucide-react";

/**
 * Downloads the list as .xlsx with the same filters the list shows. A plain link: the backend builds the
 * file (masked identifiers, audit), the browser saves it. Empty filters are left out.
 */
export function ExportLink({ path, filters }: { path: string; filters: Record<string, string | undefined> }) {
  const query = new URLSearchParams(
    Object.entries(filters).filter((entry): entry is [string, string] => Boolean(entry[1])),
  ).toString();
  return (
    <a href={query ? `${path}?${query}` : path} download
      className="inline-flex items-center gap-2 rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
      <FileSpreadsheet aria-hidden="true" className="size-4" />
      Експорт (Excel)
    </a>
  );
}

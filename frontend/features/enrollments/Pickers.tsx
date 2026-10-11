"use client";

import { useDeferredValue, useState } from "react";

import { api } from "@/lib/api-client/client";

type Option = { id: string; label: string; hint?: string | null };

/** Search box with a short result list; shows the chosen item with a "change" link. */
function SearchPicker({ id, label, options, search, onSearch, selected, onSelect, isPending, error }: {
  id: string; label: string; options: Option[]; search: string; onSearch: (value: string) => void;
  selected: Option | null; onSelect: (option: Option | null) => void; isPending: boolean; error?: string;
}) {
  if (selected) {
    return (
      <div className="space-y-1">
        <span className="block text-sm font-medium">{label}</span>
        <div className="flex items-center gap-3 rounded-md border border-border bg-canvas px-3 py-2">
          <span>{selected.label}</span>
          {selected.hint && <span className="text-xs text-muted">{selected.hint}</span>}
          <button type="button" onClick={() => onSelect(null)} className="ml-auto text-sm text-primary hover:underline">
            Промени
          </button>
        </div>
      </div>
    );
  }
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium">{label}</label>
      <input id={id} type="search" value={search} onChange={(e) => onSearch(e.target.value)} placeholder="Търсене…"
        className={`w-full rounded-md border bg-surface px-3 py-2 ${error ? "border-danger" : "border-border"}`} />
      {error && <p className="text-sm text-danger">{error}</p>}
      <ul className="max-h-48 overflow-y-auto rounded-md border border-border bg-surface" aria-label={`${label}: резултати`}>
        {isPending && <li className="px-3 py-2 text-sm text-muted">Зареждане…</li>}
        {!isPending && options.length === 0 && <li className="px-3 py-2 text-sm text-muted">Няма резултати.</li>}
        {options.map((option) => (
          <li key={option.id}>
            <button type="button" onClick={() => onSelect(option)}
              className="flex w-full gap-3 px-3 py-1.5 text-left text-sm hover:bg-canvas">
              <span>{option.label}</span>
              {option.hint && <span className="text-xs text-muted">{option.hint}</span>}
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function ParticipantPicker({ selected, onSelect, error }: {
  selected: Option | null; onSelect: (option: Option | null) => void; error?: string;
}) {
  const [search, setSearch] = useState("");
  const deferred = useDeferredValue(search.trim());
  const { data, isPending } = api.useQuery("get", "/api/v1/participants", {
    params: { query: { search: deferred || undefined, status: "ACTIVE", page_size: 20 } },
  });
  const options = (data?.items ?? []).map((p) => ({ id: p.id, label: p.full_name, hint: p.code }));
  return <SearchPicker id="participant" label="Курсист" options={options} search={search} onSearch={setSearch}
    selected={selected} onSelect={onSelect} isPending={isPending} error={error} />;
}

export function PayerPicker({ selected, onSelect, error }: {
  selected: Option | null; onSelect: (option: Option | null) => void; error?: string;
}) {
  const [search, setSearch] = useState("");
  const deferred = useDeferredValue(search.trim());
  const { data, isPending } = api.useQuery("get", "/api/v1/payers", {
    params: { query: { search: deferred || undefined, page_size: 20 } },
  });
  const options = (data?.items ?? []).map((p) => ({ id: p.id, label: p.display_name, hint: p.phone ?? p.email }));
  return <SearchPicker id="payer" label="Платец (напр. родител)" options={options} search={search} onSearch={setSearch}
    selected={selected} onSelect={onSelect} isPending={isPending} error={error} />;
}

export type { Option };

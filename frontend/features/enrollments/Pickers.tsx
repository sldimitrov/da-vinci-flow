"use client";

import { useDeferredValue, useState } from "react";

import { SearchPicker, type Option } from "@/components/forms/SearchPicker";
import { api } from "@/lib/api-client/client";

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

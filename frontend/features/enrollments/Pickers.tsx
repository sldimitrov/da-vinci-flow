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

/** Courses that take enrollments: OPEN and ACTIVE (the backend checks this again on create). */
export function CoursePicker({ selected, onSelect, error }: {
  selected: Option | null; onSelect: (option: Option | null) => void; error?: string;
}) {
  const [search, setSearch] = useState("");
  const deferred = useDeferredValue(search.trim());
  const query = (status: "OPEN" | "ACTIVE") => ({
    params: { query: { search: deferred || undefined, status, sort: "start_date", page_size: 20 } },
  });
  const open = api.useQuery("get", "/api/v1/courses", query("OPEN"));
  const active = api.useQuery("get", "/api/v1/courses", query("ACTIVE"));
  const options = [...(open.data?.items ?? []), ...(active.data?.items ?? [])]
    .map((c) => ({ id: c.id, label: c.name, hint: c.code }));
  return <SearchPicker id="course" label="Курс" options={options} search={search} onSearch={setSearch}
    selected={selected} onSelect={onSelect} isPending={open.isPending || active.isPending} error={error} />;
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

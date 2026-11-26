"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useState } from "react";

import { useHasPermission } from "@/lib/auth/permissions";

import { AssignmentTable } from "./AssignmentTable";
import { ASSIGNMENT_STATUS_LABELS, type AssignmentStatus } from "./status";

/** ?status= sets the starting filter (e.g. from a dashboard card). */
export function AssignmentList() {
  const [status, setStatus] = useState<AssignmentStatus | "">((useSearchParams().get("status") as AssignmentStatus) ?? "");
  const canCreate = useHasPermission("ASSIGNMENT_WRITE");

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label htmlFor="assignment-status" className="block text-xs font-medium text-muted">Статус</label>
          <select id="assignment-status" value={status} onChange={(e) => setStatus(e.target.value as AssignmentStatus | "")}
            className="rounded-md border border-border bg-surface px-3 py-1.5">
            <option value="">Всички</option>
            {Object.entries(ASSIGNMENT_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        {canCreate && (
          <Link href="/trainer-assignments/new" className="ml-auto rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover">
            Ново възлагане
          </Link>
        )}
      </div>
      <AssignmentTable status={status || undefined} />
    </div>
  );
}

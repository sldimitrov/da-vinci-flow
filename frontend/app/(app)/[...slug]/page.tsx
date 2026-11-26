import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/shell/PageHeader";
import { findNavItem } from "@/lib/navigation";

/**
 * Temporary placeholder for navigation items whose screens aren't built yet,
 * so the shell can be clicked through. A real page at the same path (e.g.
 * app/(app)/courses/page.tsx) takes precedence over this catch-all.
 * Unknown paths and items in hidden navigation groups return 404.
 */
function match(slug: string[]) {
  const pathname = `/${slug.join("/")}`;
  const found = findNavItem(pathname);
  if (!found || found.group.hidden || found.item.href !== pathname) return null;
  return found;
}

export async function generateMetadata(props: PageProps<"/[...slug]">): Promise<Metadata> {
  const { slug } = await props.params;
  const found = match(slug);
  return found ? { title: found.item.label } : {};
}

export default async function PlaceholderPage(props: PageProps<"/[...slug]">) {
  const { slug } = await props.params;
  const found = match(slug);
  if (!found) notFound();

  return (
    <>
      <PageHeader title={found.item.label} breadcrumbs={[found.group.label, found.item.label]} />
      <p className="text-muted">Този екран все още не е изграден.</p>
    </>
  );
}

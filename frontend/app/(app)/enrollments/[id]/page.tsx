import type { Metadata } from "next";

import { EnrollmentWorkspace } from "@/features/enrollments/EnrollmentWorkspace";

export const metadata: Metadata = { title: "Записване" };

export default async function EnrollmentPage(props: PageProps<"/enrollments/[id]">) {
  const { id } = await props.params;
  return <EnrollmentWorkspace enrollmentId={id} />;
}

import type { Metadata } from "next";

import { AssignmentWorkspace } from "@/features/assignments/AssignmentWorkspace";

export const metadata: Metadata = { title: "Възлагане" };

export default async function TrainerAssignmentPage(props: PageProps<"/trainer-assignments/[id]">) {
  const { id } = await props.params;
  return <AssignmentWorkspace assignmentId={id} />;
}

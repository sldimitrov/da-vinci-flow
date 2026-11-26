import type { Metadata } from "next";

import { CourseDetail } from "@/features/courses/CourseDetail";

export const metadata: Metadata = { title: "Курс" };

export default async function CoursePage(props: PageProps<"/courses/[id]">) {
  const { id } = await props.params;
  return <CourseDetail courseId={id} />;
}

import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { CourseList } from "@/features/courses/CourseList";

export const metadata: Metadata = { title: "Курсове" };

export default function CoursesPage() {
  return (
    <>
      <PageHeader title="Курсове" breadcrumbs={["Курсове"]} />
      <CourseList />
    </>
  );
}

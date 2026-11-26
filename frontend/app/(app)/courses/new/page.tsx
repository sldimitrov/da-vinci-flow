import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { CourseForm } from "@/features/courses/CourseForm";

export const metadata: Metadata = { title: "Нов курс" };

export default function NewCoursePage() {
  return (
    <>
      <PageHeader title="Нов курс" breadcrumbs={["Курсове", "Нов курс"]} />
      <CourseForm />
    </>
  );
}

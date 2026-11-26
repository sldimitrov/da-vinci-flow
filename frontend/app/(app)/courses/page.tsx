import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import { CourseList } from "@/features/courses/CourseList";

export const metadata: Metadata = { title: "Курсове" };

export default function CoursesPage() {
  return (
    <>
      <PageHeader title="Курсове" breadcrumbs={["Курсове"]} />
      {/* The list reads ?status= from the URL, which needs a Suspense boundary. */}
      <Suspense>
        <CourseList />
      </Suspense>
    </>
  );
}

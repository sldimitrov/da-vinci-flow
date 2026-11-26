import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { TrainerList } from "@/features/trainers/TrainerList";

export const metadata: Metadata = { title: "Обучители" };

export default function TrainersPage() {
  return (
    <>
      <PageHeader title="Обучители" breadcrumbs={["Обучители"]} />
      <TrainerList />
    </>
  );
}

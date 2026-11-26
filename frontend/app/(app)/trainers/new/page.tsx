import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { TrainerCreate } from "@/features/trainers/TrainerCreate";

export const metadata: Metadata = { title: "Нов обучител" };

export default function NewTrainerPage() {
  return (
    <>
      <PageHeader title="Нов обучител" breadcrumbs={["Обучители", "Нов обучител"]} />
      <TrainerCreate />
    </>
  );
}

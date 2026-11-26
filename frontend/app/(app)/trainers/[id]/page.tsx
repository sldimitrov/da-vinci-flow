import type { Metadata } from "next";

import { TrainerDetail } from "@/features/trainers/TrainerDetail";

export const metadata: Metadata = { title: "Обучител" };

export default async function TrainerPage(props: PageProps<"/trainers/[id]">) {
  const { id } = await props.params;
  return <TrainerDetail trainerId={id} />;
}

import type { Metadata } from "next";

import { ParticipantDetail } from "@/features/participants/ParticipantDetail";

export const metadata: Metadata = { title: "Курсист" };

export default async function ParticipantPage(props: PageProps<"/participants/[id]">) {
  const { id } = await props.params;
  return <ParticipantDetail participantId={id} />;
}

"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api-client/client";

import { TrainerForm, toTrainerBody } from "./TrainerForm";

export function TrainerCreate() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const create = api.useMutation("post", "/api/v1/trainers");

  return (
    <TrainerForm
      submitLabel="Създай обучител" pendingLabel="Създаване…" fallbackError="Обучителят не можа да бъде създаден."
      isPending={create.isPending} error={create.error} onCancel={() => router.back()}
      onSubmit={(values) => create.mutate({ body: toTrainerBody(values) }, {
        onSuccess: (trainer) => {
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainers"] });
          router.push(`/trainers/${trainer.id}`);
        },
      })}
    />
  );
}

"use client";

import { useQuery } from "@tanstack/react-query";
import { useSearchParams } from "next/navigation";
import * as React from "react";

import { Loading, PageHeader, QueryState } from "@/components/common";
import { TaskForm, emptyDefinition } from "@/components/task-form";
import { api } from "@/lib/api";

function NewTask() {
  const search = useSearchParams();
  const from = search.get("from");
  const gym = search.get("gym");
  const source = useQuery({ queryKey: ["task", from], queryFn: () => api(`/tasks/${from}`), enabled: !!from });
  const chosen = useQuery({ queryKey: ["gym", gym], queryFn: () => api(`/gyms/${gym}`), enabled: !!gym && !from });

  const header = <PageHeader breadcrumb={[{ label: "Tasks", href: "/tasks" }, { label: "New task" }]} title="New task" description="Describe the request, choose the environment and say how success is verified." />;
  if (from) {
    return (
      <>
        {header}
        <QueryState query={source}>
          {(task) => {
            const definition = { ...task.definition, name: `${task.definition.name} (copy)`, benchmark: null };
            delete definition.id;
            delete definition.validation_status;
            return <TaskForm initial={definition} initialModelId={task.default_model_id} />;
          }}
        </QueryState>
      </>
    );
  }
  const initial = emptyDefinition();
  if (gym) {
    if (chosen.isPending) return <Loading />;
    // An unknown gym in the address is ignored: the form then asks for one.
    if (chosen.data) Object.assign(initial, { gym: { id: gym, version: null }, system_message: chosen.data.system_message.content });
  }
  return (
    <>
      {header}
      <TaskForm initial={initial} />
    </>
  );
}

export default function Page() {
  return (
    <React.Suspense fallback={<Loading />}>
      <NewTask />
    </React.Suspense>
  );
}

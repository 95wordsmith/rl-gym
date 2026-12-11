"use client";

import { useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";

import { Notice, PageHeader, QueryState } from "@/components/common";
import { TaskForm } from "@/components/task-form";
import { api } from "@/lib/api";

export default function EditTaskPage() {
  const { id } = useParams<{ id: string }>();
  const query = useQuery({ queryKey: ["task", id], queryFn: () => api(`/tasks/${id}`), staleTime: 0, gcTime: 0 });
  return (
    <QueryState query={query}>
      {(task) => {
        const definition = { ...task.definition };
        delete definition.id;
        delete definition.validation_status;
        return (
          <>
            <PageHeader breadcrumb={[{ label: "Tasks", href: "/tasks" }, { label: task.name, href: `/tasks/${id}` }, { label: "Edit" }]} title={`Edit: ${task.name}`} />
            {task.source === "builtin" ? (
              <Notice tone="warning">Built-in oracle tasks are read-only. Duplicate the task to edit a copy.</Notice>
            ) : (
              <TaskForm key={task.updated_at} initial={definition} taskId={id} initialModelId={task.default_model_id} />
            )}
          </>
        );
      }}
    </QueryState>
  );
}

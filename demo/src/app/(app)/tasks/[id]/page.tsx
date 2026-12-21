import { TaskView } from "@/components/task-view";
import { taskIds } from "@/lib/static-data";

export function generateStaticParams() {
  return taskIds().map((id) => ({ id }));
}

export const dynamicParams = false;

export default async function TaskPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <TaskView id={id} />;
}

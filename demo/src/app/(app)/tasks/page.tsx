"use client";

import { Plus } from "lucide-react";
import Link from "next/link";
import * as React from "react";

import { DifficultyBadge, PageHeader, QueryState } from "@/components/common";
import { Tooltip } from "@/components/ui/overlay";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import { Table, Td, Th, Tr } from "@/components/ui/table";
import { useCatalog, useTasks } from "@/lib/demo-data";

export default function TasksPage() {
  const tasks = useTasks();
  const catalog = useCatalog();
  const [gym, setGym] = React.useState("");
  const [difficulty, setDifficulty] = React.useState("");
  const [query, setQuery] = React.useState("");
  const names = Object.fromEntries((catalog.data?.gyms ?? []).map((g) => [g.id, g.name]));
  return (
    <div>
      <PageHeader
        title="Tasks"
        description="A task is a request to an agent plus the verifiers that decide, from the final database state, whether it was carried out. Every ready-made task carries a reference solution that proves it is solvable."
        actions={
          <Tooltip content="The task editor (solve the task by hand, try verifiers before and after, validate) needs the full platform.">
            <span>
              <Button variant="primary" disabled>
                <Plus /> New task
              </Button>
            </span>
          </Tooltip>
        }
      />
      <div className="mb-3 flex flex-wrap gap-2">
        <Input className="w-64" placeholder="Search tasks…" value={query} onChange={(e) => setQuery(e.target.value)} aria-label="Search tasks" />
        <Select className="w-56" value={gym} onChange={(e) => setGym(e.target.value)} aria-label="Gym">
          <option value="">All gyms</option>
          {(catalog.data?.gyms ?? []).map((g) => (
            <option key={g.id} value={g.id}>
              {g.name}
            </option>
          ))}
        </Select>
        <Select className="w-40" value={difficulty} onChange={(e) => setDifficulty(e.target.value)} aria-label="Difficulty">
          <option value="">Any difficulty</option>
          <option value="easy">easy</option>
          <option value="medium">medium</option>
          <option value="hard">hard</option>
        </Select>
      </div>
      <QueryState query={tasks}>
        {(all) => {
          const q = query.toLowerCase();
          const shown = all.filter((t) => (!gym || t.gym_id === gym) && (!difficulty || t.difficulty === difficulty) && (!q || `${t.name} ${t.user_prompt} ${t.tags.join(" ")}`.toLowerCase().includes(q)));
          return (
            <Card>
              <Table>
                <thead>
                  <tr>
                    <Th>Task</Th>
                    <Th>Gym</Th>
                    <Th>Difficulty</Th>
                    <Th>Verifiers</Th>
                    <Th className="text-right">Steps</Th>
                    <Th>Status</Th>
                  </tr>
                </thead>
                <tbody>
                  {shown.map((t) => (
                    <Tr key={t.id}>
                      <Td className="max-w-xl">
                        <Link href={`/tasks/${t.id}`} className="font-medium hover:text-accent hover:underline">
                          {t.name}
                        </Link>
                        <p className="line-clamp-1 text-xs text-muted">{t.user_prompt}</p>
                      </Td>
                      <Td className="whitespace-nowrap text-xs">{names[t.gym_id] ?? t.gym_id}</Td>
                      <Td>
                        <DifficultyBadge difficulty={t.difficulty} />
                      </Td>
                      <Td>
                        <span className="flex flex-wrap gap-1">
                          {t.verifier_types.map((v) => (
                            <Badge key={v} tone="outline">
                              {v}
                            </Badge>
                          ))}
                          <span className="text-xs text-muted">×{t.verifiers}</span>
                        </span>
                      </Td>
                      <Td className="tabular text-right">{t.solution_steps}</Td>
                      <Td>{t.validated ? <Badge tone="success">Validated</Badge> : <Badge tone="danger">Invalid</Badge>}</Td>
                    </Tr>
                  ))}
                </tbody>
              </Table>
              <p className="border-t border-border px-3 py-2 text-xs text-muted">
                {shown.length} of {all.length} tasks
              </p>
            </Card>
          );
        }}
      </QueryState>
    </div>
  );
}

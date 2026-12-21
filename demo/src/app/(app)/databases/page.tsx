"use client";

import { RotateCcw } from "lucide-react";
import * as React from "react";

import { DbExplorer } from "@/components/db-explorer";
import { GymPicker, useQueryParam } from "@/components/gym-picker";
import { Notice, PageHeader } from "@/components/common";
import { Button } from "@/components/ui/primitives";
import { useCatalog } from "@/lib/demo-data";
import { bytes } from "@/lib/utils";

const SAMPLES: Record<string, string> = {
  helpdesk: "SELECT t.id, t.subject, t.priority, t.status, g.name AS team\nFROM tickets t JOIN groups g ON g.id = t.group_id\nWHERE t.status IN ('new', 'open') AND t.priority = 'urgent'\nORDER BY t.sla_due_at LIMIT 20;",
  crm: "SELECT stage, COUNT(*) AS deals, SUM(amount_cents) / 100 AS total_usd\nFROM opportunities GROUP BY stage ORDER BY total_usd DESC;",
  ecommerce: "SELECT status, COUNT(*) AS orders, ROUND(SUM(total_cents) / 100.0, 2) AS revenue\nFROM orders GROUP BY status ORDER BY orders DESC;",
  projects: "SELECT p.key, p.name, COUNT(i.key) AS issues\nFROM projects p LEFT JOIN issues i ON i.project_key = p.key\nGROUP BY p.key ORDER BY issues DESC;",
  messaging: "SELECT c.name, COUNT(m.id) AS messages\nFROM channels c LEFT JOIN messages m ON m.channel_id = c.id\nGROUP BY c.id ORDER BY messages DESC LIMIT 15;",
};

export default function DatabasesPage() {
  const [gymId, setGymId] = useQueryParam("gym", "helpdesk");
  const catalog = useCatalog();
  const gym = catalog.data?.gyms.find((g) => g.id === gymId);
  const [generation, setGeneration] = React.useState(0);
  return (
    <div>
      <PageHeader
        title="Databases"
        description="Every gym's seed database: the starting state of its tasks and chats. Here it is opened in your browser with SQLite compiled to WebAssembly — browse it or run your own SQL."
        actions={
          <>
            <GymPicker value={gymId} onChange={setGymId} className="w-64" />
            <Button onClick={() => setGeneration((g) => g + 1)}>
              <RotateCcw /> Reset
            </Button>
          </>
        }
      />
      {gym && (
        <p className="mb-3 text-xs text-muted">
          {gym.tables} tables · {gym.rows.toLocaleString()} rows · {bytes(gym.db_gz_bytes)} compressed download
        </p>
      )}
      <Explorer key={`${gymId}:${generation}`} gymId={gymId} />
      <Notice className="mt-4">
        In the full platform you can also upload more seed databases for a gym (a .sql script or SQLite file, checked against the gym&apos;s schema), choose a gym&apos;s default, take content-addressed snapshots and compare any two of them row by row.
      </Notice>
    </div>
  );
}

import { useGymDb } from "@/lib/use-gym-db";

function Explorer({ gymId }: { gymId: string }) {
  const work = useGymDb(gymId);
  return <DbExplorer db={work.db} error={work.error} version={work.version} sampleQuery={SAMPLES[gymId] ?? "SELECT name, type FROM sqlite_master WHERE type = 'table' ORDER BY name;"} height={520} />;
}

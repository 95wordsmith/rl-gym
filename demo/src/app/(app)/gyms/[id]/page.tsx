import { GymView } from "@/components/gym-view";
import { gymIds } from "@/lib/static-data";

export function generateStaticParams() {
  return gymIds().map((id) => ({ id }));
}

export const dynamicParams = false;

export default async function GymPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <GymView id={id} />;
}

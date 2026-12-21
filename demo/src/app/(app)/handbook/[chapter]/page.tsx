import { HandbookChapter } from "@/components/handbook-chapter";
import content from "@/content/handbook.json";

export function generateStaticParams() {
  return (content as any).groups.flatMap((group: any) => group.chapters.map((chapter: any) => ({ chapter: chapter.slug })));
}

export const dynamicParams = false;

export default async function ChapterPage({ params }: { params: Promise<{ chapter: string }> }) {
  const { chapter } = await params;
  return <HandbookChapter slug={chapter} />;
}

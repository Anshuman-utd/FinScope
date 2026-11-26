import { ResearchSessionView } from "@/components/research/research-session";
export default async function SessionPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <ResearchSessionView id={id} />;
}

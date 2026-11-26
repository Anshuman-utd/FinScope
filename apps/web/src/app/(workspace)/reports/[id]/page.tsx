import { SavedReport } from "@/components/research/saved-report";
export default async function ReportPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <SavedReport id={id} />;
}

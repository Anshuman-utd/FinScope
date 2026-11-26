import { CompanyDetail } from "@/components/companies/company-detail";
export default async function CompanyPage({
  params,
}: {
  params: Promise<{ ticker: string }>;
}) {
  const { ticker } = await params;
  return <CompanyDetail ticker={ticker.toUpperCase()} />;
}

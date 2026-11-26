import { requireUser } from "@/lib/server-auth";
import { Dashboard } from "@/components/layout/dashboard";
export default async function DashboardPage() {
  const user = await requireUser();
  return <Dashboard name={user.name} />;
}

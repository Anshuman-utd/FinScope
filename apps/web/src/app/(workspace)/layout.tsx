import { requireUser } from "@/lib/server-auth";
import { AppShell } from "@/components/layout/app-shell";
export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await requireUser();
  return <AppShell user={user}>{children}</AppShell>;
}

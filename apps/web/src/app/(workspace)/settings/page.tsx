import { requireUser } from "@/lib/server-auth";
import { formatDate } from "@/lib/format";
import { ShieldCheck } from "lucide-react";
export default async function Settings() {
  const user = await requireUser();
  return (
    <>
      <div className="page-heading">
        <div>
          <span className="eyebrow">PERSONAL WORKSPACE</span>
          <h1>Account settings</h1>
          <p>Your account and session details.</p>
        </div>
      </div>
      <section className="panel settings-panel">
        <div className="panel-heading">
          <h2>Profile</h2>
          <span className="badge">Personal account</span>
        </div>
        <dl className="profile-details">
          <div>
            <dt>Full name</dt>
            <dd>{user.name}</dd>
          </div>
          <div>
            <dt>Email address</dt>
            <dd>{user.email}</dd>
          </div>
          <div>
            <dt>Member since</dt>
            <dd>{formatDate(user.created_at)}</dd>
          </div>
        </dl>
        <div className="info-strip">
          <ShieldCheck size={20} />
          <p>
            Your session is stored in an HttpOnly cookie and expires after a
            fixed lifetime. Use the sign-out control in the sidebar to revoke it
            on this device.
          </p>
        </div>
      </section>
    </>
  );
}

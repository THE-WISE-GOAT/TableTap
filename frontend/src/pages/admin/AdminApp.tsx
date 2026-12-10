import { StaffWorkspace } from "../staff/StaffWorkspace";

/**
 * The owner console is the staff workspace plus menu, team, settings and
 * analytics. Rendering the same shell keeps the floor screens identical in both
 * areas and avoids two divergent KDS implementations.
 */
export function AdminApp({ slug }: { slug?: string }) {
  return <StaffWorkspace mode="admin" slug={slug} />;
}

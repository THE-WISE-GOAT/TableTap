import { StaffWorkspace } from "./StaffWorkspace";

export function StaffApp({ slug }: { slug?: string }) {
  return <StaffWorkspace mode="staff" slug={slug} />;
}

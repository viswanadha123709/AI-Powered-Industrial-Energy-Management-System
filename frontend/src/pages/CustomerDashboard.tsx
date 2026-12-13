import { DashboardPlaceholder } from '../components/DashboardPlaceholder';

export function CustomerDashboard() {
  return (
    <DashboardPlaceholder
      accountTypeLabel="Customer"
      fallbackName="Customer"
      portalDescription="You are signed in to the IEMS Customer portal."
      stageNotice="This is the Customer placeholder page for the authentication stage. Energy monitoring, device management, bill estimation, and AI modules will be added in upcoming development stages."
    />
  );
}

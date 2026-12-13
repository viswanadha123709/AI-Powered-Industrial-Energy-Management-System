import { DashboardPlaceholder } from '../components/DashboardPlaceholder';

export function IndustryDashboard() {
  return (
    <DashboardPlaceholder
      accountTypeLabel="Industry"
      fallbackName="Industry Operator"
      portalDescription="You are signed in to the IEMS Industry portal."
      stageNotice="This is the Industry placeholder page for the authentication stage. Power generation, equipment monitoring, energy distribution, and AI modules will be added in upcoming development stages."
    />
  );
}

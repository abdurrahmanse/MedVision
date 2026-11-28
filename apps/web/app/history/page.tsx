import { History } from "lucide-react";
import { HistoryView } from "components/features/history/history-view";
import { PageTitle } from "components/ui/page-title";
import { getHistorySnapshot } from "lib/api/predictions-server";

// Prebuilt with data and refreshed in the background (must match HISTORY_REVALIDATE_SECONDS)
export const revalidate = 60;
// Gives a background refresh time to outlast a sleeping backend
export const maxDuration = 200;

export default async function HistoryPage() {
  const snapshot = await getHistorySnapshot();

  return (
    <div className="max-w-7xl mx-auto py-8 sm:py-12 w-full px-4 sm:px-0">
      <PageTitle 
        icon={<History className="w-6 h-6 sm:w-8 sm:h-8 lg:w-10 lg:h-10 text-white" />}
        iconBgColor="bg-purple-500"
        title="History."
      />

      <HistoryView snapshot={snapshot} />
    </div>
  );
}

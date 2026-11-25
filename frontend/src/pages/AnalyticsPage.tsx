
import type { NavigationItem } from "../config/navigation";

import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";

interface Props {
  page: NavigationItem;
}

export default function AnalyticsPage({ page }: Props) {
  const Icon = page.icon;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-4">
          <div className="rounded-xl bg-teal-400/10 p-4">
            <Icon size={26} className="text-teal-400" />
          </div>

          <div>
            <h1 className="text-2xl font-semibold text-white">
              {page.label}
            </h1>

            <p className="mt-1 text-sm text-slate-400">
              {page.description}
            </p>
          </div>
        </div>

        <StatusBadge
          status="neutral"
          label="Awaiting implementation"
        />
      </div>

      <section className="panel p-6">
        <EmptyState
          title={`${page.label} workspace`}
          description="This route is initialized. Its analytical components and backend data integration will be implemented during the corresponding workstream."
        />
      </section>
    </div>
  );
}

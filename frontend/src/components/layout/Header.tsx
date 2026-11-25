
import {
  Menu,
  RefreshCw,
  ChevronRight,
} from "lucide-react";

import { useLocation } from "react-router-dom";
import { navigationItems } from "../../config/navigation";
import { useSystemHealth } from "../../hooks/useSystemHealth";
import StatusBadge from "../ui/StatusBadge";

interface Props {
  onMenuClick: () => void;
}

export default function Header({ onMenuClick }: Props) {
  const location = useLocation();
  const health = useSystemHealth();

  const page = navigationItems.find(
    (item) => item.path === location.pathname
  );

  const connected =
    !health.isError && health.data?.status === "ok";

  return (
    <header className="sticky top-0 z-30 flex min-h-[72px] items-center justify-between gap-4 border-b border-slate-800 bg-[#080e19]/95 px-4 backdrop-blur-xl sm:px-7">
      <div className="flex min-w-0 items-center gap-3">
        <button
          aria-label="Open navigation"
          onClick={onMenuClick}
          className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 lg:hidden"
        >
          <Menu size={22} />
        </button>

        <div className="flex min-w-0 items-center gap-2 text-sm">
          <span className="hidden text-slate-500 sm:block">
            Workspace
          </span>

          <ChevronRight
            size={14}
            className="hidden text-slate-600 sm:block"
          />

          <span className="truncate font-medium text-slate-200">
            {page?.label || "Page not found"}
          </span>
        </div>
      </div>

      <div className="flex shrink-0 items-center gap-3">
        <StatusBadge
          status={
            health.isError
              ? "error"
              : connected
                ? "success"
                : "warning"
          }
          label={
            health.isError
              ? "API offline"
              : connected
                ? "API connected"
                : "Connecting"
          }
        />

        <button
          title="Refresh system status"
          aria-label="Refresh system status"
          disabled={health.isFetching}
          onClick={() => void health.refetch()}
          className="rounded-lg border border-slate-800 p-2.5 text-slate-400 hover:text-white disabled:opacity-50"
        >
          <RefreshCw
            size={16}
            className={health.isFetching ? "animate-spin" : ""}
          />
        </button>
      </div>
    </header>
  );
}

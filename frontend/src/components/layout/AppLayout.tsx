
import { useState } from "react";
import { Outlet } from "react-router-dom";

import Sidebar from "./Sidebar";
import Header from "./Header";
import GlobalFilters from "./GlobalFilters";

export default function AppLayout() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <div className="flex h-dvh overflow-hidden bg-[#080e19]">
      <Sidebar
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onToggle={() =>
          setCollapsed((previous) => !previous)
        }
        onClose={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          onMenuClick={() => setMobileOpen(true)}
        />

        <main className="flex-1 overflow-y-auto p-4 sm:p-7">
          <div className="mx-auto max-w-[1800px] space-y-6">
            <GlobalFilters />

            <Outlet />

            <footer className="border-t border-slate-800 py-5 text-xs text-slate-600">
              Celeris Automobili Industrial — Demand Forecasting
              & Planning Control Tower
            </footer>
          </div>
        </main>
      </div>
    </div>
  );
}


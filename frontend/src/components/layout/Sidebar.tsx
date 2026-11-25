
import {
  Activity,
  ChevronsLeft,
  ChevronsRight,
  X,
} from "lucide-react";

import { NavLink } from "react-router-dom";
import { navigation } from "../../config/navigation";

interface Props {
  collapsed: boolean;
  mobileOpen: boolean;
  onToggle: () => void;
  onClose: () => void;
}

export default function Sidebar({
  collapsed,
  mobileOpen,
  onToggle,
  onClose,
}: Props) {
  return (
    <>
      {mobileOpen && (
        <button
          aria-label="Close navigation"
          className="fixed inset-0 z-40 bg-black/60 lg:hidden"
          onClick={onClose}
        />
      )}

      <aside
        className={`
          fixed inset-y-0 left-0 z-50 flex w-[260px]
          shrink-0 flex-col border-r border-slate-800
          bg-[#0c1320] transition-all duration-200
          lg:static lg:translate-x-0
          ${mobileOpen ? "translate-x-0" : "-translate-x-full"}
          ${collapsed ? "lg:w-[76px]" : "lg:w-[260px]"}
        `}
      >
        <div className="flex h-[82px] items-center gap-3 border-b border-slate-800 px-5">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-teal-400/10 text-teal-400">
            <Activity size={23} />
          </div>

          <div className={collapsed ? "lg:hidden" : ""}>
            <h1 className="text-lg font-bold tracking-[0.14em] text-white">
              CELERIS
            </h1>

            <p className="text-[10px] tracking-wide text-slate-500">
              PLANNING CONTROL TOWER
            </p>
          </div>

          <button
            onClick={onClose}
            aria-label="Close sidebar"
            className="ml-auto text-slate-400 lg:hidden"
          >
            <X size={20} />
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto px-3 py-6">
          {navigation.map((group) => (
            <div key={group.title} className="mb-6">
              <p
                className={`mb-2 px-3 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-500 ${
                  collapsed ? "lg:hidden" : ""
                }`}
              >
                {group.title}
              </p>

              <div className="space-y-1">
                {group.items.map((item) => {
                  const Icon = item.icon;

                  return (
                    <NavLink
                      key={item.path}
                      to={item.path}
                      end={item.path === "/"}
                      title={item.label}
                      aria-label={item.label}
                      onClick={onClose}
                      className={({ isActive }) =>
                        `flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] transition-colors ${
                          isActive
                            ? "bg-teal-400/10 font-medium text-teal-300"
                            : "text-slate-400 hover:bg-slate-800/70 hover:text-white"
                        } ${
                          collapsed
                            ? "lg:justify-center"
                            : ""
                        }`
                      }
                    >
                      <Icon size={18} className="shrink-0" />

                      <span
                        className={
                          collapsed ? "lg:hidden" : ""
                        }
                      >
                        {item.label}
                      </span>
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-slate-800 p-3">
          <button
            onClick={onToggle}
            aria-label="Toggle sidebar"
            className="hidden w-full items-center justify-center gap-3 rounded-lg p-3 text-sm text-slate-400 hover:bg-slate-800 lg:flex"
          >
            {collapsed ? (
              <ChevronsRight size={19} />
            ) : (
              <>
                <ChevronsLeft size={19} />
                Collapse sidebar
              </>
            )}
          </button>
        </div>
      </aside>
    </>
  );
}

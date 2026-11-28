
import { lazy, Suspense } from "react";
import { Routes, Route } from "react-router-dom";
import { LoaderCircle } from "lucide-react";
import AppLayout from "./components/layout/AppLayout";

import { navigationItems } from "./config/navigation";

const ProcurementIntelligence = lazy(
  () => import("./pages/ProcurementIntelligence"),
);

const MacroScenarioLab = lazy(
  () => import("./pages/MacroScenarioLab"),
);

const ScenarioSimulation = lazy(
  () => import("./pages/ScenarioSimulation"),
);
const DemandExplorer = lazy(
  () => import("./pages/DemandExplorer"),
);

const ForecastIntelligence = lazy(
  () => import("./pages/ForecastIntelligence"),
);

const ExecutiveOverview = lazy(
  () => import("./pages/ExecutiveOverview")
);

const DataHealth = lazy(
  () => import("./pages/DataHealth")
);

const AnomalyMonitor = lazy(
  () => import("./pages/AnomalyMonitor")
);

const MacroDrivers = lazy(
  () => import("./pages/MacroDrivers")
);

const AnalyticsPage = lazy(
  () => import("./pages/AnalyticsPage")
);

const NotFound = lazy(
  () => import("./pages/NotFound")
);

const LifecycleIntelligence = lazy(
  () => import("./pages/LifecycleIntelligence"),
);

const StockoutIntelligence = lazy(
  () => import("./pages/StockoutIntelligence"),
);

const ExceptionIntelligence = lazy(
  () => import("./pages/ExceptionIntelligence"),
);

const DownloadCenter = lazy(() => import("./pages/DownloadCenter"));

const implemented = new Set([
  "/downloads",
  "/",
  "/data-health",
  "/anomalies",
  "/macro-drivers",
  "/forecast",
  "/demand",
  "/simulation",
  "/simulation/macro",
  "/procurement",
  "/lifecycle",
  "/stockouts",
  "/exceptions",
]);

function PageLoader() {

  return (
    <div className="flex min-h-[400px] flex-col items-center justify-center gap-4">

      <LoaderCircle
        size={28}
        className="animate-spin text-teal-400"
      />

      <p className="text-sm text-slate-400">
        Loading control tower...
      </p>

    </div>
  );
}

export default function App() {

  return (
    <Suspense fallback={<PageLoader />}>

      <Routes>

        <Route element={<AppLayout />}>

          <Route
            index
            element={<ExecutiveOverview />}
          />

          <Route
            path="/data-health"
            element={<DataHealth />}
          />

          <Route
            path="/anomalies"
            element={<AnomalyMonitor />}
          />

          <Route
            path="/macro-drivers"
            element={<MacroDrivers />}
          />

          <Route
            path="/forecast"
            element={<ForecastIntelligence />}
          />

          <Route
            path="/demand"
            element={<DemandExplorer />}
          />
          <Route
            path="/simulation"
            element={<ScenarioSimulation />}
          />
          <Route
            path="/simulation/macro"
            element={<MacroScenarioLab />}
          />
          <Route
            path="/procurement"
            element={<ProcurementIntelligence />}
          />
          <Route
            path="/lifecycle"
            element={<LifecycleIntelligence />}
          />

          <Route
            path="/stockouts"
            element={<StockoutIntelligence />}
          />

          <Route
            path="/exceptions"
            element={<ExceptionIntelligence />}
          />

          <Route path="/downloads" element={<DownloadCenter />} />

          {navigationItems
            .filter(
              item => !implemented.has(item.path)
            )
            .map(item => (

              <Route
                key={item.path}
                path={item.path}

                element={
                  <AnalyticsPage page={item} />
                }
              />

            ))}

          <Route
            path="*"
            element={<NotFound />}
          />

        </Route>
        
      </Routes>

    </Suspense>
  );
}

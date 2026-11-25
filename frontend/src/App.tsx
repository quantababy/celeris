import { Routes, Route } from "react-router-dom";

import AppLayout from "./components/layout/AppLayout";

import ExecutiveOverview from "./pages/ExecutiveOverview";
import DataHealth from "./pages/DataHealth";
import AnomalyMonitor from "./pages/AnomalyMonitor";
import AnalyticsPage from "./pages/AnalyticsPage";
import NotFound from "./pages/NotFound";

import { navigationItems } from "./config/navigation";

export default function App() {

  const implemented = new Set([
    "/",
    "/data-health",
    "/anomalies",
  ]);

  return (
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

        {navigationItems
          .filter(
            (item) =>
              !implemented.has(item.path)
          )
          .map((item) => (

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
  );
}
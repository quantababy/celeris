
import { Routes, Route } from "react-router-dom";

import AppLayout from "./components/layout/AppLayout";
import ExecutiveOverview from "./pages/ExecutiveOverview";
import AnalyticsPage from "./pages/AnalyticsPage";
import NotFound from "./pages/NotFound";

import { navigationItems } from "./config/navigation";

export default function App() {
  return (
    <Routes>
      <Route element={<AppLayout />}>
        <Route index element={<ExecutiveOverview />} />

        {navigationItems
          .filter((item) => item.path !== "/")
          .map((item) => (
            <Route
              key={item.path}
              path={item.path}
              element={<AnalyticsPage page={item} />}
            />
          ))}

        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}

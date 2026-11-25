
import {
  LayoutDashboard,
  ShieldCheck,
  ChartNoAxesCombined,
  ScanLine,
  PackageX,
  ChartLine,
  Grid3X3,
  GitBranch,
  SlidersHorizontal,
  PackageCheck,
  ListChecks,
  Download,
} from "lucide-react";

import type { LucideIcon } from "lucide-react";

export interface NavigationItem {
  label: string;
  path: string;
  icon: LucideIcon;
  description: string;
}

export interface NavigationGroup {
  title: string;
  items: NavigationItem[];
}

export const navigation: NavigationGroup[] = [
  {
    title: "Overview",
    items: [
      {
        label: "Executive Overview",
        path: "/",
        icon: LayoutDashboard,
        description:
          "Portfolio-wide demand, revenue and planning intelligence.",
      },
    ],
  },
  {
    title: "Data Intelligence",
    items: [
      {
        label: "Data Health",
        path: "/data-health",
        icon: ShieldCheck,
        description:
          "Data quality, validation and cleaning audit trail.",
      },
      {
        label: "Demand Explorer",
        path: "/demand",
        icon: ChartNoAxesCombined,
        description:
          "Demand patterns, seasonality and ordering cycles.",
      },
      {
        label: "Anomaly Monitor",
        path: "/anomalies",
        icon: ScanLine,
        description:
          "Detect and classify errors and real business events.",
      },
      {
        label: "Stockouts & Lost Sales",
        path: "/stockouts",
        icon: PackageX,
        description:
          "Observed shipments versus unconstrained demand.",
      },
    ],
  },
  {
    title: "Forecast Intelligence",
    items: [
      {
        label: "Forecast & Accuracy",
        path: "/forecast",
        icon: ChartLine,
        description:
          "Probabilistic forecasts and model evaluation.",
      },
      {
        label: "Macro Lead / Lag",
        path: "/macro-drivers",
        icon: Grid3X3,
        description:
          "Macroeconomic relationships and driver stability.",
      },
      {
        label: "Product Lifecycle",
        path: "/lifecycle",
        icon: GitBranch,
        description:
          "Product launches, replacements and end-of-life.",
      },
    ],
  },
  {
    title: "Planning & Decisions",
    items: [
      {
        label: "What-if Simulation",
        path: "/simulation",
        icon: SlidersHorizontal,
        description:
          "Evaluate alternative macroeconomic scenarios.",
      },
      {
        label: "Procurement Plan",
        path: "/procurement",
        icon: PackageCheck,
        description:
          "Demand-driven procurement and uncertainty buffers.",
      },
      {
        label: "Planner Exceptions",
        path: "/exceptions",
        icon: ListChecks,
        description:
          "Prioritized exceptions requiring planner attention.",
      },
    ],
  },
  {
    title: "Resources",
    items: [
      {
        label: "Data Downloads",
        path: "/downloads",
        icon: Download,
        description:
          "Export datasets, forecasts and submission files.",
      },
    ],
  },
];

export const navigationItems = navigation.flatMap(
  (group) => group.items
);


import { create } from "zustand";

export interface Filters {
  family: string[];
  sku: string[];
  region: string[];
  channel: string[];
  customer: string[];
  startDate: string;
  endDate: string;
}

interface FilterStore {
  filters: Filters;

  setFilter: <K extends keyof Filters>(
    key: K,
    value: Filters[K]
  ) => void;

  resetFilters: () => void;
}

const initialFilters: Filters = {
  family: [],
  sku: [],
  region: [],
  channel: [],
  customer: [],
  startDate: "",
  endDate: "",
};

export const useFilterStore = create<FilterStore>((set) => ({
  filters: { ...initialFilters },

  setFilter: (key, value) =>
    set((state) => ({
      filters: {
        ...state.filters,
        [key]: value,
        ...(key === "family" ? { sku: [] } : {}),
      },
    })),

  resetFilters: () =>
    set({
      filters: { ...initialFilters },
    }),
}));


import { useQuery } from "@tanstack/react-query";
import { systemService } from "../services/system.service";

export function useSystemHealth() {
  return useQuery({
    queryKey: ["system", "health"],

    queryFn: ({ signal }) =>
      systemService.getHealth(signal),

    refetchInterval: 15000,
    staleTime: 10000,
    retry: 1,
    refetchOnWindowFocus: true,
  });
}

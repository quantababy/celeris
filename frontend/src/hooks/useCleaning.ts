
import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  cleaningService,
} from "../services/cleaning.service";

export function useCleaningReport() {

  return useQuery({
    queryKey: ["cleaning", "report"],

    queryFn: ({ signal }) =>
      cleaningService.getReport(signal),

    retry: false,

    staleTime: 30000,
  });
}

export function useRunCleaning() {

  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: cleaningService.run,

    onSuccess: (data) => {

      queryClient.setQueryData(
        ["cleaning", "report"],
        data
      );

      void queryClient.invalidateQueries({
        queryKey: ["system", "health"],
      });
    },
  });
}

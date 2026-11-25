
import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  ingestionService,
} from "../services/ingestion.service";

export function useIngestionReport() {

  return useQuery({
    queryKey: ["ingestion", "report"],

    queryFn: ({ signal }) =>
      ingestionService.getReport(signal),

    retry: false,
    staleTime: 30000,
  });
}

export function useRunIngestion() {

  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: ingestionService.run,

    onSuccess: (data) => {

      queryClient.setQueryData(
        ["ingestion", "report"],
        data
      );

      void queryClient.invalidateQueries({
        queryKey: ["system", "health"],
      });
    },
  });
}

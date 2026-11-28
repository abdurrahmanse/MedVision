import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { getPredictionAnalysis, getPredictions, uploadPrediction } from "lib/api/predictions";
import { toast } from "sonner";
import type { PredictionResult } from "types";

export function usePredictions(snapshot?: PredictionResult[]) {
  return useQuery({
    queryKey: ['predictions'],
    queryFn: getPredictions,
    initialData: snapshot,
    // The server's copy may be old: show it at once, then fetch the latest
    initialDataUpdatedAt: 0,
  });
}

export function usePredictionAnalysis(id: string) {
  return useQuery({
    queryKey: ['predictions', id, 'analysis'],
    queryFn: () => getPredictionAnalysis(id),
    // The same image and model always give the same analysis
    staleTime: Infinity,
  });
}

export function usePredictMutation() {
  const queryClient = useQueryClient();
  
  return useMutation({
    mutationFn: (file: File) => uploadPrediction(file),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['predictions'] });
      toast.success("Prediction complete! Results are ready.");
    },
    onError: (error: any) => {
      toast.error(error.message || "Failed to run prediction.");
    }
  });
}

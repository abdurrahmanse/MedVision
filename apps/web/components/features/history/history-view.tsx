"use client"

import { usePredictions } from "hooks/use-predictions"
import { Loader2 } from "lucide-react"
import type { PredictionResult } from "types"
import { EmptyState, ErrorState, LoadingState } from "./history-states"
import { HistoryTable } from "./history-table"

export function HistoryView({ snapshot }: { snapshot?: PredictionResult[] }) {
  const { data: predictions, isPending, isFetching, isError, error, refetch } = usePredictions(snapshot)

  if (!predictions) {
    if (isPending) return <LoadingState />
    return <ErrorState message={error?.message ?? "Unable to load history."} />
  }

  return (
    <>
      {/* Saved records stay on screen while the latest ones are being fetched */}
      <div role="status" className="mb-3 flex min-h-6 items-center justify-end gap-2 text-sm font-bold text-gray-500 dark:text-gray-400">
        {isFetching ? (
          <>
            <Loader2 className="h-4 w-4 animate-spin" /> Checking for new records...
          </>
        ) : (
          isError && (
            <>
              Showing saved records. The latest could not be loaded.
              <button onClick={() => refetch()} className="underline">
                Try again
              </button>
            </>
          )
        )}
      </div>
      {predictions.length === 0 ? <EmptyState /> : <HistoryTable predictions={predictions} />}
    </>
  )
}

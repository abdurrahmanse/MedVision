import { z } from "zod"
import { API_BASE } from "../config"
import { PredictionResult, PredictionResultSchema } from "../schemas/prediction"

export const HISTORY_REVALIDATE_SECONDS = 60
// Long enough for a sleeping backend to wake up while the saved page keeps being served
const REFRESH_TIMEOUT_MS = 180_000
// Next.js aborts a page that takes over 60s to build, so give up well before that
const BUILD_TIMEOUT_MS = 20_000

/**
 * History for server rendering. Next.js keeps serving the last successful page while it
 * refreshes in the background, so visitors do not wait for the API.
 */
export async function getHistorySnapshot(): Promise<PredictionResult[] | undefined> {
  const isBuild = process.env.NEXT_PHASE === "phase-production-build"
  try {
    const res = await fetch(`${API_BASE}/api/v1/predictions`, {
      next: { revalidate: HISTORY_REVALIDATE_SECONDS },
      signal: AbortSignal.timeout(isBuild ? BUILD_TIMEOUT_MS : REFRESH_TIMEOUT_MS),
    })
    if (!res.ok) throw new Error(`Failed to load history (HTTP ${res.status})`)
    return z.array(PredictionResultSchema).parse(await res.json())
  } catch (error) {
    // A build must not depend on the API: the browser loads the data instead
    if (isBuild) return undefined
    // Throwing during a refresh keeps the last good page instead of replacing it with an empty one
    throw error
  }
}

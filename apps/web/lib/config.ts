const stripTrailingSlash = (url: string) => url.replace(/\/+$/, "")

/** API origin as seen by the browser (inlined at build time). */
export const API_BASE = stripTrailingSlash(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000")

/** Image URLs are loaded by the browser, so relative paths must use the public API origin. */
export function resolveImageUrl(imageUrl: string) {
  return imageUrl.startsWith("http") ? imageUrl : `${API_BASE}${imageUrl}`
}

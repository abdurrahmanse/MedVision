/**
 * Formats a timestamp in the viewer's locale and timezone. The server cannot know those,
 * so until hydration it uses a fixed format to keep both renders identical.
 */
export function formatDate(value: string, options: Intl.DateTimeFormatOptions, hydrated: boolean) {
  return new Date(value).toLocaleString(
    hydrated ? undefined : "en-US",
    hydrated ? options : { ...options, timeZone: "UTC" }
  )
}

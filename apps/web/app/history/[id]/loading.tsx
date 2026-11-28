export default function Loading() {
  return (
    <div role="status" aria-label="Loading prediction" className="mx-auto w-full max-w-7xl animate-pulse px-4 pt-24 pb-8 sm:px-0 sm:pt-28 sm:pb-12">
      <div className="mb-12 h-12 w-64 rounded-xl bg-gray-200 dark:bg-gray-800" />
      <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
        <div className="aspect-square rounded-[32px] bg-gray-200 dark:bg-gray-800" />
        <div className="h-96 rounded-[32px] bg-gray-200 dark:bg-gray-800" />
      </div>
    </div>
  )
}

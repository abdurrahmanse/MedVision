/* eslint-disable @next/next/no-img-element */
import type { PredictionAnalysis } from "lib/schemas/analysis"

/** Draws a 28x28 grid as SVG cells. */
function Grid({ rows, color }: { rows: number[][]; color: (value: number) => string }) {
  return (
    <svg viewBox="0 0 28 28" shapeRendering="crispEdges" className="absolute inset-0 h-full w-full">
      {rows.map((row, y) =>
        row.map((value, x) => <rect key={`${x}-${y}`} x={x} y={y} width={1.02} height={1.02} fill={color(value)} />)
      )}
    </svg>
  )
}

const gray = (value: number) => {
  const level = Math.round(value * 255)
  return `rgb(${level},${level},${level})`
}

// Red pushed the score toward Pneumonia, blue toward Normal. Weak influence stays transparent
const heat = (value: number) =>
  value >= 0 ? `rgba(239,68,68,${(value * 0.75).toFixed(3)})` : `rgba(37,99,235,${(-value * 0.75).toFixed(3)})`

function Panel({ title, caption, children }: { title: string; caption: string; children: React.ReactNode }) {
  return (
    <figure className="min-w-0">
      <div className="relative aspect-square w-full overflow-hidden rounded-2xl border-2 border-black bg-black dark:border-white">
        {children}
      </div>
      <figcaption className="mt-3">
        <span className="block font-bold text-gray-900 dark:text-white">{title}</span>
        <span className="text-sm text-gray-600 dark:text-gray-400">{caption}</span>
      </figcaption>
    </figure>
  )
}

export function InfluenceView({ analysis, imageUrl }: { analysis: PredictionAnalysis; imageUrl: string | null }) {
  const [width, height] = analysis.original_size
  // Stretched to a square on purpose: the model resizes the same way, so the heatmap lines up
  const original = imageUrl && <img src={imageUrl} alt="Uploaded X-ray" className="absolute inset-0 h-full w-full object-fill" />

  return (
    <div className="grid grid-cols-1 gap-6 sm:grid-cols-3">
      <Panel title="1. Your image" caption={`${width} x ${height} pixels, shown stretched to a square`}>
        {original}
      </Panel>
      <Panel title="2. What the model sees" caption="28 x 28 grayscale. Fine detail is lost at this size">
        <Grid rows={analysis.input_pixels} color={gray} />
      </Panel>
      <Panel title="3. Influence map" caption="Red pushed toward Pneumonia, blue toward Normal">
        {original}
        <Grid rows={analysis.influence_map} color={heat} />
      </Panel>
    </div>
  )
}

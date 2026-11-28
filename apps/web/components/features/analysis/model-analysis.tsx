"use client"

import { usePredictionAnalysis } from "hooks/use-predictions"
import { AlertTriangle, CheckCircle2, Loader2 } from "lucide-react"
import type { PredictionAnalysis } from "lib/schemas/analysis"
import { InfluenceView } from "./influence-view"

const percent = (value: number, digits = 1) => `${(value * 100).toFixed(digits)}%`

const LAYER_PURPOSE: Record<string, string> = {
  Conv2d: "Scans the image with small learned filters",
  ReLU: "Keeps positive signals and zeroes the rest",
  MaxPool2d: "Halves the size, keeping the strongest signals",
  Flatten: "Turns the feature maps into one list of numbers",
  Linear: "Combines the numbers using learned weights",
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="rounded-[24px] border border-gray-200 bg-white/70 p-5 shadow-sm backdrop-blur-xl sm:p-8 dark:border-gray-800 dark:bg-gray-900/70">
      <h2 className="mb-4 text-xl font-black tracking-tight text-gray-900 sm:text-2xl dark:text-white">{title}</h2>
      <div className="space-y-4 text-sm leading-relaxed font-medium text-gray-700 sm:text-base dark:text-gray-300">
        {children}
      </div>
    </section>
  )
}

function ProbabilityBar({ label, value, color }: { label: string; value: number; color: string }) {
  return (
    <div>
      <div className="mb-1 flex justify-between font-bold">
        <span>{label}</span>
        <span>{percent(value, 2)}</span>
      </div>
      <div className="h-3 overflow-hidden rounded-full bg-gray-200 dark:bg-gray-800">
        <div className={`h-full rounded-full ${color}`} style={{ width: percent(value, 2) }} />
      </div>
    </div>
  )
}

function WhyThisResult({ analysis }: { analysis: PredictionAnalysis }) {
  const isPneumonia = analysis.predicted_class === "Pneumonia"
  const supporting = analysis.regions
    .filter((region) => region.supports_result)
    .sort((a, b) => b.support_share - a.support_share)
    .slice(0, 3)
  const opposing = analysis.regions.filter((region) => !region.supports_result && region.influence !== 0)

  return (
    <Section title={`Why the model answered "${analysis.predicted_class}"`}>
      <p>
        The model produces one score, which becomes a pneumonia probability of{" "}
        <strong>{percent(analysis.pneumonia_probability, 2)}</strong>. At {percent(analysis.decision_threshold, 0)} or
        above the answer is Pneumonia, and below it the answer is Normal. This image is{" "}
        <strong>{isPneumonia ? "at or above" : "below"}</strong> that line.
      </p>
      <ProbabilityBar label="Pneumonia" value={analysis.pneumonia_probability} color="bg-orange-500" />
      <ProbabilityBar label="Normal" value={analysis.normal_probability} color="bg-green-500" />
      <p className="text-sm">
        Raw score (logit): <strong>{analysis.logit}</strong>. Above 0 leans toward Pneumonia and below 0 toward Normal.
        The further from 0, the stronger the lean.
      </p>

      <h3 className="pt-2 font-black text-gray-900 dark:text-white">Image areas that supported this answer</h3>
      {supporting.length > 0 ? (
        <ol className="space-y-3">
          {supporting.map((region) => (
            <li key={region.name}>
              <ProbabilityBar label={`${region.name} area`} value={region.support_share} color="bg-blue-600" />
            </li>
          ))}
        </ol>
      ) : (
        <p>No single area clearly supported the answer when hidden on its own.</p>
      )}
      <p className="text-sm">
        Each percentage is that area&apos;s share of all the supporting influence.
        {opposing.length > 0 && ` Areas pointing the other way: ${opposing.map((r) => r.name.toLowerCase()).join(", ")}.`}{" "}
        &quot;Left&quot; and &quot;right&quot; refer to the picture as displayed. On a frontal chest X-ray, the left side of
        the picture is usually the patient&apos;s right.
      </p>
    </Section>
  )
}

function Reliability({ analysis }: { analysis: PredictionAnalysis }) {
  const { evaluation } = analysis

  return (
    <Section title="How far can you trust it?">
      <p className="flex items-start gap-2">
        {analysis.matches_saved_result ? (
          <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-green-600" />
        ) : (
          <AlertTriangle className="mt-0.5 h-5 w-5 shrink-0 text-orange-500" />
        )}
        {analysis.matches_saved_result
          ? "System check passed: re-running your stored image gave the same class and confidence that were saved."
          : "System check: re-running the stored image did not reproduce the saved result. The model may have changed since it was saved."}
      </p>

      {evaluation ? (
        <>
          <p>
            Measured on {evaluation.samples} labelled images ({evaluation.dataset}) with this model version:
          </p>
          <dl className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            {[
              {
                label: "Correct overall",
                value: (evaluation.true_positive + evaluation.true_negative) / evaluation.samples,
                note: `${evaluation.true_positive + evaluation.true_negative} of ${evaluation.samples}`,
              },
              {
                label: "Pneumonia detected",
                value: evaluation.true_positive / (evaluation.true_positive + evaluation.false_negative),
                note: `${evaluation.false_negative} cases missed`,
              },
              {
                label: "Normal recognised",
                value: evaluation.true_negative / (evaluation.true_negative + evaluation.false_positive),
                note: `${evaluation.false_positive} false alarms`,
              },
            ].map((metric) => (
              <div key={metric.label} className="rounded-2xl bg-gray-100 p-4 dark:bg-gray-800">
                <dt className="text-sm font-bold text-gray-500 dark:text-gray-400">{metric.label}</dt>
                <dd className="text-3xl font-black text-gray-900 dark:text-white">{percent(metric.value)}</dd>
                <dd className="text-sm">{metric.note}</dd>
              </div>
            ))}
          </dl>
          <p>
            <strong>A high confidence is not a guarantee.</strong> Among the {evaluation.high_confidence_samples} test
            images where the model was at least {percent(evaluation.high_confidence_threshold, 0)} confident, it was
            correct {percent(evaluation.high_confidence_accuracy)} of the time.
          </p>
          <p>
            These figures come from small X-ray images similar to the training data. Results on other kinds of images
            can be much worse.
          </p>
        </>
      ) : (
        <p>No measured test results are available for this model version.</p>
      )}
    </Section>
  )
}

function HowItWorks({ analysis }: { analysis: PredictionAnalysis }) {
  return (
    <Section title="How the model processed your image">
      <p>
        Your {analysis.original_size.join(" x ")} image was converted to grayscale, resized to{" "}
        {analysis.input_size.join(" x ")}, and scaled to values between -1 and 1. Average brightness of the model input
        is {percent(analysis.input_brightness)} and its contrast (standard deviation) is{" "}
        {percent(analysis.input_contrast)}. It then passed through these layers of {analysis.model_name}{" "}
        {analysis.model_version}:
      </p>
      <div className="overflow-x-auto">
        <table className="min-w-full text-left text-sm">
          <thead>
            <tr className="border-b-2 border-gray-300 dark:border-gray-700">
              <th className="py-2 pr-4">Layer</th>
              <th className="py-2 pr-4">What it does</th>
              <th className="py-2 pr-4">Output shape</th>
              <th className="py-2">Weights</th>
            </tr>
          </thead>
          <tbody>
            {analysis.layers.map((layer, index) => (
              <tr key={index} className="border-b border-gray-200 dark:border-gray-800">
                <td className="py-2 pr-4 font-bold whitespace-nowrap">{layer.name}</td>
                <td className="py-2 pr-4">{LAYER_PURPOSE[layer.name] ?? "Model layer"}</td>
                <td className="py-2 pr-4 whitespace-nowrap">{layer.output_shape.join(" x ")}</td>
                <td className="py-2">{layer.parameters.toLocaleString("en-US")}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p>Total learned weights: {analysis.total_parameters.toLocaleString("en-US")}.</p>
    </Section>
  )
}

interface ModelAnalysisProps {
  predictionId: string
  imageUrl: string | null
}

export function ModelAnalysis({ predictionId, imageUrl }: ModelAnalysisProps) {
  const { data: analysis, isPending, isError, error, refetch } = usePredictionAnalysis(predictionId)

  if (isPending) {
    return (
      <p role="status" className="mt-10 flex items-center justify-center gap-3 font-bold text-gray-600 dark:text-gray-400">
        <Loader2 className="h-5 w-5 animate-spin" /> Analyzing how the model reached this result...
      </p>
    )
  }

  if (isError) {
    return (
      <div role="alert" className="mt-10 rounded-2xl border-2 border-black bg-red-100 p-6 text-center font-bold text-red-900 dark:border-white dark:bg-red-900/30 dark:text-red-100">
        <p>Detailed analysis is not available: {error.message}</p>
        <button onClick={() => refetch()} className="mt-3 rounded-lg border-2 border-current px-4 py-2">
          Try again
        </button>
      </div>
    )
  }

  return (
    <div className="mt-10 space-y-8">
      <Section title="Where the model looked">
        <InfluenceView analysis={analysis} imageUrl={imageUrl} />
        <p>
          The influence map is made by hiding one small square of the image at a time and measuring how much the score
          changes. Stronger color means hiding that area changed the score more.
        </p>
      </Section>

      <WhyThisResult analysis={analysis} />

      <Section title="What this explanation cannot tell you">
        <p>
          This model was never taught medical findings such as opacity, consolidation or fluid. It only learned which
          pixel patterns went with each label. A highlighted area shows what moved the score,{" "}
          <strong>not where disease is</strong>. It may even be an image border, a text marker or noise. Only a qualified
          clinician can explain why an X-ray is normal or shows pneumonia.
        </p>
      </Section>

      <Reliability analysis={analysis} />
      <HowItWorks analysis={analysis} />
    </div>
  )
}

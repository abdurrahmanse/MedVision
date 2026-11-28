import { z } from "zod"

const grid = z.array(z.array(z.number()))

export const PredictionAnalysisSchema = z.object({
  predicted_class: z.enum(["Normal", "Pneumonia"]),
  model_version: z.string(),
  model_name: z.string(),
  pneumonia_probability: z.number(),
  normal_probability: z.number(),
  logit: z.number(),
  decision_threshold: z.number(),
  original_size: z.tuple([z.number(), z.number()]),
  input_size: z.tuple([z.number(), z.number()]),
  input_brightness: z.number(),
  input_contrast: z.number(),
  input_pixels: grid,
  influence_map: grid,
  regions: z.array(
    z.object({
      name: z.string(),
      influence: z.number(),
      supports_result: z.boolean(),
      support_share: z.number(),
    })
  ),
  layers: z.array(z.object({ name: z.string(), output_shape: z.array(z.number()), parameters: z.number() })),
  total_parameters: z.number(),
  evaluation: z
    .object({
      dataset: z.string(),
      samples: z.number(),
      true_positive: z.number(),
      true_negative: z.number(),
      false_positive: z.number(),
      false_negative: z.number(),
      high_confidence_threshold: z.number(),
      high_confidence_samples: z.number(),
      high_confidence_accuracy: z.number(),
    })
    .nullable(),
  matches_saved_result: z.boolean(),
})

export type PredictionAnalysis = z.infer<typeof PredictionAnalysisSchema>

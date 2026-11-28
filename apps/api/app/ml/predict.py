import os
import json
import torch
import torch.nn as nn
from PIL import Image

# One thread avoids CPU contention on small shared-CPU instances; the model is tiny
torch.set_num_threads(1)


class TinyCNN(nn.Module):
    def __init__(self):
        super(TinyCNN, self).__init__()
        self.features = nn.Sequential(
            nn.Conv2d(1, 8, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2),
            nn.Conv2d(8, 16, kernel_size=3, padding=1),
            nn.ReLU(),
            nn.MaxPool2d(2, 2)
        )
        self.classifier = nn.Sequential(
            nn.Flatten(),
            nn.Linear(16 * 7 * 7, 32),
            nn.ReLU(),
            nn.Linear(32, 1)
        )
    def forward(self, x):
        x = self.features(x)
        return self.classifier(x)

DECISION_THRESHOLD = 0.5
INPUT_SIZE = 28
# Occlusion sensitivity: slide a patch over the input and measure how the score changes
OCCLUSION_PATCH = 7
OCCLUSION_STRIDE = 3
REGION_BOUNDS = (0, 9, 19, INPUT_SIZE)
REGION_ROWS = ("Upper", "Middle", "Lower")
REGION_COLUMNS = ("left", "center", "right")


class PneumoniaPredictor:
    def __init__(self, models_dir: str):
        self.models_dir = models_dir
        self.model = None
        self.model_config = None
        self.class_mapping = None
        self.load_model()

    def load_model(self):
        # Load configs
        with open(os.path.join(self.models_dir, 'model_config.json'), 'r') as f:
            self.model_config = json.load(f)
        with open(os.path.join(self.models_dir, 'class_mapping.json'), 'r') as f:
            self.class_mapping = json.load(f)

        # Measured test-set results, shown only if they belong to the loaded model version
        self.evaluation = None
        evaluation_path = os.path.join(self.models_dir, 'evaluation.json')
        if os.path.exists(evaluation_path):
            with open(evaluation_path, 'r') as f:
                evaluation = json.load(f)
            if evaluation.get("model_version") == self.model_config.get("version"):
                self.evaluation = evaluation

        # Initialize and load weights
        self.model = TinyCNN()
        weights_path = os.path.join(self.models_dir, self.model_config['pytorch_checkpoint'])
        self.model.load_state_dict(torch.load(weights_path, map_location="cpu", weights_only=True))
        self.model.eval()

    def preprocess(self, image: Image.Image):
        # Ensure grayscale and 28x28, then scale to [0, 1] and normalize (mean=0.5, std=0.5)
        image = image.convert('L').resize((28, 28))
        pixels = torch.frombuffer(bytearray(image.tobytes()), dtype=torch.uint8)
        tensor = pixels.reshape(1, 28, 28).float() / 255.0
        return ((tensor - 0.5) / 0.5).unsqueeze(0)  # Add batch dimension (1, 1, 28, 28)

    def predict(self, image: Image.Image) -> dict:
        if self.model is None:
            raise RuntimeError("Model not loaded. Call load_model() first.")

        tensor = self.preprocess(image)

        with torch.inference_mode():
            output = self.model(tensor)
            prob = torch.sigmoid(output).item()

        predicted_idx = 1 if prob >= 0.5 else 0
        confidence = prob if predicted_idx == 1 else (1 - prob)

        return {
            "predicted_class": self.class_mapping[str(predicted_idx)],
            "confidence": round(confidence, 4),
            "model_version": self.model_config['version']
        }

    def analyze(self, image: Image.Image) -> dict:
        """
        Explain one prediction using values computed from the model itself.
        It shows which areas moved the score. It does not identify medical findings.
        """
        tensor = self.preprocess(image)

        starts = range(0, INPUT_SIZE - OCCLUSION_PATCH + 1, OCCLUSION_STRIDE)
        windows = [(top, left) for top in starts for left in starts]
        # Hide one window per copy by filling it with the image's average value
        occluded = tensor.repeat(len(windows), 1, 1, 1)
        for index, (top, left) in enumerate(windows):
            occluded[index, :, top:top + OCCLUSION_PATCH, left:left + OCCLUSION_PATCH] = tensor.mean()

        layers = []
        with torch.inference_mode():
            output = tensor
            for module in [*self.model.features, *self.model.classifier]:
                output = module(output)
                layers.append({
                    "name": type(module).__name__,
                    "output_shape": list(output.shape[1:]),
                    "parameters": sum(p.numel() for p in module.parameters()),
                })
            # The raw score (logit) is used because the probability flattens out near 0% and 100%
            logit = output.item()
            occluded_logits = self.model(occluded).flatten()

        probability = torch.sigmoid(torch.tensor(logit)).item()
        predicted_idx = 1 if probability >= DECISION_THRESHOLD else 0

        total = torch.zeros(INPUT_SIZE, INPUT_SIZE)
        count = torch.zeros(INPUT_SIZE, INPUT_SIZE)
        for (top, left), occluded_logit in zip(windows, occluded_logits.tolist()):
            area = (slice(top, top + OCCLUSION_PATCH), slice(left, left + OCCLUSION_PATCH))
            # Positive: hiding the area lowered the score, so the area pushed toward "Pneumonia"
            total[area] += logit - occluded_logit
            count[area] += 1
        influence = total / count.clamp(min=1)
        strongest = influence.abs().max().item()

        direction = 1 if predicted_idx == 1 else -1
        regions = []
        for row, row_name in enumerate(REGION_ROWS):
            for column, column_name in enumerate(REGION_COLUMNS):
                area = influence[
                    REGION_BOUNDS[row]:REGION_BOUNDS[row + 1],
                    REGION_BOUNDS[column]:REGION_BOUNDS[column + 1],
                ]
                regions.append({"name": f"{row_name} {column_name}", "influence": area.mean().item()})
        support = sum(max(r["influence"] * direction, 0) for r in regions)
        for region in regions:
            value = region["influence"] * direction
            region["supports_result"] = value > 0
            region["support_share"] = round(max(value, 0) / support, 4) if support else 0.0
            region["influence"] = round(region["influence"], 4)

        pixels = (tensor[0, 0] * 0.5 + 0.5).clamp(0, 1)
        normalized_influence = influence / strongest if strongest else influence

        return {
            "predicted_class": self.class_mapping[str(predicted_idx)],
            "model_version": self.model_config["version"],
            "model_name": self.model_config.get("model_name", "tiny-cnn"),
            "pneumonia_probability": round(probability, 6),
            "normal_probability": round(1 - probability, 6),
            "logit": round(logit, 4),
            "decision_threshold": DECISION_THRESHOLD,
            "original_size": list(image.size),
            "input_size": [INPUT_SIZE, INPUT_SIZE],
            "input_brightness": round(pixels.mean().item(), 4),
            "input_contrast": round(pixels.std().item(), 4),
            "input_pixels": [[round(v, 3) for v in row] for row in pixels.tolist()],
            "influence_map": [[round(v, 3) for v in row] for row in normalized_influence.tolist()],
            "regions": regions,
            "layers": layers,
            "total_parameters": sum(p.numel() for p in self.model.parameters()),
            "evaluation": self.evaluation,
        }

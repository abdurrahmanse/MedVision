# MedVision

Full-stack chest X-ray classification (Normal or Pneumonia) with a PyTorch CNN, a FastAPI backend and a Next.js frontend.

**[Live demo](https://med-vision-web-opal.vercel.app)**

> **Educational use only.** MedVision is not a medical device. Do not use it for diagnosis, and do not upload images that identify a patient.

## Features

- Drag-and-drop upload of JPEG or PNG X-rays (up to 5MB)
- Prediction history with search, filtering and sorting
- Per-prediction analysis: class probabilities, influence map, model input, layer-by-layer pipeline and a reproducibility check

The influence map shows which image areas changed the model's score. It does not locate disease or identify clinical findings.

## Tech stack

| Layer | Technology |
| --- | --- |
| Web | Next.js 16, React 19, TypeScript, Tailwind CSS, TanStack Query |
| API | FastAPI, SQLAlchemy, Alembic |
| Model | PyTorch (TinyCNN, 28x28 grayscale input) |
| Data | PostgreSQL (Neon), Redis (Upstash, optional), Cloudflare R2 |
| Hosting | Vercel (web), Render (API) |

## Project structure

```text
apps/web     Next.js frontend
apps/api     FastAPI backend and model inference
apps/docs    Documentation site
ml           Training pipeline and dataset
packages     Shared configuration and UI
```

## Getting started

**Requirements:** Node.js 20+, pnpm, [uv](https://docs.astral.sh/uv/), and a PostgreSQL database such as [Neon](https://neon.com).

Create `.env` in the repository root:

```bash
DATABASE_URL=postgresql+asyncpg://<user>:<password>@<host>/<database>
```

Then run:

```bash
pnpm install
(cd apps/api && PYTHONPATH=. uv run alembic upgrade head)
pnpm dev
```

| Service | URL |
| --- | --- |
| Web | <http://localhost:3000> |
| Docs | <http://localhost:3001> |
| API (interactive reference at `/docs`) | <http://localhost:8000> |

> Sharing the production database for local development means local uploads and migrations change live data. A [Neon branch](https://neon.com/docs/introduction/branching) avoids this.

If history fails to load, open `http://localhost:8000/api/v1/health` and confirm that `database` is `connected`.

## API

Base path: `/api/v1`

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | API and database status |
| `GET` | `/model` | Loaded model configuration |
| `POST` | `/predictions` | Upload an image and classify it (5 requests per minute) |
| `GET` | `/predictions` | 500 most recent predictions |
| `GET` | `/predictions/{id}` | A single prediction |
| `GET` | `/predictions/{id}/analysis` | How the model reached the result |

## Model performance

Model v1.0.0 on the [PneumoniaMNIST](https://medmnist.com/) test split (624 images):

| Accuracy | Sensitivity | Specificity |
| --- | --- | --- |
| 84.5% | 78.7% | 94.0% |

The model misses about one in five pneumonia cases, and high confidence does not guarantee a correct result. `ml/pipeline.py` is a pipeline demonstration that trains on a single batch, so it does not reproduce these weights. Update `evaluation.json` whenever the weights change. See the [dataset card](ml/DATASET.md) and [limitations](LIMITATIONS.md).

## Testing

```bash
# API
cd apps/api && PYTHONPATH=. uv run pytest

# Web
cd apps/web && pnpm exec vitest run && pnpm lint && pnpm build
```

## Deployment

- **API:** Render builds the service from [apps/api/Dockerfile](apps/api/Dockerfile) using [render.yaml](render.yaml). Migrations run on startup. Set the database, Redis and `CLOUDFLARE_R2_*` variables. Without R2, uploads are lost when the server restarts.
- **Web:** Vercel. Set `NEXT_PUBLIC_API_URL` to the API URL.

The history page is prebuilt with data and refreshed in the background, so saved records appear even while the API is asleep. Uploading and analysis still need a running API.

Render's free plan sleeps when idle, so the first of those requests can be slow. The [keep-alive workflow](.github/workflows/keep-alive.yml) is best effort because GitHub may delay or disable scheduled runs. For reliable response times, point an external uptime monitor at `/api/v1/model` every 5 to 10 minutes, or use an always-on plan. That endpoint does not query the database, so Neon can still suspend.

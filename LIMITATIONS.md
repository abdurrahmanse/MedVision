# MedVision Final Limitations Report:

## Architectural Limitations
1. **SQLite / In-Memory Defaults**: The API testing uses `aiosqlite` for simplicity, but production relies on PostgreSQL. In highly concurrent scenarios, Redis caching alleviates load, but proper read replicas are missing.
2. **Tiny Dataset**: The model is trained on a synthetic subset of 100 images per class for educational speed. It is extremely underfit and incapable of real diagnosis.
3. **No Auth**: The system currently lacks user authentication and RBAC.

## Security Limitations
1. **Rate Limiting**: IP-based rate limiting is easily spoofable or problematic for users behind corporate NATs.

## Technical Debt
1. **Single Instance Hosting**: The API runs as one instance on a free hosting plan, which sleeps when idle. Production use would need an always-on, scalable deployment.

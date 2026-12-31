# `webapp/` — AERO-LINK GCS (Ground Control Station)

Mobile-first landscape & desktop Ground Control Station Web App for the **ESP32-S3 Ultra-Long-Range 6CH FPV Drone System**.

See full usage, transport setup, and QA verification evidence in [`../docs/WEBAPP_GUIDE.md`](../docs/WEBAPP_GUIDE.md) and wire protocol specification in [`../protocol/PROTOCOL_SPEC.md`](../protocol/PROTOCOL_SPEC.md).

## Scripts
- `npm run dev` — Start Vite dev server (`0.0.0.0:5173`)
- `npm run typecheck` — Strict TypeScript check (`tsc -b --noEmit`)
- `npm run lint` — `oxlint` static analysis
- `npm test` — Run all Vitest unit, protocol golden vector, transport, physics, and UI integration tests
- `npm run build` — Type-check and build production bundle (`dist/`)

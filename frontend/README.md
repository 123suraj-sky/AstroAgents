# Research workspace development

With Node.js 24 and the [native API](../backend/README.md) running, open a
second terminal at the repository root.

```sh
cd frontend
npm ci
npm run dev
```

Open the URL printed by Vite. The dev and preview servers proxy HTTP and
WebSockets under /api to http://127.0.0.1:8000. To change this address set
`ASTROAGENTS_API_PROXY` in the shell before starting Vite. The
[Compose demo](../README.md) uses Nginx and its internal API service instead.

Use `npm run lint` and `npm run build` before submission. The build runs
TypeScript checks and writes the Vite bundle to dist/. Use
`npm run preview` for a local check of the built workspace.

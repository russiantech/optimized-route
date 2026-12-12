/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Base URL of the Django API, e.g. https://fuelroute-api.vercel.app */
  readonly VITE_API_URL?: string;
}

interface ImportMeta {
  readonly env: ImportMetaEnv;
}

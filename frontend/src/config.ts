/**
 * Frontend configuration (Vite env variables, see .env.example).
 *
 * VITE_API_BASE_URL empty (default): requests go to the same origin and the Vite dev server
 * proxies /api and /health to the backend (VITE_BACKEND_URL in vite.config.ts), so no CORS
 * is needed. Set it to e.g. http://127.0.0.1:8000 to call the backend directly; the backend's
 * cors_origins must then include the frontend origin.
 */
export function apiBaseUrl(): string {
  const v = import.meta.env.VITE_API_BASE_URL
  return typeof v === 'string' ? v.replace(/\/+$/, '') : ''
}

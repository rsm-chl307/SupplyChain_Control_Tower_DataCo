/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

// Local development: the API runs on :8000 and is proxied, so the session cookie is same-origin.
// SpecGuard has its own service (material-supply-assurance: scripts/run_spec_web.sh, :8770).
export default defineConfig({
  plugins: [react()],
  // IPv4 on purpose: "localhost" can mean only ::1 in a container, which port forwarding may not reach.
  server: { host: '127.0.0.1', port: 5173,
    headers: { 'Referrer-Policy': 'no-referrer-when-downgrade' }, // Google's sign-in button on http://localhost
    proxy: { '/api/spec': process.env.SPECGUARD_ORIGIN ?? 'http://127.0.0.1:8770', '/api': 'http://127.0.0.1:8000' } },
  test: { environment: 'jsdom', setupFiles: ['./src/test/setup.tsx'], globals: false, testTimeout: 30_000 },
})

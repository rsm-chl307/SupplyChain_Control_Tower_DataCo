// Cloudflare Pages Function: every /api/* request goes to the Cloud Run API (logic and tests in src/proxy).
export { onRequest } from '../../src/proxy/apiProxy'

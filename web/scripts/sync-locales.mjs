// Copy the Streamlit locale files (read-only source) into src/locales/generated/.
// docs/web_app/SCOPE.md §4: dashboard/locales is never written by the web build.
import { mkdirSync, readFileSync, writeFileSync } from 'node:fs'
import { dirname, resolve } from 'node:path'
import { fileURLToPath } from 'node:url'

const here = dirname(fileURLToPath(import.meta.url))
const source = resolve(here, '../../dashboard/locales')
const target = resolve(here, '../src/locales/generated')
mkdirSync(target, { recursive: true })
for (const locale of ['zh-TW', 'en']) {
  const data = JSON.parse(readFileSync(resolve(source, `${locale}.json`), 'utf8'))
  writeFileSync(resolve(target, `${locale}.json`), JSON.stringify(data))
}
console.log(`locales synced from ${source}`)

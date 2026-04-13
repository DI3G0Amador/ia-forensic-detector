import React from 'react'
import fs from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { MemoryRouter } from 'react-router-dom'
import { renderToString } from 'react-dom/server'
import { HomePage } from '../src/pages/home'

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)

async function prerenderHome() {
  const distIndexPath = path.resolve(__dirname, '../dist/index.html')
  const originalHtml = await fs.readFile(distIndexPath, 'utf-8')

  const prerenderedHome = renderToString(
    <MemoryRouter initialEntries={['/']}>
      <HomePage initialLanguage="pt" />
    </MemoryRouter>,
  )

  const updatedHtml = originalHtml.replace(
    '<div id="root"></div>',
    `<div id="root">${prerenderedHome}</div>`,
  )

  await fs.writeFile(distIndexPath, updatedHtml, 'utf-8')
  console.log('Prerendered home into dist/index.html')
}

prerenderHome().catch((error) => {
  console.error('Failed to prerender home:', error)
  process.exit(1)
})

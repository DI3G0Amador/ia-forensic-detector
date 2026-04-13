import { MemoryRouter } from 'react-router-dom'
import { renderToString } from 'react-dom/server'
import { HomePage } from './pages/home'

export async function prerender() {
  const language = 'pt' as const

  const html = renderToString(
    <MemoryRouter initialEntries={['/']}>
      <HomePage initialLanguage={language} />
    </MemoryRouter>,
  )

  return {
    html,
  }
}

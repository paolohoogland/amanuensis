import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import { createHttpApi } from './api/client'
import App from './App'
import { createLoadPlayer } from './mixer/loadPlayer'
import { restoreTheme } from './theme'

restoreTheme()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App api={createHttpApi()} loadPlayer={createLoadPlayer()} />
  </StrictMode>,
)

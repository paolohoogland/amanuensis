import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import { createHttpApi } from './api'
import { createLoadPlayer } from './mixer/loadPlayer'
import { restoreTheme } from './theme'

restoreTheme()

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App api={createHttpApi()} loadPlayer={createLoadPlayer()} />
  </StrictMode>,
)

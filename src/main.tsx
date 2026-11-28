import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import './index.css'
import App from './App'
import { defineCustomElements } from '@ionic/pwa-elements/loader'

// Enable Capacitor Camera PWA elements for web / desktop fallbacks
defineCustomElements(window);

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <App />
  </StrictMode>,
)

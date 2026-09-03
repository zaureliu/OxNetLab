import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import { App } from './App'
import { RuntimeProvider } from './context/RuntimeContext'
import { TelemetryProvider } from './context/TelemetryContext'
import { WsProvider } from './hooks/useWebSocket'
import './styles.css'

ReactDOM.createRoot(document.getElementById('root') as HTMLElement).render(
  <React.StrictMode>
    <BrowserRouter>
      <RuntimeProvider>
        <WsProvider>
          <TelemetryProvider>
            <App />
          </TelemetryProvider>
        </WsProvider>
      </RuntimeProvider>
    </BrowserRouter>
  </React.StrictMode>,
)

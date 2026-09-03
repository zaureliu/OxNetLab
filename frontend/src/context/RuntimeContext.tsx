import { createContext, useContext, useEffect, useState, type ReactNode } from 'react'
import { api } from '../api/client'
import type { RuntimeInfo } from '../types/api'

const DEFAULT_RUNTIME: RuntimeInfo = {
  app: 'OxNetLab',
  version: '?',
  monitor_mode: false,
  readonly: false,
  frozen: false,
  bind_host: '127.0.0.1',
  bind_port: 8000,
}

const RuntimeContext = createContext<RuntimeInfo>(DEFAULT_RUNTIME)

export function RuntimeProvider({ children }: { children: ReactNode }) {
  const [runtime, setRuntime] = useState<RuntimeInfo>(DEFAULT_RUNTIME)

  useEffect(() => {
    void api
      .getRuntime()
      .then(setRuntime)
      .catch(() => undefined)
  }, [])

  return <RuntimeContext.Provider value={runtime}>{children}</RuntimeContext.Provider>
}

export function useRuntime(): RuntimeInfo {
  return useContext(RuntimeContext)
}

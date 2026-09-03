import { useCallback, useEffect, useState } from 'react'

interface PyWebviewBridge {
  pywebview?: { api?: { toggle_fullscreen?: () => Promise<unknown> } }
}

export function useFullscreen() {
  const [active, setActive] = useState(() => Boolean(document.fullscreenElement))

  useEffect(() => {
    const sync = () => setActive(Boolean(document.fullscreenElement))
    document.addEventListener('fullscreenchange', sync)
    return () => document.removeEventListener('fullscreenchange', sync)
  }, [])

  const toggle = useCallback(async () => {
    const bridge = (window as unknown as PyWebviewBridge).pywebview
    if (bridge?.api?.toggle_fullscreen) {
      await bridge.api.toggle_fullscreen()
      setActive((value) => !value)
      return
    }
    try {
      if (document.fullscreenElement) {
        await document.exitFullscreen()
      } else {
        await document.documentElement.requestFullscreen()
      }
    } catch {
      // Browser may ignore programmatic fullscreen outside a user gesture.
    }
  }, [])

  return { active, toggle }
}

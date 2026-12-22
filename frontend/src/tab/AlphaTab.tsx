import { AlphaTabApi, NotationElement } from '@coderline/alphatab'
import { useEffect, useRef } from 'react'

const SETTINGS = {
  notation: { elements: new Map([[NotationElement.EffectDynamics, false]]) },
}

export function AlphaTab({ tex }: { tex: string }) {
  const sheet = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (sheet.current === null) {
      return
    }
    const api = new AlphaTabApi(sheet.current, SETTINGS)
    api.tex(tex)
    return () => api.destroy()
  }, [tex])

  return (
    <div className="tab-sheet">
      <div ref={sheet} />
    </div>
  )
}

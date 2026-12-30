import './ConnectionLost.css'

export function ConnectionLost() {
  return (
    <p role="status" className="connection-lost">
      Connection lost, retrying…
    </p>
  )
}

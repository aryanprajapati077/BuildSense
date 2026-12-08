// BuildSense wordmark: wide, heavy capitals in cream on deep brown.
// tone="plate" (brown plate, for light backgrounds) or "plain" (cream text, for photos and dark areas).
export default function Logo({ tone = 'plate', className = '' }) {
  return <span className={`logo logo-${tone} ${className}`} aria-label="BuildSense">BUILDSENSE</span>
}

// On narrow screens admin tables become stacked cards; each cell needs its column name for that.
export function stackTables(root) {
  const label = () => root.querySelectorAll('table').forEach((table) => {
    const heads = [...table.querySelectorAll('thead th')].map((th) => th.textContent.trim())
    table.querySelectorAll('tbody tr').forEach((row) => [...row.children].forEach((cell, i) => {
      if (cell.dataset.label !== heads[i]) cell.dataset.label = heads[i] || ''
    }))
  })
  label()
  const observer = new MutationObserver(label)
  observer.observe(root, { childList: true, subtree: true })
  return () => observer.disconnect()
}

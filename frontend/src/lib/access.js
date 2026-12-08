// Which admin permission each app route needs. The API enforces the same rules; this only tidies the UI.
const ROUTES = {
  'admin/users': 'users', 'admin/listings': 'listings', 'admin/activity': 'activity', 'admin/team': 'team',
  listings: 'listings', properties: 'listings', requests: 'requests', designs: 'requests', quotations: 'requests',
  projects: 'projects', expenses: 'projects', offers: 'sales', enquiries: 'sales', visits: 'sales',
  recommendations: 'sales', saved: 'listings', payments: 'payments', commissions: 'commissions', messages: 'messages',
}

/** True for non-admins: page permissions only restrict the admin team. "team" is super admins only. */
export const canOpen = (user, page) =>
  user.role !== 'admin' || !page || user.is_super_admin || user.admin_pages.includes(page)

/** Permission needed for an app path such as "/app/admin/users" or "listings/4". */
export function pageFor(path) {
  const [first, second] = path.replace(/^\/?(app\/)?/, '').split('/')
  return ROUTES[first === 'admin' ? `admin/${second}` : first]
}

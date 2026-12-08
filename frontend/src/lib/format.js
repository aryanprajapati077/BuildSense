export const money = (value) =>
  value === null || value === undefined || value === ''
    ? '—'
    : Number(value).toLocaleString('en-IN', { style: 'currency', currency: 'INR', maximumFractionDigits: 0 })

export const shortMoney = (value) => {
  const n = Number(value || 0)
  if (n >= 1e7) return `₹${(n / 1e7).toFixed(2).replace(/\.?0+$/, '')} Cr`
  if (n >= 1e5) return `₹${(n / 1e5).toFixed(2).replace(/\.?0+$/, '')} L`
  return money(n)
}

export const date = (value) =>
  value ? new Date(value).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '—'

export const dateTime = (value) =>
  value ? new Date(value).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' }) : '—'

export const ROLES = {
  buyer: 'Buyer / Homeowner',
  seller: 'Seller / Property Owner',
  broker: 'Broker / Agent',
  construction: 'Construction Company',
  architect: 'Architect / Engineer',
  admin: 'Admin',
}

// Mirrors the backend matrix (requirements, section 5).
const CONNECTED = {
  buyer: ['seller', 'broker', 'architect', 'construction', 'admin'],
  seller: ['buyer', 'broker', 'admin'],
  broker: ['buyer', 'seller', 'admin'],
  architect: ['buyer', 'construction', 'admin'],
  construction: ['buyer', 'architect', 'admin'],
  admin: ['buyer', 'seller', 'broker', 'architect', 'construction', 'admin'],
}
export const canMessage = (me, other) => !!me && !!other && me.id !== other.id && CONNECTED[me.role]?.includes(other.role)

export const options = (map) => Object.entries(map).map(([value, label]) => ({ value, label }))

export const PROPERTY_TYPES = {
  house: 'Independent house', apartment: 'Apartment', villa: 'Villa', plot: 'Plot / Land', commercial: 'Commercial',
}
export const STAGES = {
  site_prep: 'Site preparation', foundation: 'Foundation', structure: 'Structure & walls', roofing: 'Roofing / slab',
  mep: 'Electrical & plumbing', finishing: 'Finishing', handover: 'Handover',
}
export const EXPENSE_CATEGORIES = {
  materials: 'Materials', labour: 'Labour', equipment: 'Equipment', permits: 'Permits & fees', transport: 'Transport',
  subcontract: 'Subcontractor', other: 'Other',
}
export const MATERIAL_CATEGORIES = {
  cement: 'Cement & concrete', steel: 'Steel', bricks: 'Bricks / blocks', sand: 'Sand & aggregate', wood: 'Wood & doors',
  electrical: 'Electrical', plumbing: 'Plumbing', finishing: 'Tiles, paint & finishing', other: 'Other',
}
export const PAYMENT_METHODS = { upi: 'UPI', bank_transfer: 'Bank transfer', cheque: 'Cheque', card: 'Card', cash: 'Cash' }
export const STYLES = {
  modern: 'Modern', contemporary: 'Contemporary', traditional: 'Traditional', minimalist: 'Minimalist',
  colonial: 'Colonial', other: 'Other',
}

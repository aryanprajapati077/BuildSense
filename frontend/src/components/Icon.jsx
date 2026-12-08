// Small stroke icon set (24px grid).
const PATHS = {
  grid: 'M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z',
  search: 'M11 4a7 7 0 1 1 0 14 7 7 0 0 1 0-14zM20 20l-4-4',
  home: 'M3 11l9-7 9 7M5 10v10h14V10M10 20v-6h4v6',
  heart: 'M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.8A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z',
  message: 'M4 5h16v11H9l-5 4z',
  calendar: 'M4 6h16v14H4zM4 10h16M8 3v5M16 3v5',
  tag: 'M3 12V4h8l10 10-8 8zM7.5 8.500h.01',
  star: 'M12 3l2.7 5.800 6.300.7-4.7 4.300 1.3 6.200-5.600-3.200-5.600 3.200 1.3-6.200L3 9.500l6.300-.7z',
  clipboard: 'M8 4h8v3H8zM8 5H5v16h14V5h-3M9 12h6M9 16h6',
  building: 'M5 21V3h10v18M15 9h4v12M3 21h18M8 7h4M8 11h4M8 15h4',
  card: 'M3 6h18v12H3zM3 10h18M7 15h3',
  users: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21c0-4 3-6 7-6s7 2 7 6M16 4a4 4 0 0 1 0 7M18 15c2.500.7 4 2.7 4 6',
  calculator: 'M6 3h12v18H6zM9 7h6M9 12h.01M12 12h.01M15 12h.01M9 16h.01M12 16h.01M15 16h.01',
  bell: 'M6 9a6 6 0 0 1 12 0c0 6 2 8 2 8H4s2-2 2-8M10 21h4',
  user: 'M12 12a4.500 4.500 0 1 0 0-9 4.500 4.500 0 0 0 0 9zM4 21c0-4.500 3.500-6.500 8-6.500s8 2 8 6.500',
  chart: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  shield: 'M12 3l8 3v6c0 5-3.500 8-8 9-4.500-1-8-4-8-9V6zM8.500 12l2.500 2.500 4.500-5',
  activity: 'M3 12h4l3 8 4-16 3 8h4',
  pencil: 'M4 20l4-1L20 7l-3-3L5 16zM14 7l3 3',
  receipt: 'M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6',
  menu: 'M4 7h16M4 12h16M4 17h16',
  close: 'M6 6l12 12M18 6L6 18',
  arrow: 'M5 12h14M13 6l6 6-6 6',
  check: 'M5 12.500l4.500 4.500L19 7',
  key: 'M14 10a4 4 0 1 0-3.500 4l-1 1v2h-2v2H4v-3l6-6M15 8h.01',
  logout: 'M10 4H5v16h5M14 8l4 4-4 4M18 12H9',
  photo: 'M4 5h16v14H4zM8.500 10a1.500 1.500 0 1 0 0-.010M4 17l5-5 4 4 3-3 4 4',
}

export default function Icon({ name, size = 20, className = '' }) {
  return (
    <svg className={`icon ${className}`} width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d={PATHS[name] || PATHS.grid} />
    </svg>
  )
}

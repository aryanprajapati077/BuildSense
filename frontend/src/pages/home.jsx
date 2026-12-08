// Editorial landing page: full-bleed photography, serif headlines, mono captions, numbered chapters.
import '@fontsource-variable/newsreader'
import '@fontsource/ibm-plex-mono/400.css'
import '@fontsource/ibm-plex-mono/500.css'
import { motion, useMotionValueEvent, useReducedMotion, useScroll, useTransform } from 'motion/react'
import { useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../context/auth'
import { ROLES, shortMoney, STAGES } from '../lib/format'
import { useList } from '../lib/hooks'
import './home.css'
import Logo from '../components/Logo'

const Chapter = ({ n, name, aside }) => (
  <div className="chapter"><span>{n} · {name}</span>{aside && <span>{aside}</span>}</div>
)

function Hero() {
  const { user } = useAuth()
  const navigate = useNavigate()
  const [city, setCity] = useState('')
  return (
    <section className="h-hero">
      <img src="/photos/hero.jpg" alt="A single-storey home with a garden at dusk" />
      <header className="h-nav">
        <Link to="/" className="h-mark"><Logo tone="plain" /></Link>
        <nav>
          <Link to="/properties">Properties</Link>
          <Link to="/providers">Professionals</Link>
          <Link to="/tools">Calculators</Link>
        </nav>
        <div>
          {user ? <Link to="/app/dashboard" className="h-pill">Dashboard</Link> : (
            <><Link to="/login">Log in</Link><Link to="/register" className="h-pill">Get started</Link></>
          )}
        </div>
      </header>

      <div className="h-intro">
        <h1>Homes, bought and<br />built in the open.</h1>
        <div>
          <p>Find a property or raise one from an empty plot, with every enquiry, drawing, quotation and payment on one shared record.</p>
          <form onSubmit={(e) => { e.preventDefault(); navigate(`/properties?city=${encodeURIComponent(city)}`) }}>
            <input aria-label="City" placeholder="Which city?" value={city} onChange={(e) => setCity(e.target.value)} />
            <button type="submit">Search homes →</button>
          </form>
        </div>
      </div>

      <svg className="h-wordmark" viewBox="0 0 1000 128" aria-hidden="true">
        <text x="0" y="122" textLength="1000" lengthAdjust="spacingAndGlyphs">BUILDSENSE</text>
      </svg>
    </section>
  )
}

/** A photograph that opens from a framed print to full bleed as you scroll. */
function Reveal() {
  const ref = useRef(null)
  const reduced = useReducedMotion()
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start end', 'start start'] })
  const clipPath = useTransform(scrollYProgress, [0.2, 1], ['inset(8% 14% 8% 14%)', 'inset(0% 0% 0% 0%)'])
  return (
    <section className="h-reveal" ref={ref}>
      <motion.div style={reduced ? undefined : { clipPath }}>
        <img src="/photos/construction.jpg" alt="A house under construction" loading="lazy" />
        <p>Nothing happens<br />off the record.</p>
        <div className="h-caption"><span>Stage updates · photos · technical notes</span><span>Seen by everyone on the project</span></div>
      </motion.div>
    </section>
  )
}

/** Scrolling walks the build stages, the same seven the project tracker uses. */
function Stages() {
  const ref = useRef(null)
  const stages = Object.values(STAGES)
  const [index, setIndex] = useState(0)
  const { scrollYProgress } = useScroll({ target: ref, offset: ['start start', 'end end'] })
  useMotionValueEvent(scrollYProgress, 'change', (v) => setIndex(Math.min(stages.length - 1, Math.floor(v * stages.length))))
  const percent = Math.round(((index + 1) / stages.length) * 100)
  return (
    <section className="h-stages" ref={ref}>
      <div className="h-sticky">
        <Chapter n="03" name="Progress" aside={`Stage ${index + 1} of ${stages.length}`} />
        <div className="h-stage-grid">
          <div>
            <p className="h-number">{percent}<sup>%</sup></p>
            <h2>{stages[index]}</h2>
          </div>
          <ol>
            {stages.map((name, i) => (
              <li key={name} className={i <= index ? 'on' : ''}><span>{String(i + 1).padStart(2, '0')}</span>{name}</li>
            ))}
          </ol>
        </div>
        <div className="h-meter"><div style={{ width: `${percent}%` }} /></div>
        <p className="h-footnote">Illustration of the project tracker.</p>
      </div>
    </section>
  )
}

const PATHS = [
  ['living', 'Buy', 'A home that already stands.', ['Search approved listings', 'Ask, then visit', 'Offer and record payments'], '/properties', 'See properties'],
  ['plot', 'Build', 'A home that doesn’t, yet.', ['An architect draws it', 'Builders quote it', 'You watch it rise'], '/register', 'Start a request'],
]

const ROLE_LINES = {
  buyer: 'Searches, requests construction, tracks projects and payments.',
  seller: 'Lists property and answers buyers.',
  broker: 'Manages listings, arranges visits, tracks commission.',
  architect: 'Draws plans, estimates materials, advises on site.',
  construction: 'Quotes, builds, records expenses and payments.',
  admin: 'Verifies people, reviews listings, watches transactions.',
}

export default function HomePage() {
  const { user } = useAuth()
  const { rows } = useList('properties/?page_size=3')
  return (
    <div className="h-page">
      <Hero />

      <section className="h-paper h-statement">
        <Chapter n="01" name="Why" />
        <p>A home passes through many hands. <em>BuildSense keeps them on the same page.</em></p>
        <div className="h-rule">
          <span>Six roles · one record</span>
          <p>The buyer sees what is theirs, the builder sees what was sent to them, and an admin checks who is who.</p>
        </div>
      </section>

      <Reveal />

      <section className="h-ink">
        <Chapter n="02" name="Two paths" />
        <div className="h-paths">
          {PATHS.map(([photo, title, line, steps, to, action]) => (
            <article key={title}>
              <img src={`/photos/${photo}.jpg`} alt="" loading="lazy" />
              <h2>{title}</h2>
              <p>{line}</p>
              <ol>{steps.map((s, i) => <li key={s}><span>0{i + 1}</span>{s}</li>)}</ol>
              <Link to={user && title === 'Build' ? '/app/requests' : to}>{action} →</Link>
            </article>
          ))}
        </div>
      </section>

      <Stages />

      <section className="h-ink">
        <Chapter n="04" name="People" />
        <h2 className="h-title">Everyone has a desk.</h2>
        <ul className="h-ledger">
          {Object.entries(ROLE_LINES).map(([role, line], i) => (
            <li key={role}><span>0{i + 1}</span><h3>{ROLES[role]}</h3><p>{line}</p></li>
          ))}
        </ul>
      </section>

      {rows.length > 0 && (
        <section className="h-paper">
          <Chapter n="05" name="On the market" aside={<Link to="/properties">All properties →</Link>} />
          <div className="h-listings">
            {rows.slice(0, 3).map((p) => (
              <Link to={`/properties/${p.id}`} key={p.id}>
                <div>{p.image && <img src={p.image} alt={p.title} loading="lazy" />}</div>
                <h3>{p.title}</h3>
                <p>{[p.locality, p.city].filter(Boolean).join(', ')}<span>{shortMoney(p.price)}</span></p>
              </Link>
            ))}
          </div>
        </section>
      )}

      <section className="h-end">
        <img src="/photos/villa.jpg" alt="" loading="lazy" />
        <h2>Where will you<br />live next?</h2>
        <Link to={user ? '/app/dashboard' : '/register'} className="h-pill">{user ? 'Open your dashboard' : 'Create an account'}</Link>
        <footer><Logo tone="plain" /><span>Build smarter. Invest better.</span><Link to="/providers">Professionals</Link><a href="/photos/credits.txt">Photo credits</a></footer>
      </section>
    </div>
  )
}

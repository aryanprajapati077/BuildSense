import { useState } from 'react'
import { Link } from 'react-router-dom'
import { BarList, ChartCard, Lines, SERIES, Sparkline, StackedBars } from '../components/charts'
import Icon from '../components/Icon'
import { canOpen, pageFor } from '../lib/access'
import { Loadable, PageHeader } from '../components/ui'
import { dateTime, shortMoney } from '../lib/format'
import { useFetch } from '../lib/hooks'

const sum = (values) => values.reduce((a, b) => a + b, 0)

/** Total for the range, with last full month compared to the month before it. */
function Kpi({ label, values, months, format, to, linked }) {
  const Box = linked ? Link : 'div'
  const [previous, current] = values.slice(-3, -1)
  const change = previous ? Math.round(((current - previous) / previous) * 100) : null
  const [before, last] = months.slice(-3, -1).map((m) => new Date(`${m}-01T00:00:00`).toLocaleDateString('en-IN', { month: 'short' }))
  return (
    <Box to={linked ? to : undefined} className={`card pad kpi ${linked ? 'linkcard' : ''}`}>
      <span>{label}</span>
      <strong>{format(sum(values))}</strong>
      <div className="row between">
        <small className={change === null ? 'muted' : change >= 0 ? 'up' : 'down'}>
          {change === null ? `Nothing in ${before} to compare` : `${change >= 0 ? '▲' : '▼'} ${Math.abs(change)}% ${last} vs ${before}`}
        </small>
        <Sparkline values={values} />
      </div>
    </Box>
  )
}

export default function AdminDashboard({ user }) {
  const [months, setMonths] = useState(12)
  const analytics = useFetch(`admin/analytics/?months=${months}`)
  const dashboard = useFetch('dashboard/')
  const data = analytics.data
  const count = (v) => Math.round(v).toLocaleString('en-IN')
  const open = (to) => canOpen(user, pageFor(to))
  const names = (key) => data.months.map((m, i) => [m, ...key.map((k) => k.values[i])])

  return (
    <>
      <PageHeader title="Overview" subtitle={`Welcome back, ${user.first_name || user.display_name}.`}>
        <div className="segmented" role="group" aria-label="Date range">
          {[6, 12].map((m) => <button type="button" key={m} aria-pressed={months === m} onClick={() => setMonths(m)}>{m} months</button>)}
        </div>
      </PageHeader>
      <Loadable loading={analytics.loading && !data} error={analytics.error}>
        {data && (
          <>
            <div className="queues">
              {[
                ['shield', data.queues.verification, 'professionals to verify', '/app/admin/users'],
                ['building', data.queues.listings, 'listings to review', '/app/admin/listings'],
                ['card', data.queues.payments, 'payments awaiting confirmation', '/app/payments'],
              ].filter((q) => open(q[3])).map(([icon, n, label, to]) => (
                <Link key={label} to={to} className={`queue ${n ? 'open' : ''}`}>
                  <Icon name={n ? icon : 'check'} /><b>{n}</b><span>{label}</span><Icon name="arrow" size={16} />
                </Link>
              ))}
            </div>

            <div className="kpis">
              <Kpi months={data.months} label="Confirmed payments" values={data.series.transactions} format={shortMoney} to="/app/payments" linked={open('/app/payments')} />
              <Kpi months={data.months} label="Property sales value" values={data.series.sales} format={shortMoney} to="/app/offers" linked={open('/app/offers')} />
              <Kpi months={data.months} label="New users" values={data.series.users} format={count} to="/app/admin/users" linked={open('/app/admin/users')} />
              <Kpi months={data.months} label="New listings" values={data.series.listings} format={count} to="/app/admin/listings" linked={open('/app/admin/listings')} />
            </div>

            <ChartCard title="Money through the platform" subtitle="Confirmed payments by month" legend={data.money.map((m) => m.label)}
              table={{ head: ['Month', ...data.money.map((m) => m.label)], rows: names(data.money).map(([m, ...v]) => [m, ...v.map(shortMoney)]) }}>
              <StackedBars months={data.months} series={data.money} format={shortMoney} height={280} />
            </ChartCard>

            <div className="grid two">
              <ChartCard title="New users" subtitle="Registrations by month"
                table={{ head: ['Month', 'Users'], rows: data.months.map((m, i) => [m, data.series.users[i]]) }}>
                <Lines months={data.months} series={[{ label: 'Users', values: data.series.users }]} />
              </ChartCard>
              <ChartCard title="Demand" subtitle="Enquiries and construction requests by month" legend={['Enquiries', 'Construction requests']}
                table={{ head: ['Month', 'Enquiries', 'Requests'], rows: data.months.map((m, i) => [m, data.series.enquiries[i], data.series.requests[i]]) }}>
                <Lines months={data.months} series={[{ label: 'Enquiries', values: data.series.enquiries }, { label: 'Construction requests', values: data.series.requests }]} />
              </ChartCard>
            </div>

            <div className="grid two">
              {[['Buying funnel', 'From enquiry to completed sale', data.funnels.buying, SERIES[0]], ['Building funnel', 'From request to signed project', data.funnels.building, SERIES[2]]].map(([title, subtitle, steps, color]) => (
                <ChartCard key={title} title={title} subtitle={subtitle}>
                  <BarList rows={steps} color={color} note={(r, i, all) => (i ? `${all[0].value ? Math.round((r.value / all[0].value) * 100) : 0}%` : '')} />
                </ChartCard>
              ))}
            </div>

            <div className="grid three">
              <ChartCard title="Listings by city"><BarList rows={data.breakdowns.cities} /></ChartCard>
              <ChartCard title="Users by role"><BarList rows={data.breakdowns.roles} /></ChartCard>
              <ChartCard title="Projects by status"><BarList rows={data.breakdowns.projects} /></ChartCard>
            </div>

            {open('/app/admin/activity') && <section className="card pad">
              <div className="row between"><h3>Latest activity</h3><Link to="/app/admin/activity">See all</Link></div>
              {dashboard.data?.recent_activity?.map((a) => (
                <div className="list-item" key={a.id}><span>{a.description}</span><small>{a.actor?.display_name} · {dateTime(a.created_at)}</small></div>
              ))}
            </section>}
          </>
        )}
      </Loadable>
    </>
  )
}

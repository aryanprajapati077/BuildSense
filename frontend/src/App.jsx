import { Link, Navigate, Route, Routes, useLocation } from 'react-router-dom'
import { AppLayout, PublicLayout } from './components/Layout'
import { useAuth } from './context/auth'
import { ActivityPage, ListingReviewPage, UsersPage } from './pages/admin'
import { LoginPage, RegisterPage } from './pages/auth'
import { DesignsPage, ExpensesPage, ProjectDetailPage, ProjectsPage, QuotationsPage, RequestDetailPage, RequestsPage } from './pages/construction'
import { DashboardPage, MessagesPage, NotificationsPage, ProfilePage } from './pages/dashboard'
import { PaymentsPage, ToolsPage } from './pages/money'
import { CommissionsPage, EnquiriesPage, ListingsPage, OffersPage, RecommendationsPage, SavedPage, VisitsPage } from './pages/property'
import HomePage from './pages/home'
import { PropertiesPage, PropertyDetailPage, ProvidersPage } from './pages/public'
import TeamPage from './pages/team'

function Private({ children }) {
  const { user } = useAuth()
  const location = useLocation()
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />
  return children
}

// UI guard only — the API enforces the same rules server-side.
function Only({ roles, children }) {
  const { user } = useAuth()
  return roles.includes(user.role) ? children : <Navigate to="/app/dashboard" replace />
}

const NotFound = () => (
  <div className="container empty">
    <strong>Page not found</strong>
    <Link to="/">Back to home</Link>
  </div>
)

export default function App() {
  const only = (roles, page) => <Only roles={roles}>{page}</Only>
  return (
    <Routes>
      <Route index element={<HomePage />} />
      <Route element={<PublicLayout />}>
        <Route path="properties" element={<PropertiesPage />} />
        <Route path="properties/:id" element={<PropertyDetailPage />} />
        <Route path="providers" element={<ProvidersPage />} />
        <Route path="tools" element={<ToolsPage />} />
        <Route path="login" element={<LoginPage />} />
        <Route path="register" element={<RegisterPage />} />
        <Route path="*" element={<NotFound />} />
      </Route>

      <Route path="app" element={<Private><AppLayout /></Private>}>
        <Route index element={<Navigate to="dashboard" replace />} />
        <Route path="dashboard" element={<DashboardPage />} />
        <Route path="profile" element={<ProfilePage />} />
        <Route path="notifications" element={<NotificationsPage />} />
        <Route path="messages" element={<MessagesPage />} />
        <Route path="messages/:id" element={<MessagesPage />} />

        <Route path="properties" element={<PropertiesPage />} />
        <Route path="properties/:id" element={<PropertyDetailPage />} />
        <Route path="listings" element={only(['seller', 'broker', 'admin'], <ListingsPage />)} />
        <Route path="listings/:id" element={<PropertyDetailPage />} />
        <Route path="saved" element={<SavedPage />} />
        <Route path="enquiries" element={<EnquiriesPage />} />
        <Route path="visits" element={<VisitsPage />} />
        <Route path="offers" element={<OffersPage />} />
        <Route path="commissions" element={only(['seller', 'broker', 'admin'], <CommissionsPage />)} />
        <Route path="recommendations" element={only(['buyer', 'broker', 'admin'], <RecommendationsPage />)} />
        <Route path="professionals" element={<ProvidersPage />} />
        <Route path="tools" element={<ToolsPage />} />

        <Route path="requests" element={only(['buyer', 'architect', 'construction', 'admin'], <RequestsPage />)} />
        <Route path="requests/:id" element={<RequestDetailPage />} />
        <Route path="designs" element={only(['architect', 'admin'], <DesignsPage />)} />
        <Route path="quotations" element={only(['construction', 'admin'], <QuotationsPage />)} />
        <Route path="projects" element={<ProjectsPage />} />
        <Route path="projects/:id" element={<ProjectDetailPage />} />
        <Route path="expenses" element={only(['construction', 'admin'], <ExpensesPage />)} />
        <Route path="payments" element={<PaymentsPage />} />

        <Route path="admin/users" element={only(['admin'], <UsersPage />)} />
        <Route path="admin/listings" element={only(['admin'], <ListingReviewPage />)} />
        <Route path="admin/team" element={only(['admin'], <TeamPage />)} />
        <Route path="admin/activity" element={only(['admin'], <ActivityPage />)} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  )
}

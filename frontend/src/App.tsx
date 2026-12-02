import type { ReactNode } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import Layout from './components/Layout'
import { Spinner } from './components/ui'
import { homeFor, useAuth } from './lib/auth'
import type { Role } from './lib/types'
import AdminAgents from './pages/admin/Agents'
import AdminComplaints from './pages/admin/Complaints'
import AdminDashboard from './pages/admin/Dashboard'
import AdminDeliveries from './pages/admin/Deliveries'
import AdminListings from './pages/admin/Listings'
import AdminModel from './pages/admin/Model'
import AdminOrders from './pages/admin/Orders'
import AdminUsers from './pages/admin/Users'
import AgentAssignment from './pages/agent/Assignment'
import AgentDashboard from './pages/agent/Dashboard'
import AgentEarnings from './pages/agent/Earnings'
import Login from './pages/auth/Login'
import Register from './pages/auth/Register'
import ConsumerBrowse from './pages/consumer/Browse'
import ConsumerGroupDetail from './pages/consumer/GroupDetail'
import ConsumerGroups from './pages/consumer/Groups'
import ConsumerHome from './pages/consumer/Home'
import ConsumerListing from './pages/consumer/ListingDetail'
import ConsumerNewRequest from './pages/consumer/NewRequest'
import ConsumerRequestDetail from './pages/consumer/RequestDetail'
import ConsumerRequests from './pages/consumer/Requests'
import FarmerProfilePage from './pages/consumer/FarmerProfile'
import FarmerDashboard from './pages/farmer/Dashboard'
import FarmerGroupDetail from './pages/farmer/GroupDetail'
import FarmerInsights from './pages/farmer/Insights'
import FarmerInventory from './pages/farmer/Inventory'
import FarmerOrderDetail from './pages/farmer/OrderDetail'
import FarmerOrders from './pages/farmer/Orders'
import FarmerRequestDetail from './pages/farmer/RequestDetail'
import FarmerRequests from './pages/farmer/Requests'
import Landing from './pages/Landing'
import Notifications from './pages/shared/Notifications'
import OrderDetail from './pages/shared/OrderDetail'
import OrdersList from './pages/shared/OrdersList'
import Prices from './pages/shared/Prices'
import Profile from './pages/shared/Profile'
import Support from './pages/shared/Support'

function Guard({ roles, children }: { roles?: Role[]; children: ReactNode }) {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  if (!user) return <Navigate to="/login" replace />
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user.role)} replace />
  return <>{children}</>
}

export default function App() {
  const { user, loading } = useAuth()
  if (loading) return <Spinner />
  return (
    <Routes>
      <Route path="/" element={user ? <Navigate to={homeFor(user.role)} replace /> : <Landing />} />
      <Route path="/login" element={<Login />} />
      <Route path="/register/:role" element={<Register />} />

      <Route element={<Guard><Layout /></Guard>}>
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/support" element={<Support />} />
        <Route path="/prices" element={<Prices />} />
        <Route path="/farmers/:id" element={<FarmerProfilePage />} />
      </Route>

      <Route path="/consumer" element={<Guard roles={['consumer']}><Layout /></Guard>}>
        <Route index element={<ConsumerHome />} />
        <Route path="browse" element={<ConsumerBrowse />} />
        <Route path="listings/:id" element={<ConsumerListing />} />
        <Route path="requests" element={<ConsumerRequests />} />
        <Route path="requests/new" element={<ConsumerNewRequest />} />
        <Route path="requests/:id" element={<ConsumerRequestDetail />} />
        <Route path="groups" element={<ConsumerGroups />} />
        <Route path="groups/:id" element={<ConsumerGroupDetail />} />
        <Route path="orders" element={<OrdersList />} />
        <Route path="orders/:id" element={<OrderDetail />} />
      </Route>

      <Route path="/farmer" element={<Guard roles={['farmer']}><Layout /></Guard>}>
        <Route index element={<FarmerDashboard />} />
        <Route path="requests" element={<FarmerRequests />} />
        <Route path="requests/:id" element={<FarmerRequestDetail />} />
        <Route path="groups/:id" element={<FarmerGroupDetail />} />
        <Route path="inventory" element={<FarmerInventory />} />
        <Route path="offers" element={<Navigate to="/farmer/requests?tab=offers" replace />} />
        <Route path="orders" element={<FarmerOrders />} />
        <Route path="orders/:id" element={<FarmerOrderDetail />} />
        <Route path="insights" element={<FarmerInsights />} />
      </Route>

      <Route path="/agent" element={<Guard roles={['agent']}><Layout /></Guard>}>
        <Route index element={<AgentDashboard />} />
        <Route path="assignments/:id" element={<AgentAssignment />} />
        <Route path="earnings" element={<AgentEarnings />} />
      </Route>

      <Route path="/admin" element={<Guard roles={['admin']}><Layout /></Guard>}>
        <Route index element={<AdminDashboard />} />
        <Route path="users" element={<AdminUsers />} />
        <Route path="agents" element={<AdminAgents />} />
        <Route path="orders" element={<AdminOrders />} />
        <Route path="orders/:id" element={<OrderDetail />} />
        <Route path="deliveries" element={<AdminDeliveries />} />
        <Route path="listings" element={<AdminListings />} />
        <Route path="complaints" element={<AdminComplaints />} />
        <Route path="model" element={<AdminModel />} />
      </Route>

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

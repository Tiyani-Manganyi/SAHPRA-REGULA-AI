import { Navigate, Outlet } from 'react-router-dom';
import { useAuth } from './AuthContext';
export default function ProtectedRoute(){const {user,loading}=useAuth();if(loading)return <div className="auth-loading">Loading secure workspace…</div>;return user&&user.emailVerified?<Outlet/>:<Navigate to={user?'/verify-email':'/login'} replace/>}

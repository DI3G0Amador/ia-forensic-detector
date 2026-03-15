import { Navigate, Outlet } from 'react-router-dom'
import { useAuthStore } from '@/stores/auth-store'

/**
 * Componente de rota protegida.
 * Se o usuário não está autenticado, redireciona para /login.
 * Senão, renderiza o conteúdo da rota filha (Outlet).
 */
export function ProtectedRoute() {
  const isAuthenticated = useAuthStore((s) => s.isAuthenticated)

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />
  }

  return <Outlet />
}

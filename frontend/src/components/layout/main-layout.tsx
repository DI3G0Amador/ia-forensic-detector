import { Outlet, NavLink, useNavigate, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import { useAuthStore } from '@/stores/auth-store'
import { BarChart3, Search, History, LogOut, WalletCards, Mail, Instagram } from 'lucide-react'

const navItems = [
  { to: '/dashboard', label: 'Dashboard', icon: BarChart3 },
  { to: '/analyze', label: 'Análise', icon: Search },
  { to: '/history', label: 'Histórico', icon: History },
  { to: '/billing', label: 'Assinaturas', icon: WalletCards },
]

export function MainLayout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()
  const location = useLocation()

  const handleLogout = () => {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex flex-col" style={{ background: 'var(--color-bg-primary)' }}>
      {/* Navbar */}
      <header
        className="sticky top-0 z-50 border-b backdrop-blur-xl"
        style={{
          background: 'rgba(6, 10, 20, 0.88)',
          borderColor: 'var(--color-border-default)',
        }}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            {/* Logo */}
            <NavLink to="/dashboard" className="flex items-center gap-2.5">
              <img
                src="/logo.jpg"
                alt="ExplorAI Forense"
                className="w-9 h-9 rounded-lg object-cover logo-ring"
              />
              <div>
                <span className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>
                  Explor
                </span>
                <span className="text-lg font-bold" style={{ color: 'var(--color-accent)' }}>
                  AI
                </span>
                <span className="text-xs font-light ml-1.5 tracking-wider uppercase" style={{ color: 'var(--color-gold)' }}>
                  Forense
                </span>
              </div>
            </NavLink>

            {/* Nav Links */}
            <nav className="hidden md:flex items-center gap-1">
              {navItems.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all"
                  style={({ isActive }) => ({
                    background: isActive ? 'var(--color-accent-glow)' : 'transparent',
                    color: isActive ? 'var(--color-accent)' : 'var(--color-text-secondary)',
                  })}
                >
                  <item.icon className="w-4 h-4" />
                  {item.label}
                </NavLink>
              ))}
            </nav>

            {/* User + Logout */}
            <div className="flex items-center gap-4">
              <span className="text-sm hidden sm:block" style={{ color: 'var(--color-text-muted)' }}>
                {user?.email}
              </span>
              <button
                onClick={handleLogout}
                className="flex items-center gap-2 px-3 py-2 rounded-lg text-sm transition-all cursor-pointer"
                style={{ color: 'var(--color-text-secondary)' }}
                onMouseEnter={(e) => {
                  e.currentTarget.style.background = 'rgba(244, 63, 94, 0.1)'
                  e.currentTarget.style.color = 'var(--color-danger)'
                }}
                onMouseLeave={(e) => {
                  e.currentTarget.style.background = 'transparent'
                  e.currentTarget.style.color = 'var(--color-text-secondary)'
                }}
              >
                <LogOut className="w-4 h-4" />
                <span className="hidden sm:inline">Sair</span>
              </button>
            </div>
          </div>
        </div>

        {/* Mobile nav */}
        <div className="md:hidden border-t flex justify-around py-1" style={{ borderColor: 'var(--color-border-default)' }}>
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              className="flex flex-col items-center gap-0.5 px-3 py-1.5 text-xs"
              style={({ isActive }) => ({
                color: isActive ? 'var(--color-accent)' : 'var(--color-text-muted)',
              })}
            >
              <item.icon className="w-4 h-4" />
              {item.label}
            </NavLink>
          ))}
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-8">
        <AnimatePresence mode="wait">
          <motion.div
            key={location.pathname}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            transition={{ duration: 0.25, ease: "easeInOut" }}
            className="h-full"
          >
            <Outlet />
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Footer */}
      <footer
        className="border-t py-6 mt-auto"
        style={{
          borderColor: 'var(--color-border-default)',
          background: 'rgba(6, 10, 20, 0.6)',
        }}
      >
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col sm:flex-row items-center justify-between gap-3">
          <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>
            © {new Date().getFullYear()} Explor<span style={{ color: 'var(--color-accent)' }}>AI</span> Forense. Todos os direitos reservados.
          </p>
          <div className="flex items-center gap-5">
            <a
              href="mailto:explorai.contato@gmail.com"
              className="flex items-center gap-1.5 text-xs transition-colors hover:opacity-80"
              style={{ color: 'var(--color-text-secondary)' }}
            >
              <Mail className="w-3.5 h-3.5" />
              explorai.contato@gmail.com
            </a>
            <a
              href="https://instagram.com/_explor.ia"
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1.5 text-xs transition-colors hover:opacity-80"
              style={{ color: 'var(--color-text-secondary)' }}
            >
              <Instagram className="w-3.5 h-3.5" />
              @_explor.ia
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}

import { create } from 'zustand'
import pb from '@/lib/pocketbase'

interface User {
  id: string
  email: string
  name: string
}

interface AuthState {
  user: User | null
  token: string | null
  isAuthenticated: boolean
  isLoading: boolean
  isGoogleLoading: boolean
  error: string | null

  login: (email: string, password: string) => Promise<void>
  loginWithGoogle: () => Promise<void>
  register: (name: string, email: string, password: string) => Promise<void>
  logout: () => void
  restoreSession: () => void
  clearError: () => void
}

export const useAuthStore = create<AuthState>((set) => ({
  user: null,
  token: null,
  isAuthenticated: false,
  isLoading: false,
  isGoogleLoading: false,
  error: null,

  login: async (email: string, password: string) => {
    set({ isLoading: true, error: null })
    try {
      const authData = await pb.collection('users').authWithPassword(email, password)
      const user: User = {
        id: authData.record.id,
        email: authData.record.email,
        name: authData.record.name ?? '',
      }
      const token = authData.token

      localStorage.setItem('auth_token', token)
      localStorage.setItem('auth_user', JSON.stringify(user))

      set({ user, token, isAuthenticated: true, isLoading: false })
    } catch {
      set({
        error: 'Email ou senha inválidos',
        isLoading: false,
      })
    }
  },

  loginWithGoogle: async () => {
    set({ isGoogleLoading: true, error: null })
    try {
      const authData = await pb.collection('users').authWithOAuth2({ provider: 'google' })
      const user: User = {
        id: authData.record.id,
        email: authData.record.email,
        name: authData.record.name ?? authData.meta?.name ?? '',
      }
      const token = authData.token

      // Se o nome veio do Google e ainda não estava salvo, atualiza
      if (!authData.record.name && authData.meta?.name) {
        try {
          await pb.collection('users').update(user.id, { name: authData.meta.name })
          user.name = authData.meta.name
        } catch { /* silently ignore */ }
      }

      localStorage.setItem('auth_token', token)
      localStorage.setItem('auth_user', JSON.stringify(user))

      set({ user, token, isAuthenticated: true, isGoogleLoading: false })
    } catch (err: unknown) {
      // Ignora se o usuário fechou o popup
      const message = err instanceof Error ? err.message : ''
      if (message.includes('cancelled') || message.includes('popup')) {
        set({ isGoogleLoading: false })
        return
      }
      set({
        error: 'Falha ao entrar com Google. Tente novamente.',
        isGoogleLoading: false,
      })
    }
  },

  register: async (name: string, email: string, password: string) => {
    set({ isLoading: true, error: null })
    try {
      await pb.collection('users').create({
        name,
        email,
        password,
        passwordConfirm: password,
      })
      // Faz login automático após cadastro
      const authData = await pb.collection('users').authWithPassword(email, password)
      const user: User = {
        id: authData.record.id,
        email: authData.record.email,
        name: authData.record.name ?? '',
      }
      const token = authData.token

      localStorage.setItem('auth_token', token)
      localStorage.setItem('auth_user', JSON.stringify(user))

      set({ user, token, isAuthenticated: true, isLoading: false })
    } catch (err: unknown) {
      let message = 'Erro ao criar conta. Verifique os dados e tente novamente.'
      if (err && typeof err === 'object' && 'response' in err) {
        const pbErr = err as { response: { message?: string; data?: Record<string, { message: string }> } }
        // PocketBase retorna erros detalhados por campo em response.data
        const fieldErrors = pbErr.response?.data
        if (fieldErrors) {
          const msgs = Object.entries(fieldErrors)
            .filter(([key]) => key !== 'code')
            .map(([key, val]) => `${key}: ${val.message}`)
          if (msgs.length > 0) message = msgs.join('. ')
        } else if (pbErr.response?.message) {
          message = pbErr.response.message
        }
      }
      console.error('PocketBase register error:', err)
      set({ error: message, isLoading: false })
    }
  },

  logout: () => {
    pb.authStore.clear()
    localStorage.removeItem('auth_token')
    localStorage.removeItem('auth_user')
    set({ user: null, token: null, isAuthenticated: false })
  },

  restoreSession: () => {
    const token = localStorage.getItem('auth_token')
    const userStr = localStorage.getItem('auth_user')
    if (token && userStr) {
      try {
        const user = JSON.parse(userStr) as User
        // Restaura também o authStore do SDK PocketBase
        pb.authStore.save(token, { id: user.id, email: user.email, name: user.name, collectionId: '_pb_users_auth_', collectionName: 'users' } as any)
        set({ user, token, isAuthenticated: true })
      } catch {
        localStorage.removeItem('auth_token')
        localStorage.removeItem('auth_user')
      }
    }
  },

  clearError: () => set({ error: null }),
}))

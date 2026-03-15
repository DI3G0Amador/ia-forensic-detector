import { useQuery } from '@tanstack/react-query'
import api from '@/lib/axios'
import { useAuthStore } from '@/stores/auth-store'

interface CreditsResponse {
  credits_left: number
}

export function useCredits() {
  const { isAuthenticated } = useAuthStore()

  return useQuery({
    queryKey: ['credits'],
    queryFn: async () => {
      const response = await api.get<CreditsResponse>('/analysis/credits')
      return response.data.credits_left
    },
    enabled: isAuthenticated, // só busca se estiver logado
    staleTime: 1000 * 60 * 5, // cache por 5 min
  })
}

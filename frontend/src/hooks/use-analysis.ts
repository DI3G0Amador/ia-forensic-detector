import { useMutation, useQueryClient } from '@tanstack/react-query'
import api from '@/lib/axios'
import type { AnalysisRequest, AnalysisResponse } from '@/types/analysis'
import { isAxiosError } from 'axios'

/**
 * Hook para executar a análise forense de imagem.
 * Usa TanStack Query mutation para gerenciar estado da requisição.
 */
export function useAnalysis() {
  const queryClient = useQueryClient()
  
  return useMutation({
    mutationFn: async (data: AnalysisRequest): Promise<AnalysisResponse> => {
      try {
        const response = await api.post<AnalysisResponse>('/analysis/analyze', data)
        return response.data
      } catch (error) {
        if (isAxiosError(error) && error.response?.data?.detail) {
          throw new Error(error.response.data.detail)
        }
        throw error
      }
    },
    onSuccess: (data) => {
      // Atualiza o cache de créditos localmente sem precisar fazer outro request
      queryClient.setQueryData(['credits'], data.credits_remaining)
    },
    onError: (error) => {
      if (error.message.includes('Limite')) {
        queryClient.setQueryData(['credits'], 0)
      }
    }
  })
}

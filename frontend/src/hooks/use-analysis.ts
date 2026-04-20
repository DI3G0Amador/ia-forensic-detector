import { useMutation, useQueryClient } from '@tanstack/react-query'
import api from '@/lib/axios'
import type { AnalysisResponse } from '@/types/analysis'
import { isAxiosError } from 'axios'

export function useAnalysis() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async ({ file, allowScreenshot = false, thumbnail }: { file: File | Blob; allowScreenshot?: boolean; thumbnail?: string }): Promise<AnalysisResponse> => {
      try {
        if (!file || !(file instanceof Blob)) {
          throw new Error("O arquivo selecionado é inválido ou não foi carregado corretamente.");
        }

        const formData = new FormData()
        formData.append('file', file)
        formData.append('allow_screenshot', String(allowScreenshot))
        if (thumbnail) {
          formData.append('thumbnail', thumbnail)
        }

        const response = await api.post<AnalysisResponse>('/analysis/analyze', formData, {
          headers: { 'Content-Type': 'multipart/form-data' },
        })

        if (!response.data) {
          throw new Error("O servidor retornou uma resposta vazia.");
        }

        return response.data
      } catch (error) {
        if (isAxiosError(error)) {
          if (error.code === 'ECONNABORTED') {
            throw new Error("A análise está levando mais tempo que o esperado devido ao tamanho da imagem ou alta carga no servidor. Tente novamente com uma imagem menor ou aguarde alguns instantes.");
          }
          const data = error.response?.data as { message?: string; detail?: string | Array<{ msg?: string }>; code?: string } | undefined;
          const detail = data?.detail;
          const message = data?.message;
          const errorMessage = typeof detail === 'string'
            ? detail
            : Array.isArray(detail)
              ? detail[0]?.msg
              : message;
          throw new Error(errorMessage || error.message || "Erro na comunicação com o servidor.");
        }
        
        const message = error instanceof Error ? error.message : String(error);
        if (message.includes('convert undefined or null to object')) {
          throw new Error("Erro interno ao preparar o arquivo. Tente recarregar a página.");
        }
        throw new Error(message);
      }
    },
    onSuccess: (data) => {
      queryClient.setQueryData(['credits'], data.credits_remaining)
    },
    onError: (error) => {
      if (error.message.includes('Limite')) {
        queryClient.setQueryData(['credits'], 0)
      }
    }
  })
}
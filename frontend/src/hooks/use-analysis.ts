import { useMutation, useQueryClient } from '@tanstack/react-query'
import api from '@/lib/axios'
import type { AnalysisResponse } from '@/types/analysis'
import { isAxiosError } from 'axios'

export function useAnalysis() {
  const queryClient = useQueryClient()

  return useMutation({
    mutationFn: async ({ file, allowScreenshot = false }: { file: File | Blob; allowScreenshot?: boolean }): Promise<AnalysisResponse> => {
      try {
        if (!file || !(file instanceof Blob)) {
          throw new Error("O arquivo selecionado é inválido ou não foi carregado corretamente.");
        }

        // Envia o arquivo real via multipart/form-data
        const response = await api.postForm<AnalysisResponse>('/analysis/analyze', {
          file: file,
          allow_screenshot: allowScreenshot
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
          const detail = error.response?.data?.detail;
          const errorMessage = Array.isArray(detail) ? detail[0].msg : detail;
          throw new Error(errorMessage || error.message || "Erro na comunicação com o servidor.");
        }
        
        // Trata erros de conversão ou outros erros de runtime
        const message = error instanceof Error ? error.message : String(error);
        if (message.includes('convert undefined or null to object')) {
          throw new Error("Erro interno ao preparar o arquivo. Tente recarregar a página.");
        }
        throw new Error(message);
      }
    },
    onSuccess: (data) => {
      // Atualiza o cache global de créditos com o valor retornado
      queryClient.setQueryData(['credits'], data.credits_remaining)
    },
    onError: (error) => {
      if (error.message.includes('Limite')) {
        queryClient.setQueryData(['credits'], 0)
      }
    }
  })
}
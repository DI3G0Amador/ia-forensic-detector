/** * Resposta da API de análise forense (espelho exato do backend AnalysisResponse) 
 */
export interface AnalysisResponse {
  ia_probability_percent: number
  classification_text: string
  classification: 'Provável IA' | 'Provável real' | 'Incerto'

  // Métricas forenses físicas e neurais (ATUALIZADAS)
  received_size: string
  ela_score: number
  prnu_var: number      // Novo: Ruído de silício do sensor
  cfa_grad: number      // Novo: Interpolação de cor (Bayer)
  ml_score: number      // Novo: Confiança bruta do modelo ViT/Swin
  fake_score: number    // Score matemático final da fusão híbrida (0-1)

  // Visuais
  ela_heatmap_full: string | null // Data URI base64 pronto para tag <img>

  // CrewAI / Sistema Multi-Agentes
  supervisor_explanation?: string | null
  supervisor_confidence?: number | null
  supervisor_justification?: string | null
  agent_reports?: Array<{
    agent_name: string
    score: number
    confidence: number
    explanation: string
    evidence?: string | null
    raw_metrics: Record<string, unknown>
  }> | null
  analysis_id?: string | null

  // Freemium
  upsell_message: string
  credits_remaining: number
  credit_used: boolean
  credit_message: string
  plan?: 'free' | 'basic' | 'advanced' | 'pro' | null
}

/** * Request body para o endpoint de análise
 * NOTA: Como agora enviamos o File cru via FormData (multipart/form-data),
 * não precisamos mais tipar o payload JSON.
 * Você pode deletar essa interface antiga com segurança!
 */
// export interface AnalysisRequest {
//   image_base64: string
// }
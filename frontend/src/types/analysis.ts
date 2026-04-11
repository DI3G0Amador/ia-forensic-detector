/** * Resposta da API de análise forense (espelho exato do backend AnalysisResponse) 
 */
export interface AnalysisResponse {
  ia_probability_percent: number
  classification_text: string
  classification: string

  // Métricas forenses físicas e neurais (ATUALIZADAS)
  received_size: string
  ela_score: number
  prnu_var: number      // Novo: Ruído de silício do sensor
  cfa_grad: number      // Novo: Interpolação de cor (Bayer)
  ml_score: number      // Novo: Confiança bruta do modelo ViT/Swin
  fake_score: number    // Score matemático final da fusão híbrida (0-1)
  cmfd_features?: number // Novo: Quantidade de áreas de clonagem detectadas
  anatomy_score?: number // Novo: Score de aberração biométrica (0-1)
  absolute_trigger?: string | null // Gatilho que travou a decisão (T1)
  disqualified_tests?: string[] | null // Testes anulados por serem outliers

  // Detecção de Screenshot (Sprint 12)
  is_screenshot?: boolean
  requires_confirmation?: boolean
  screenshot_reason?: string | null

  // Visuais
  ela_heatmap?: string | null
  ela_heatmap_full: string | null // Data URI base64 pronto para tag <img>
  thumbnail: string | null // Miniatura leve (~3KB) para exibição no histórico

  // Fase 2: FFT com Hough + PRNU com Variância (Heatmaps visuais) (NOVO)
  fft_heatmap?: string | null
  fft_lines_count?: number
  prnu_heatmap?: string | null
  fft_origin?: number | null
  fft_tampering?: number | null

  // ELA dual-context
  ela_origin?: number | null
  ela_tampering?: number | null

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

  // Fase 3: Matriz 2D (Origem vs Integridade) (NOVO)
  source_score?: number | null
  classificacao_origem?: string | null
  tampering_score?: number | null
  classificacao_integridade?: string | null
  combined_verdict?: string | null
  combined_summary?: string | null
  dominant_signals?: string[] | null
  suppressed_signals?: string[] | null

  // Fase 5: Ferramentas Avançadas (Laplace + Rotation) (NOVO)
  laplace_var?: number | null
  laplace_anomaly_score?: number | null
  rotation_stress_score?: number | null
  export_like_score?: number | null

  // Fase 6: Análise Estatística (Sprint 13)
  stat_kurtosis?: number | null
  stat_skewness?: number | null
  stat_entropy?: number | null
  lbp_variance?: number | null
  known_ai_signature?: string | null

  // Screenshot intelligence / ROI
  screenshot_roi_applied?: boolean
  screenshot_roi_reason?: string | null

  // Sprint 14: Deepfake Detection
  deepfake_score?: number | null
  deepfake_signals?: string[] | null
  deepfake_face_detected?: boolean | null

  // Freemium
  upsell_message: string
  credits_remaining: number
  reports_remaining: number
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

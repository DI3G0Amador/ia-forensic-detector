import { useState } from 'react'
import { motion, type Variants, AnimatePresence } from 'framer-motion'
import type { AnalysisResponse } from '@/types/analysis'
import { ShieldAlert, ShieldCheck, HelpCircle, Zap, Activity, BarChart3, Maximize, Scissors, FileDown, ScanEye, Waves, MoveUpRight, Radar, ShieldOff, Crop, Sparkles, UserCog } from 'lucide-react'
import { DownloadModal } from './download-modal'

interface ResultCardProps {
  result: AnalysisResponse
  previewUrl: string
}

function getScoreColor(score: number) {
  if (score < 0.33) return 'var(--color-success)'
  if (score < 0.60) return 'var(--color-warning)'
  return 'var(--color-danger)'
}

function getClassificationStyle(classification: string, absoluteTrigger?: string | null) {
  const normalized = (classification || '').toLowerCase()
  if (!classification) {
    return { badge: 'badge-incerto', color: 'var(--color-warning)', icon: HelpCircle, label: 'Incerto' }
  }
  
  if (absoluteTrigger) {
    let label = classification
    if (absoluteTrigger === 'immunity') label = 'Real (Autenticidade de Hardware)'
    if (absoluteTrigger === 'anatomy') label = 'IA (Aberrações Biológicas)'
    if (absoluteTrigger === 'cmfd') label = 'IA (Clonagem/Photoshop Detectado)'
    if (absoluteTrigger === 'deepfake') label = 'Manipulação Facial (Face Swap)'
    
    return { 
      badge: 'badge-absolute', 
      color: absoluteTrigger === 'immunity' ? 'var(--color-success)' : 'var(--color-danger)', 
      icon: absoluteTrigger === 'immunity' ? ShieldCheck : ShieldAlert, 
      label 
    }
  }

  if (normalized.includes('photoshop') || normalized.includes('manipulação') || normalized.includes('editada')) {
    return { badge: 'badge-ia', color: 'var(--color-danger)', icon: Scissors, label: classification }
  }
  if (normalized.includes('ia')) {
    return { badge: 'badge-ia', color: 'var(--color-danger)', icon: ShieldAlert, label: classification }
  }
  if (normalized.includes('real') || normalized.includes('proveniência')) {
    return { badge: 'badge-real', color: 'var(--color-success)', icon: ShieldCheck, label: classification }
  }
  return { badge: 'badge-incerto', color: 'var(--color-warning)', icon: HelpCircle, label: classification || 'Incerto' }
}

function getCombinedVerdictStyle(verdict?: string | null) {
  if (!verdict) {
    return { color: 'var(--color-warning)', border: 'var(--color-warning)', badge: 'Leitura Matricial' }
  }

  if (verdict.includes('Origem IA')) {
    return { color: 'var(--color-danger)', border: 'var(--color-danger)', badge: 'Leitura Matricial' }
  }

  if (verdict.includes('Origem Incerta')) {
    return { color: 'var(--color-warning)', border: 'var(--color-warning)', badge: 'Leitura Matricial' }
  }

  if (verdict.includes('Manipulada') || verdict.includes('Edição')) {
    return { color: 'var(--color-warning)', border: 'var(--color-warning)', badge: 'Leitura Matricial' }
  }

  return { color: 'var(--color-success)', border: 'var(--color-success)', badge: 'Leitura Matricial' }
}

function DeepfakeSection({ result }: { result: AnalysisResponse }) {
  if (result.deepfake_score === undefined || (result.deepfake_score < 0.1 && !result.deepfake_face_detected)) return null
  
  const score = result.deepfake_score || 0
  const isHighRisk = score > 0.5
  
  return (
    <motion.div variants={itemVariants} className="card p-4 border-2" style={{ 
      borderColor: isHighRisk ? 'var(--color-danger)' : 'var(--color-warning)',
      background: `linear-gradient(135deg, ${isHighRisk ? 'rgba(220,38,38,0.12)' : 'rgba(245,158,11,0.08)'}, rgba(15,15,15,0.95))`
    }}>
      <div className="flex items-center justify-between flex-wrap gap-3">
        <div className="flex items-center gap-3">
          <UserCog className="w-5 h-5" style={{ color: isHighRisk ? 'var(--color-danger)' : 'var(--color-warning)' }} />
          <div>
            <h4 className="text-[0.72rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Detecção de Deepfake (Face Swap)</h4>
            <p className="text-sm font-semibold" style={{ color: isHighRisk ? 'var(--color-danger)' : 'var(--color-text-primary)' }}>
              Score: {(score * 100).toFixed(0)}%
            </p>
          </div>
        </div>
        {isHighRisk && (
          <span className="px-3 py-1 rounded-full text-[0.65rem] font-bold" style={{ 
            background: 'rgba(220,38,38,0.15)', 
            color: 'var(--color-danger)',
            border: '1px solid rgba(220,38,238,0.3)'
          }}>
            Face Swap Detectado
          </span>
        )}
      </div>
      {result.deepfake_signals && result.deepfake_signals.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-2">
          {result.deepfake_signals.map((signal, idx) => (
            <span key={idx} className="px-2 py-1 rounded text-[0.6rem] font-medium" style={{ 
              background: 'rgba(220,38,68,0.10)', 
              color: 'var(--color-danger)',
              border: '1px solid rgba(220,38,68,0.2)'
            }}>
              {signal}
            </span>
          ))}
        </div>
      )}
    </motion.div>
  )
}

const containerVariants: Variants = {
  hidden: { opacity: 0 },
  visible: {
    opacity: 1,
    transition: { staggerChildren: 0.1 }
  }
}

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 300, damping: 25 } }
}

function formatMetricValue(key: string, value: number): string {
  // Normalizar valores para exibição consistente
  if (key === 'ml_score' || key === 'ela_score' || key === 'laplace_anomaly_score' || 
      key === 'rotation_stress_score' || key === 'deepfake_score' || key === 'anatomy_score') {
    return (value * 100).toFixed(0) + '%'
  }
  if (key === 'prnu_var' || key === 'cfa_grad' || key === 'lbp_variance') {
    return value.toFixed(4)
  }
  if (key === 'ela_origin' || key === 'ela_tampering') {
    return (value * 100).toFixed(1) + '%'
  }
  return value.toFixed(2)
}

export function ResultCard({ result, previewUrl }: ResultCardProps) {
  const [isDownloadModalOpen, setIsDownloadModalOpen] = useState(false)
  const [activeTab, setActiveTab] = useState<'original' | 'ela' | 'prnu'>('original')
  
  const style = getClassificationStyle(result.classification, result.absolute_trigger)
  const combinedStyle = getCombinedVerdictStyle(result.combined_verdict)
  const Icon = style.icon

  // Calcular percentages reais dos scores principais para exibição
  const sourcePercent = ((result.source_score ?? result.ml_score ?? 0) * 100).toFixed(0)
  const tamperingPercent = ((result.tampering_score ?? result.ela_tampering ?? 0) * 100).toFixed(0)
  const fakePercent = ((result.fake_score ?? result.ia_probability_percent / 100) * 100).toFixed(0)

  const metrics = [
    {
      label: 'Nível ELA',
      value: formatMetricValue('ela_score', result.ela_score),
      icon: Zap,
      tooltip: 'Identifica "colagens" comparando a qualidade de compressão entre diferentes partes da imagem.',
    },
    {
      label: 'Ruído Físico',
      value: result.prnu_var.toFixed(4),
      icon: Activity,
      tooltip: 'O "DNA da Câmera". Fotos reais têm um ruído de sensor característico; imagens de IA são "lisas" demais.',
    },
    {
      label: 'Padrão CFA',
      value: result.cfa_grad.toFixed(4),
      icon: BarChart3,
      tooltip: 'Verifica se as cores seguem o padrão físico das lentes. Desvios aqui provam geração por computador.',
    },
    {
      label: 'Cérebro ML',
      value: formatMetricValue('ml_score', result.ml_score),
      icon: ShieldCheck,
      tooltip: 'Nosso cérebro neural que aprendeu a reconhecer as texturas artificiais que as IAs deixam pra trás.',
    },
  ]

  if (result.fft_lines_count !== undefined) {
    metrics.push({
      label: 'Grades FFT',
      value: result.fft_lines_count.toString(),
      icon: ScanEye,
      tooltip: 'Raio-X matemático que caça grades invisíveis deixadas por softwares de IA.',
    })
  }

  if (result.laplace_anomaly_score !== undefined) {
    metrics.push({
      label: 'Bordas',
      value: formatMetricValue('laplace_anomaly_score', result.laplace_anomaly_score),
      icon: Waves,
      tooltip: 'Analisa a nitidez das bordas. A IA tende a criar bordas artificialmente "duras" ou com processamento excessivo de contraste.',
    })
  }

  if (result.rotation_stress_score !== undefined) {
    metrics.push({
      label: 'Rotação',
      value: formatMetricValue('rotation_stress_score', result.rotation_stress_score),
      icon: MoveUpRight,
      tooltip: 'Detecta se partes da imagem foram giradas ou esticadas. É uma prova física de que a foto passou por um software de edição.',
    })
  }

  if (result.lbp_variance !== undefined) {
    metrics.push({
      label: 'DNA Estatístico',
      value: result.lbp_variance.toFixed(2),
      icon: Sparkles,
      tooltip: 'Analisa a micro-textura e a distribuição matemática dos pixels. IAs apresentam padrões de "limpeza" estatística não naturais.',
    })
  }

  if (result.deepfake_score !== undefined && result.deepfake_face_detected) {
    metrics.push({
      label: 'Face Swap',
      value: formatMetricValue('deepfake_score', result.deepfake_score),
      icon: UserCog,
      tooltip: 'Detecção de manipulação facial (deepfake/face swap). Analisa bordas, crominância e textura da face.',
    })
  }

  metrics.push({
    label: 'Dimensões',
    value: result.received_size,
    icon: Maximize,
    tooltip: 'Tamanho original da imagem em pixels.',
  })

  const tabs = [
    { id: 'original', label: 'Original', src: previewUrl || result.thumbnail || '', color: 'var(--color-text-primary)' },
    { id: 'ela', label: 'Espectro ELA', src: result.ela_heatmap_full || '', color: 'var(--color-warning)' },
    { id: 'prnu', label: 'Ruído PRNU', src: result.prnu_heatmap || '', color: 'var(--color-accent)' }
  ].filter(tab => tab.src) as { id: 'original' | 'ela' | 'prnu', label: string, src: string, color: string }[]

  const dominantSignals = result.dominant_signals || []
  const suppressedSignals = result.suppressed_signals || []
  const hasDecisionSignals = dominantSignals.length > 0 || suppressedSignals.length > 0

  const cleanDescription = result.classification_text.replace(/^Probabilidade de IA: [\d.]+% - /i, '')
  const matrixHeadline = result.combined_verdict || result.classification
  const matrixSummary = result.combined_summary || cleanDescription

  return (
    <motion.div className="space-y-6" variants={containerVariants} initial="hidden" animate="visible">
      <DeepfakeSection result={result} />

      {/* Header com Dual Gauge */}
      <motion.div variants={itemVariants} className="card p-6 md:p-8 bg-gradient-to-br from-[var(--color-bg-elevated)] to-[var(--color-bg-secondary)] border-b-2 border-accent-glow">
        <div className="flex flex-col md:flex-row items-center gap-10">
          <div className="flex gap-6 shrink-0">
            {/* Gauge de Origem (IA) */}
            <div className="flex flex-col items-center">
              <div className="relative">
                <svg width="120" height="120" className="-rotate-90">
                  <circle cx="60" cy="60" r="50" fill="none" stroke="var(--color-border-default)" strokeWidth="4" strokeOpacity="0.3" />
                  <circle
                    cx="60" cy="60" r="50" fill="none" stroke={getScoreColor(result.source_score || 0)} strokeWidth="5" strokeLinecap="round"
                    strokeDasharray={2 * Math.PI * 50} strokeDashoffset={2 * Math.PI * 50 - ((result.source_score || 0) * 2 * Math.PI * 50)}
                    className="gauge-circle"
                    style={{ filter: `drop-shadow(0 0 4px ${getScoreColor(result.source_score || 0)})` } as any}
                  />
                </svg>
                <div className="absolute inset-0 flex items-center justify-center flex-col">
                  <span className="text-xl font-bold" style={{ color: getScoreColor(result.source_score || 0) }}>{sourcePercent}%</span>
                </div>
              </div>
              <span className="text-[0.6rem] mt-2 font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Origem IA</span>
            </div>

            {/* Gauge de Integridade (Edição) */}
            <div className="flex flex-col items-center">
              <div className="relative">
                <svg width="120" height="120" className="-rotate-90">
                  <circle cx="60" cy="60" r="50" fill="none" stroke="var(--color-border-default)" strokeWidth="4" strokeOpacity="0.3" />
                  <circle
                    cx="60" cy="60" r="50" fill="none" stroke={getScoreColor(result.tampering_score || 0)} strokeWidth="5" strokeLinecap="round"
                    strokeDasharray={2 * Math.PI * 50} strokeDashoffset={2 * Math.PI * 50 - ((result.tampering_score || 0) * 2 * Math.PI * 50)}
                    className="gauge-circle"
                    style={{ filter: `drop-shadow(0 0 4px ${getScoreColor(result.tampering_score || 0)})` } as any}
                  />
                </svg>
                <div className="absolute inset-0 flex items-center justify-center flex-col">
                  <span className="text-xl font-bold" style={{ color: getScoreColor(result.tampering_score || 0) }}>{tamperingPercent}%</span>
                </div>
              </div>
              <span className="text-[0.6rem] mt-2 font-bold uppercase tracking-wider text-[var(--color-text-muted)]">Edição</span>
            </div>
          </div>

          <div className="flex-1 text-center md:text-left">
            <div className="flex flex-wrap items-center justify-center md:justify-start gap-4 mb-4">
              <div className="flex items-center gap-2">
                <Icon className="w-6 h-6" style={{ color: style.color }} />
                <span className={style.badge}>{style.label}</span>
              </div>
              {result.combined_verdict && (
                <div
                  className="px-3 py-1 rounded-full text-[0.65rem] font-bold border"
                  style={{
                    color: combinedStyle.color,
                    borderColor: combinedStyle.border,
                    background: `${combinedStyle.color}15`,
                  }}
                >
                  {combinedStyle.badge}: {result.combined_verdict}
                </div>
              )}
              <div className="hidden md:block w-px h-6 bg-white/10" />
              <div className={`px-3 py-1 rounded-full text-[0.65rem] font-bold border ${result.credit_used ? 'bg-amber-500/10 text-amber-500 border-amber-500/20' : 'bg-blue-500/10 text-blue-500 border-blue-500/20'}`}>
                {result.credit_message} ({result.credits_remaining} restantes)
              </div>
            </div>
            
            <p className="text-base font-medium mb-2 text-[var(--color-text-primary)]">Leitura Principal da Matriz 2D</p>
            <p className="text-lg font-semibold mb-2" style={{ color: combinedStyle.color }}>{matrixHeadline}</p>
            <p className="text-sm leading-relaxed text-[var(--color-text-secondary)] opacity-90">{matrixSummary}</p>
            {result.classification && result.classification !== matrixHeadline && (
              <p className="text-[0.72rem] mt-3 text-[var(--color-text-muted)]">
                Veredito operacional do motor: <span className="font-semibold text-[var(--color-text-primary)]">{result.classification}</span>
              </p>
            )}
          </div>
        </div>
      </motion.div>

      {/* Matriz 2D */}
      {(result.source_score !== undefined || result.tampering_score !== undefined) && (
        <motion.div variants={itemVariants} className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="card p-5 border-l-4" style={{ borderColor: (result.source_score || 0) > 0.65 ? 'var(--color-danger)' : (result.source_score || 0) < 0.35 ? 'var(--color-success)' : 'var(--color-warning)' }}>
            <h4 className="text-[0.65rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)] mb-1">Eixo de Origem</h4>
            <p className="text-lg font-bold">{result.classificacao_origem || 'Indefinida'}</p>
            <p className="text-sm text-[var(--color-text-muted)] mt-1">Score: {(result.source_score * 100).toFixed(1)}%</p>
          </div>
          <div className="card p-5 border-l-4" style={{ borderColor: (result.tampering_score || 0) > 0.60 ? 'var(--color-danger)' : (result.tampering_score || 0) < 0.30 ? 'var(--color-success)' : 'var(--color-warning)' }}>
            <h4 className="text-[0.65rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)] mb-1">Eixo de Integridade</h4>
            <p className="text-lg font-bold">{result.classificacao_integridade || 'Indefinida'}</p>
            <p className="text-sm text-[var(--color-text-muted)] mt-1">Score: {(result.tampering_score * 100).toFixed(1)}%</p>
          </div>
        </motion.div>
      )}

      {/* Sinais de decisão do motor */}
      {hasDecisionSignals && (
        <motion.div variants={itemVariants} className="grid grid-cols-1 xl:grid-cols-[1.2fr_0.8fr] gap-4">
          <div className="card p-5 border border-[var(--color-danger)]/25 bg-[linear-gradient(135deg,rgba(145,28,28,0.14),rgba(20,20,20,0.82))]">
            <div className="flex items-center gap-2 mb-3">
              <Radar className="w-4 h-4 text-[var(--color-danger)]" />
              <h4 className="text-[0.72rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)]">Sinais Dominantes</h4>
            </div>
            {dominantSignals.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {dominantSignals.map((signal) => (
                  <span
                    key={signal}
                    className="px-3 py-2 rounded-full text-[0.68rem] font-semibold border"
                    style={{
                      background: 'rgba(239,68,68,0.10)',
                      borderColor: 'rgba(239,68,68,0.25)',
                      color: 'var(--color-danger)',
                    }}
                  >
                    {signal.replaceAll('_', ' ')}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-[var(--color-text-muted)]">Nenhum sinal dominante destacado pelo motor.</p>
            )}
          </div>

          <div className="card p-5 border border-[var(--color-warning)]/20 bg-[linear-gradient(135deg,rgba(120,90,20,0.10),rgba(14,14,14,0.82))]">
            <div className="flex items-center gap-2 mb-3">
              <ShieldOff className="w-4 h-4 text-[var(--color-warning)]" />
              <h4 className="text-[0.72rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)]">Sinais Suprimidos</h4>
            </div>
            {suppressedSignals.length > 0 ? (
              <div className="flex flex-wrap gap-2">
                {suppressedSignals.map((signal) => (
                  <span
                    key={signal}
                    className="px-3 py-2 rounded-full text-[0.68rem] font-semibold border"
                    style={{
                      background: 'rgba(245,158,11,0.10)',
                      borderColor: 'rgba(245,158,11,0.22)',
                      color: 'var(--color-warning)',
                    }}
                  >
                    {signal.replaceAll('_', ' ')}
                  </span>
                ))}
              </div>
            ) : (
              <p className="text-sm text-[var(--color-text-muted)]">Nenhum sinal precisou ser anulado nesta análise.</p>
            )}
          </div>
        </motion.div>
      )}

      {/* Contexto especial de screenshot / ROI */}
      {(result.is_screenshot || result.screenshot_roi_applied) && (
        <motion.div variants={itemVariants} className="card p-5 border border-[var(--color-accent)]/25 bg-[linear-gradient(135deg,rgba(38,92,122,0.12),rgba(10,14,18,0.88))]">
          <div className="flex flex-wrap items-start gap-3 justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <Crop className="w-4 h-4 text-[var(--color-accent)]" />
                <h4 className="text-[0.72rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)]">Contexto de Evidência</h4>
              </div>
              {result.is_screenshot && (
                <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">
                  A imagem foi tratada como captura de tela. O motor reduziu a confiança de sinais físicos degradados e priorizou os sinais robustos ao contexto.
                </p>
              )}
            </div>
            {result.screenshot_roi_applied && (
              <div className="shrink-0 px-3 py-2 rounded-full border text-[0.68rem] font-semibold"
                style={{ background: 'rgba(0,180,255,0.10)', borderColor: 'rgba(0,180,255,0.25)', color: 'var(--color-accent)' }}>
                ROI aplicado: {result.screenshot_roi_reason || 'crop inteligente'}
              </div>
            )}
          </div>
        </motion.div>
      )}

      {/* Visualizador de Espectro (Fase 5) */}
      {tabs.length > 1 && (
        <motion.div variants={itemVariants} className="card p-0 overflow-hidden border-2 border-accent-glow">
          <div className="p-4 border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] flex items-center justify-between">
            <h3 className="text-sm font-semibold flex items-center gap-2">Visualizador de Espectro Forense</h3>
            <span className="text-[0.6rem] px-2 py-1 rounded bg-accent-glow text-accent font-bold border border-accent-strong uppercase tracking-tighter">Deep Analysis Mode</span>
          </div>
          <div className="flex flex-col">
            <div className="relative w-full aspect-video bg-black overflow-hidden group">
              <AnimatePresence mode="wait">
                <motion.img
                  key={activeTab}
                  src={tabs.find(t => t.id === activeTab)?.src}
                  initial={{ opacity: 0, scale: 1.05 }}
                  animate={{ opacity: 1, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.95 }}
                  transition={{ duration: 0.4 }}
                  className="w-full h-full object-contain"
                />
              </AnimatePresence>
              <div className="absolute bottom-4 left-4 bg-black/70 backdrop-blur-md px-3 py-1.5 rounded-md border border-white/10">
                <p className="text-[0.6rem] font-bold uppercase tracking-widest text-white/90">
                  Camada: <span style={{ color: tabs.find(t => t.id === activeTab)?.color }}>{tabs.find(t => t.id === activeTab)?.label}</span>
                </p>
              </div>
            </div>
            <div className="p-3 bg-[var(--color-bg-secondary)] border-t border-[var(--color-border-subtle)]">
              <div className="flex flex-wrap gap-2">
                {tabs.map(tab => (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`flex-1 py-2 text-[0.65rem] font-bold uppercase tracking-wider rounded-md border transition-all ${activeTab === tab.id ? 'opacity-100' : 'opacity-40 grayscale hover:opacity-100 hover:grayscale-0'}`}
                    style={{ color: tab.color, borderColor: activeTab === tab.id ? tab.color : 'transparent', background: activeTab === tab.id ? `${tab.color}15` : 'transparent' }}
                  >
                    {tab.label}
                  </button>
                ))}
              </div>
            </div>
          </div>
        </motion.div>
      )}

      {/* Métricas técnicas */}
      <motion.div variants={itemVariants} className="card p-6">
        <h3 className="text-sm font-semibold mb-4 text-[var(--color-text-secondary)]">Métricas Técnicas</h3>
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
          {metrics.map((m) => (
            <div key={m.label} className="metric-card">
              <div className="flex items-center gap-1.5 mb-1.5">
                <m.icon className="w-3.5 h-3.5" style={{ color: 'var(--color-accent)' }} />
                <span className="text-[0.65rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)]">{m.label}</span>
              </div>
              <p className="text-lg font-bold font-mono text-[var(--color-text-primary)]">{m.value}</p>
            </div>
          ))}
        </div>

        {(result.ela_origin !== undefined || result.fft_origin !== undefined || result.export_like_score !== undefined) && (
          <div className="mt-5 grid grid-cols-1 md:grid-cols-3 gap-3">
            {result.ela_origin !== undefined && (
              <div className="rounded-xl border p-4" style={{ borderColor: 'var(--color-border-subtle)', background: 'rgba(255,255,255,0.02)' }}>
                <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)] mb-1">ELA Origem / Edição</p>
                <p className="text-sm font-mono text-[var(--color-text-primary)]">
                  {(result.ela_origin * 100).toFixed(1)}% / {(result.ela_tampering * 100).toFixed(1)}%
                </p>
              </div>
            )}
            {result.fft_origin !== undefined && (
              <div className="rounded-xl border p-4" style={{ borderColor: 'var(--color-border-subtle)', background: 'rgba(255,255,255,0.02)' }}>
                <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)] mb-1">FFT Origem / Edição</p>
                <p className="text-sm font-mono text-[var(--color-text-primary)]">
                  {(result.fft_origin * 100).toFixed(1)}% / {(result.fft_tampering * 100).toFixed(1)}%
                </p>
              </div>
            )}
            {result.export_like_score !== undefined && result.export_like_score !== null && (
              <div className="rounded-xl border p-4" style={{ borderColor: 'var(--color-border-subtle)', background: 'rgba(255,255,255,0.02)' }}>
                <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)] mb-1">Export Prior</p>
                <p className="text-sm font-mono text-[var(--color-text-primary)]">
                  {(result.export_like_score * 100).toFixed(0)}%
                </p>
              </div>
            )}
          </div>
        )}
      </motion.div>

      {/* Laudo do Supervisor */}
      {result.supervisor_explanation && (
        <motion.div variants={itemVariants} className="card p-6 bg-[var(--color-bg-secondary)] border-l-4 border-accent">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-accent" /> Laudo Técnico (Supervisor IA)
          </h3>
          <p className="text-sm leading-relaxed text-[var(--color-text-secondary)]">{result.supervisor_explanation}</p>
          {result.supervisor_confidence && (
            <p className="text-[0.6rem] mt-3 font-mono text-[var(--color-text-muted)] text-right">Confiança do Laudo: {result.supervisor_confidence}%</p>
          )}
          {result.supervisor_justification && (
            <div className="mt-4 pt-4 border-t border-[var(--color-border-subtle)]">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles className="w-4 h-4 text-[var(--color-accent)]" />
                <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)]">Justificativa Técnica</p>
              </div>
              <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">{result.supervisor_justification}</p>
            </div>
          )}
        </motion.div>
      )}

      {/* Upsell */}
      <motion.div variants={itemVariants} className="card p-6 text-center border-accent-strong bg-gradient-to-br from-[rgba(201,168,76,0.1)] to-[rgba(10,10,10,0.9)]">
        <h4 className="text-lg font-bold mb-2 text-transparent bg-clip-text" style={{ backgroundImage: 'var(--gradient-accent)' }}>Desbloqueie o Laudo Completo</h4>
        <p className="text-sm text-[var(--color-text-secondary)] mb-5">Obtenha o PDF Premium para provas legais e análises profundas de cada Agente Especialista.</p>
        <button onClick={() => setIsDownloadModalOpen(true)} className="btn-primary mx-auto flex items-center gap-2">
          <FileDown className="w-4 h-4" /> {(result.reports_remaining ?? 0) > 0 ? 'Baixar Laudo Técnico' : 'Obter Laudo Premium (R$ 49,90)'}
        </button>
      </motion.div>

      <DownloadModal isOpen={isDownloadModalOpen} onClose={() => setIsDownloadModalOpen(false)} analysisId={result.analysis_id || ''} plan={result.plan || 'free'} reportsRemaining={result.reports_remaining || 0} />
    </motion.div>
  )
}
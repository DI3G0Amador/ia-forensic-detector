import { useState } from 'react'
import { motion, type Variants, AnimatePresence } from 'framer-motion'
import type { AnalysisResponse } from '@/types/analysis'
import { ShieldAlert, ShieldCheck, HelpCircle, Zap, Activity, BarChart3, Scissors, FileDown, ScanEye, Waves, MoveUpRight, Radar, ShieldOff, Crop, Sparkles, UserCog } from 'lucide-react'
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

function getPercentColor(percent: number) {
  return getScoreColor(percent / 100)
}

function getClassificationStyle(classification: string, absoluteTrigger?: string | null, combinedVerdict?: string | null) {
  const normalized = (classification || '').toLowerCase()
  const combined = (combinedVerdict || '').toLowerCase()
  if (!classification) {
    return { badge: 'badge-incerto', seal: 'seal-warning', color: 'var(--color-warning)', icon: HelpCircle, label: 'Incerto' }
  }
  
  if (absoluteTrigger) {
    let label = classification
    let seal = 'seal-ia'
    if (absoluteTrigger === 'immunity') {
      label = 'Real (Hardware)'
      seal = 'seal-real'
    } else if (absoluteTrigger === 'anatomy') {
      label = 'IA (Biométrico)'
      seal = 'seal-ia'
    } else if (absoluteTrigger === 'cmfd') {
      label = 'IA (Clonagem)'
      seal = 'seal-ia'
    } else if (absoluteTrigger === 'deepfake') {
      label = 'Manipulação Facial'
      seal = 'seal-deepfake'
    }
    
    return { 
      badge: 'badge-absolute', 
      seal,
      color: absoluteTrigger === 'immunity' ? 'var(--color-success)' : 'var(--color-danger)', 
      icon: absoluteTrigger === 'immunity' ? ShieldCheck : ShieldAlert, 
      label 
    }
  }

  if (normalized.includes('photoshop') || normalized.includes('manipulação') || normalized.includes('editada')) {
    return { badge: 'badge-ia', seal: 'seal-warning', color: 'var(--color-warning)', icon: Scissors, label: classification }
  }

  // Para evitar confusão visual, leituras reais/intactas usam sempre selo azul de imagem real.
  if (combined === 'origem incerta + intacta') {
    return { badge: 'badge-real', seal: 'seal-real', color: 'var(--color-success)', icon: ShieldCheck, label: 'Imagem Real' }
  }

  if (normalized.includes('ia')) {
    return { badge: 'badge-ia', seal: 'seal-ia', color: 'var(--color-danger)', icon: ShieldAlert, label: classification }
  }
  if (normalized.includes('real') || normalized.includes('proveniência')) {
    return { badge: 'badge-real', seal: 'seal-real', color: 'var(--color-success)', icon: ShieldCheck, label: 'Imagem Real' }
  }
  return { badge: 'badge-incerto', seal: 'seal-warning', color: 'var(--color-warning)', icon: HelpCircle, label: classification || 'Incerto' }
}

function DeepfakeSection({ result }: { result: AnalysisResponse }) {
  if (result.deepfake_score == null || (result.deepfake_score < 0.1 && !result.deepfake_face_detected)) return null
  
  const score = result.deepfake_score ?? 0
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

function splitSupervisorReport(
  explanation?: string | null,
  justification?: string | null,
  simpleFallback?: string | null,
) {
  const text = (explanation || '').trim()
  const lower = text.toLowerCase()

  const idxConclusion = lower.indexOf('conclusão pericial:')
  const idxTechnical = lower.indexOf('fundamentação técnica:')
  const idxSimple = lower.indexOf('em linguagem simples:')

  if (idxConclusion >= 0 || idxTechnical >= 0 || idxSimple >= 0) {
    const endConclusion = [idxTechnical, idxSimple].filter(i => i >= 0).sort((a, b) => a - b)[0] ?? text.length
    const endTechnical = [idxSimple].filter(i => i >= 0).sort((a, b) => a - b)[0] ?? text.length

    const conclusion = idxConclusion >= 0
      ? text.slice(idxConclusion + 'Conclusão pericial:'.length, endConclusion).trim()
      : ''
    const technical = idxTechnical >= 0
      ? text.slice(idxTechnical + 'Fundamentação técnica:'.length, endTechnical).trim()
      : ''
    const simple = idxSimple >= 0
      ? text.slice(idxSimple + 'Em linguagem simples:'.length).trim()
      : ''

    return {
      conclusion: conclusion || text,
      technical: technical || (justification || ''),
      simple: simple || (simpleFallback || ''),
    }
  }

  return {
    conclusion: text,
    technical: (justification || '').trim(),
    simple: (simpleFallback || '').trim(),
  }
}

export function ResultCard({ result, previewUrl }: ResultCardProps) {
  const [isDownloadModalOpen, setIsDownloadModalOpen] = useState(false)
  const [activeTab, setActiveTab] = useState<'original' | 'ela' | 'prnu'>('original')
  
  const style = getClassificationStyle(result.classification, result.absolute_trigger, result.combined_verdict)
  const probabilityColor = getPercentColor(result.ia_probability_percent)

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
      value: formatMetricValue('laplace_anomaly_score', result.laplace_anomaly_score ?? 0),
      icon: Waves,
      tooltip: 'Analisa a nitidez das bordas. A IA tende a criar bordas artificialmente "duras" ou com processamento excessivo de contraste.',
    })
  }

  if (result.rotation_stress_score !== undefined) {
    metrics.push({
      label: 'Rotação',
      value: formatMetricValue('rotation_stress_score', result.rotation_stress_score ?? 0),
      icon: MoveUpRight,
      tooltip: 'Detecta se partes da imagem foram giradas ou esticadas. É uma prova física de que a foto passou por um software de edição.',
    })
  }

  if (result.lbp_variance !== undefined) {
    metrics.push({
      label: 'DNA Estatístico',
      value: (result.lbp_variance ?? 0).toFixed(2),
      icon: Sparkles,
      tooltip: 'Analisa a micro-textura e a distribuição matemática dos pixels. IAs apresentam padrões de "limpeza" estatística não naturais.',
    })
  }

  if (result.deepfake_score !== undefined && result.deepfake_face_detected) {
    metrics.push({
      label: 'Face Swap',
      value: formatMetricValue('deepfake_score', result.deepfake_score ?? 0),
      icon: UserCog,
      tooltip: 'Detecção de manipulação facial (deepfake/face swap). Analisa bordas, crominância e textura da face.',
    })
  }

  // metrics.push({ label: 'Dimensões', value: result.received_size, ... }) - Removido por solicitação do usuário

  const tabs = [
    { id: 'original', label: 'Original', src: previewUrl || result.thumbnail || '', color: 'var(--color-text-primary)' },
    { id: 'ela', label: 'Espectro ELA', src: result.ela_heatmap_full || '', color: 'var(--color-warning)' },
    { id: 'prnu', label: 'Ruído PRNU', src: result.prnu_heatmap || '', color: 'var(--color-accent)' }
  ].filter(tab => tab.src) as { id: 'original' | 'ela' | 'prnu', label: string, src: string, color: string }[]

  const dominantSignals = result.dominant_signals || []
  const suppressedSignals = result.suppressed_signals || []
  const hasDecisionSignals = dominantSignals.length > 0 || suppressedSignals.length > 0

  const cleanDescription = result.classification_text.replace(/^Probabilidade de IA: [\d.]+% - /i, '')
  const isRealPresentation = style.seal === 'seal-real'
  const matrixHeadline = isRealPresentation ? style.label : (result.combined_verdict || result.classification)
  const matrixSummary = result.combined_summary || cleanDescription
  const reportSections = splitSupervisorReport(
    result.supervisor_explanation,
    result.supervisor_justification,
    matrixSummary,
  )

  return (
    <motion.div className="space-y-6" variants={containerVariants} initial="hidden" animate="visible">
      <DeepfakeSection result={result} />

      {/* Slim Horizontal Header */}
      <motion.div variants={itemVariants} className="card p-4 md:p-6 bg-gradient-to-br from-[var(--color-bg-elevated)] to-[var(--color-bg-secondary)] border-b-2 border-accent-glow">
        <div className="flex flex-col md:flex-row items-center gap-6 md:gap-10">
          {/* Compact Accurracy Gauge */}
          <div className="relative w-28 h-28 shrink-0 flex items-center justify-center">
            {/* Subtle radial glow to replace the square look */}
            <div className="absolute inset-[18%] rounded-full blur-xl" style={{ background: probabilityColor, opacity: 0.08 }} />
            
            <svg className="w-24 h-24 rotate-[-90deg] relative z-10">
              <circle cx="48" cy="48" r="42" fill="none" stroke="rgba(255,255,255,0.03)" strokeWidth="6" />
              <motion.circle
                cx="48" cy="48" r="42" fill="none" stroke={probabilityColor} strokeWidth="8"
                strokeDasharray={263.89} initial={{ strokeDashoffset: 263.89 }}
                animate={{ strokeDashoffset: 263.89 - (263.89 * (result.ia_probability_percent / 100)) }}
                transition={{ duration: 1.5, ease: "easeOut" }}
                strokeLinecap="round"
                style={{ filter: `drop-shadow(0 0 4px ${probabilityColor})` }}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center z-20">
              <span className="text-2xl font-black tracking-tighter" style={{ color: probabilityColor }}>
                {result.ia_probability_percent.toFixed(0)}%
              </span>
            </div>
          </div>

          <div className="flex-1 text-center md:text-left">
            <div className="flex flex-wrap items-center justify-center md:justify-start gap-3 mb-2">
              <div className={`forensic-seal ${style.seal}`} style={{ padding: '0.4rem 1rem', fontSize: '0.7rem' }}>
                <style.icon className="w-4 h-4" />
                <span>{style.label}</span>
              </div>
              <div className={`px-3 py-1 rounded-full text-[0.6rem] font-bold border flex items-center gap-2 ${result.credit_used ? 'bg-amber-500/10 text-amber-500 border-amber-500/20 shadow-[0_0_10px_rgba(245,158,11,0.1)]' : 'bg-blue-500/10 text-blue-500 border-blue-500/20'}`}>
                <Zap className="w-3 h-3" />
                <span>{result.credit_message}</span>
                {result.credits_remaining !== undefined && (
                  <span className="opacity-60 border-l border-current pl-2 ml-1">Saldo: {result.credits_remaining}</span>
                )}
              </div>
            </div>

            <h2 className="text-2xl font-black tracking-tight mb-1 uppercase" style={{ color: style.color }}>{matrixHeadline}</h2>
            <p className="text-sm leading-relaxed text-[var(--color-text-secondary)] font-medium max-w-3xl line-clamp-2 md:line-clamp-none">{matrixSummary}</p>
          </div>
        </div>
      </motion.div>

      {/* Main Split Grid (Desktop) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left Column: Spectral Viewer */}
        <div className="space-y-6">
          <motion.div variants={itemVariants} className="card p-0 overflow-hidden border-2 border-accent-glow h-full">
            <div className="p-4 border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-elevated)] flex items-center justify-between">
              <h3 className="text-sm font-semibold flex items-center gap-2">Visualizador de Espectro Forense</h3>
              <span className="text-[0.6rem] px-2 py-1 rounded bg-accent-glow text-accent font-bold border border-accent-strong uppercase tracking-tighter">Análise de Camadas</span>
            </div>
            <div className="flex flex-col">
              <div className="relative w-full aspect-video bg-black overflow-hidden group">
                <AnimatePresence mode="wait">
                  <motion.img
                    key={activeTab}
                    src={tabs.find(t => t.id === activeTab)?.src}
                    initial={{ opacity: 0, scale: 1.02 }}
                    animate={{ opacity: 1, scale: 1 }}
                    exit={{ opacity: 0, scale: 0.98 }}
                    transition={{ duration: 0.3 }}
                    className="w-full h-full object-contain"
                  />
                </AnimatePresence>
              </div>
              <div className="p-6 bg-[rgba(10,10,10,0.6)] backdrop-blur-sm border-t border-white/5 mt-auto">
                <div className="flex flex-wrap gap-2 justify-center">
                  {tabs.map(tab => (
                    <button
                      key={tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`px-4 py-2 text-[0.6rem] font-bold uppercase tracking-widest rounded-lg border transition-all duration-300 ${activeTab === tab.id ? 'opacity-100' : 'opacity-40 grayscale hover:opacity-100 hover:grayscale-0'}`}
                      style={{ 
                        color: tab.color, 
                        borderColor: activeTab === tab.id ? tab.color : 'rgba(255,255,255,0.05)', 
                        background: activeTab === tab.id ? `${tab.color}15` : 'rgba(255,255,255,0.02)',
                        boxShadow: activeTab === tab.id ? `0 0 15px ${tab.color}20` : 'none'
                      }}
                    >
                      {tab.label}
                    </button>
                  ))}
                </div>
              </div>
            </div>
          </motion.div>
        </div>

        {/* Right Column: Technical Metrics */}
        <div className="space-y-6">
          <motion.div variants={itemVariants} className="card p-6 h-full">
            <h3 className="text-sm font-semibold mb-6 text-[var(--color-text-secondary)] flex items-center gap-2">
              <Activity className="w-4 h-4" /> Métricas Técnicas por Agente
            </h3>
            <div className="grid grid-cols-2 gap-3">
              {metrics.map((m) => (
                <div key={m.label} className="metric-card p-4 hover:bg-white/[0.02] transition-colors border-white/[0.03]">
                  <div className="flex items-center gap-2 mb-2">
                    <div className="p-1.5 rounded bg-white/5">
                      <m.icon className="w-4 h-4" style={{ color: 'var(--color-accent)' }} />
                    </div>
                    <span className="text-[0.65rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)] line-clamp-1">{m.label}</span>
                  </div>
                  <p className="text-xl font-black tracking-tight" style={{ color: m.value.includes('%') ? 'var(--color-text-primary)' : 'var(--color-accent)' }}>
                    {m.value}
                  </p>
                </div>
              ))}
            </div>
          </motion.div>
        </div>
      </div>

      {/* Sinais de decisão do motor */}
      {hasDecisionSignals && (
        <motion.div variants={itemVariants} className="grid grid-cols-1 lg:grid-cols-2 gap-6">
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

      {/* Laudo do Supervisor */}
      {result.supervisor_explanation && (
        <motion.div variants={itemVariants} className="card p-6 bg-[var(--color-bg-secondary)] border-l-4 border-accent">
          <h3 className="text-sm font-semibold mb-3 flex items-center gap-2">
            <ShieldCheck className="w-5 h-5 text-accent" /> Laudo Técnico (Supervisor IA)
          </h3>
          <div className="space-y-4">
            <div className="rounded-xl border p-4" style={{ borderColor: 'var(--color-border-subtle)', background: 'rgba(255,255,255,0.02)' }}>
              <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)] mb-2">Conclusão Pericial</p>
              <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">{reportSections.conclusion}</p>
            </div>

            {reportSections.technical && (
              <div className="rounded-xl border p-4" style={{ borderColor: 'var(--color-border-subtle)', background: 'rgba(255,255,255,0.02)' }}>
                <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)] mb-2">Fundamentação Técnica</p>
                <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">{reportSections.technical}</p>
              </div>
            )}

            {reportSections.simple && (
              <div className="rounded-xl border p-4" style={{ borderColor: 'rgba(0,180,255,0.25)', background: 'rgba(0,180,255,0.06)' }}>
                <p className="text-[0.62rem] font-bold uppercase tracking-[0.22em] text-[var(--color-text-muted)] mb-2">Em Linguagem Simples</p>
                <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">{reportSections.simple}</p>
              </div>
            )}
          </div>
          {result.supervisor_confidence && (
            <p className="text-[0.6rem] mt-3 font-mono text-[var(--color-text-muted)] text-right">Confiança do Laudo: {result.supervisor_confidence}%</p>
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

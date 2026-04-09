import { useState } from 'react'
import { motion, type Variants, AnimatePresence } from 'framer-motion'
import type { AnalysisResponse } from '@/types/analysis'
import { ShieldAlert, ShieldCheck, HelpCircle, Zap, Activity, BarChart3, Maximize, Info, Scissors, FileDown, Lock, Fingerprint, ScanEye, Layers, Target, Waves, MoveUpRight } from 'lucide-react'
import { DownloadModal } from './download-modal'

interface ResultCardProps {
  result: AnalysisResponse
  previewUrl: string
}

function getClassificationStyle(classification: string, absoluteTrigger?: string | null) {
  if (!classification) {
    return { badge: 'badge-incerto', color: 'var(--color-warning)', icon: HelpCircle, label: 'Incerto' }
  }
  
  if (absoluteTrigger) {
    let label = classification
    if (absoluteTrigger === 'immunity') label = '🛡️ Real (Autenticidade de Hardware)'
    if (absoluteTrigger === 'anatomy') label = '🧬 IA (Aberrações Biológicas)'
    if (absoluteTrigger === 'cmfd') label = '✂️ IA (Clonagem/Photoshop Detectado)'
    
    return { 
      badge: 'badge-absolute', 
      color: absoluteTrigger === 'immunity' ? 'var(--color-success)' : 'var(--color-danger)', 
      icon: absoluteTrigger === 'immunity' ? ShieldCheck : ShieldAlert, 
      label 
    }
  }

  if (classification.includes('Photoshop') || classification.includes('Manipulação')) {
    return { badge: 'badge-ia', color: 'var(--color-danger)', icon: Scissors, label: classification }
  }
  if (classification.includes('IA')) {
    return { badge: 'badge-ia', color: 'var(--color-danger)', icon: ShieldAlert, label: classification }
  }
  if (classification.includes('real')) {
    return { badge: 'badge-real', color: 'var(--color-success)', icon: ShieldCheck, label: classification }
  }
  return { badge: 'badge-incerto', color: 'var(--color-warning)', icon: HelpCircle, label: classification || 'Incerto' }
}

function Tooltip({ text }: { text: string }) {
  return (
    <span className="tooltip-wrapper ml-1">
      <Info className="w-3.5 h-3.5" style={{ color: 'var(--color-text-muted)' }} />
      <span className="tooltip-content">{text}</span>
    </span>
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

export function ResultCard({ result, previewUrl }: ResultCardProps) {
  const [isDownloadModalOpen, setIsDownloadModalOpen] = useState(false)
  const [activeTab, setActiveTab] = useState<'original' | 'ela' | 'fft' | 'prnu'>('original')
  
  const style = getClassificationStyle(result.classification, result.absolute_trigger)
  const Icon = style.icon
  const percentage = result.ia_probability_percent

  const radius = 70
  const circumference = 2 * Math.PI * radius
  const progress = (percentage / 100) * circumference

  const metrics = [
    {
      label: 'ELA Score',
      value: result.ela_score.toFixed(2),
      icon: Zap,
      tooltip: 'Error Level Analysis — Detecta diferenças nos níveis de compressão JPEG. Imagens editadas ou geradas por IA apresentam inconsistências na compressão.',
    },
    {
      label: 'PRNU Var',
      value: result.prnu_var.toFixed(4),
      icon: Activity,
      tooltip: 'Photo Response Non-Uniformity — Analisa o ruído microscópico de silício do sensor. Câmeras reais deixam uma "assinatura" fixa na imagem.',
    },
    {
      label: 'CFA Grad',
      value: result.cfa_grad.toFixed(4),
      icon: BarChart3,
      tooltip: 'Color Filter Array — Verifica o padrão de interpolação Bayer. Sensores reais usam grades de cores específicas.',
    },
    {
      label: 'ML Model',
      value: result.ml_score.toFixed(2),
      icon: ShieldCheck,
      tooltip: 'Confiança do Modelo ViT — Inferência profunda da rede neural vision transformer calibrada especificamente para este sistema.',
    },
  ]

  if (result.fft_lines_count !== undefined) {
    metrics.push({
      label: 'FFT Lines',
      value: result.fft_lines_count.toString(),
      icon: ScanEye,
      tooltip: 'Detecta padrões geométricos e grades invisíveis. Linhas retas no espectro são prova física de geração por IA.',
    })
  }

  if (result.laplace_anomaly_score !== undefined) {
    metrics.push({
      label: 'Laplace Edge',
      value: (result.laplace_anomaly_score || 0).toFixed(2),
      icon: Waves,
      tooltip: 'Variância do Laplaciano — Detecta anomalias de borda. IAs costumam ter bordas com over-sharpening artificial.',
    })
  }

  if (result.rotation_stress_score !== undefined) {
    metrics.push({
      label: 'Rotation',
      value: (result.rotation_stress_score || 0).toFixed(2),
      icon: MoveUpRight,
      tooltip: 'Rotation Stress — Detecta se partes da imagem foram giradas ou redimensionadas via software.',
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
    { id: 'fft', label: 'Frequência FFT', src: result.fft_heatmap || '', color: 'var(--color-danger)' },
    { id: 'prnu', label: 'Ruído PRNU', src: result.prnu_heatmap || '', color: 'var(--color-accent)' }
  ].filter(tab => tab.src) as { id: 'original' | 'ela' | 'fft' | 'prnu', label: string, src: string, color: string }[]

  return (
    <motion.div className="space-y-6" variants={containerVariants} initial="hidden" animate="visible">
      {/* Gauge principal */}
      <motion.div variants={itemVariants} className="card p-8">
        <div className="flex flex-col md:flex-row items-center gap-8">
          <div className="relative shrink-0">
            <svg width="180" height="180" className="-rotate-90">
              <circle cx="90" cy="90" r={radius} fill="none" stroke="var(--color-border-default)" strokeWidth="6" strokeOpacity="0.5" />
              <circle
                cx="90" cy="90" r={radius} fill="none" stroke={style.color} strokeWidth="7" strokeLinecap="round"
                strokeDasharray={circumference} strokeDashoffset={circumference - progress}
                className="gauge-circle"
                style={{ '--gauge-circumference': circumference, '--gauge-offset': circumference - progress, filter: `drop-shadow(0 0 6px ${style.color})` } as any}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-4xl font-bold tracking-tight" style={{ color: style.color }}>{percentage.toFixed(1)}%</span>
              <span className="text-[0.65rem] mt-1 font-medium tracking-wider uppercase text-[var(--color-text-muted)]">probabilidade IA</span>
            </div>
          </div>
          <div className="flex-1 text-center md:text-left">
            <div className="flex items-center justify-center md:justify-start gap-3 mb-4">
              <Icon className="w-7 h-7" style={{ color: style.color }} />
              <span className={style.badge} style={{ fontSize: '0.8rem', padding: '0.35rem 1rem' }}>{style.label}</span>
            </div>
            <p className="text-sm leading-relaxed mb-5" style={{ color: 'var(--color-text-secondary)' }}>{result.classification_text}</p>
            <div className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-medium" style={{ background: result.credit_used ? 'var(--color-warning-glow)' : 'var(--color-success-glow)', color: result.credit_used ? 'var(--color-warning)' : 'var(--color-success)', border: `1px solid ${result.credit_used ? 'rgba(245,158,11,0.2)' : 'rgba(0,180,255,0.2)'}` }}>
              {result.credit_message} — {result.credits_remaining} créditos restantes
            </div>
          </div>
        </div>
      </motion.div>

      {/* Matriz 2D */}
      {(result.source_score !== undefined || result.tampering_score !== undefined) && (
        <motion.div variants={itemVariants} className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="card p-5 border-l-4" style={{ borderColor: (result.source_score || 0) > 0.65 ? 'var(--color-danger)' : (result.source_score || 0) < 0.35 ? 'var(--color-success)' : 'var(--color-warning)' }}>
            <h4 className="text-[0.65rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)] mb-1">Eixo de Origem</h4>
            <p className="text-lg font-bold">{result.classificacao_origem || 'Indefinida'}</p>
          </div>
          <div className="card p-5 border-l-4" style={{ borderColor: (result.tampering_score || 0) > 0.60 ? 'var(--color-danger)' : (result.tampering_score || 0) < 0.30 ? 'var(--color-success)' : 'var(--color-warning)' }}>
            <h4 className="text-[0.65rem] font-bold uppercase tracking-wider text-[var(--color-text-muted)] mb-1">Eixo de Integridade</h4>
            <p className="text-lg font-bold">{result.classificacao_integridade || 'Indefinida'}</p>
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

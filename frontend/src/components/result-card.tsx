import { useState } from 'react'
import { motion, type Variants } from 'framer-motion'
import type { AnalysisResponse } from '@/types/analysis'
import { ShieldAlert, ShieldCheck, HelpCircle, Zap, Activity, BarChart3, Maximize, Info, Scissors, FileDown, Lock, Fingerprint, ScanEye, Layers, Target, Waves, MoveUpRight } from 'lucide-react'
import { DownloadModal } from './download-modal'

interface ResultCardProps {
  result: AnalysisResponse
  previewUrl: string
}

type AgentDirection = 'ia' | 'real' | 'neutral'

function getAgentDirection(score: number): AgentDirection {
  if (score > 0.55) return 'ia'
  if (score < 0.45) return 'real'
  return 'neutral'
}

function getAgentWeight(agentName: string): { label: 'Alto' | 'Médio' | 'Contextual'; score: number } {
  const n = agentName.toLowerCase()
  if (n.includes('manager')) return { label: 'Alto', score: 3 }
  if (n.includes('vit') || n.includes('ela')) return { label: 'Alto', score: 3 }
  if (n.includes('noise') || n.includes('fft')) return { label: 'Médio', score: 2 }
  return { label: 'Contextual', score: 1 }
}

function getSignalText(direction: AgentDirection, isCloningAgent: boolean): string {
  if (isCloningAgent) {
    if (direction === 'ia') return 'Sinal: edição detectada'
    if (direction === 'real') return 'Sinal: sem edição detectada'
    return 'Sinal: inconclusivo'
  }

  if (direction === 'ia') return 'Sinal: pró-IA'
  if (direction === 'real') return 'Sinal: pró-real'
  return 'Sinal: inconclusivo'
}

function getAgentDescription(name: string) {
  const n = name.toLowerCase()
  if (n.includes('manager')) return 'Avalia a coesão geral dos dados antes da investigação profunda.'
  if (n.includes('metadata')) return 'Inspeciona assinaturas ocultas e C2PA de softwares de IA.'
  if (n.includes('vit')) return 'Rede neural calibrada para reconhecer padrões artificiais invisíveis.'
  if (n.includes('ela')) return 'Detecta inconsistências microscópicas no nível de compressão JPEG.'
  if (n.includes('cloning') || n.includes('copy')) return 'Rastreia vetores geométricos para achar áreas recortadas e coladas.'
  if (n.includes('anatomy') || n.includes('facial') || n.includes('biometric')) return 'Analisa pupilas, íris e anatomia facial em busca de distorções biológicas.'
  if (n.includes('noise') || n.includes('fft')) return 'Analisa a granulação do silício do sensor e refração da luz.'
  return 'Especialista em detecção de manipulação.'
}

function getDecisiveReason(result: AnalysisResponse): string {
  if (result.absolute_trigger === 'immunity') return 'Selo de autenticidade de hardware detectado (prova absoluta de foto real).'
  if (result.absolute_trigger === 'cmfd') return 'Clonagem/edição detectada por análise geométrica de pixels (prova absoluta de edição).'
  if (result.absolute_trigger === 'anatomy') return 'Aberração biométrica severa detectada (prova absoluta de geração por IA).'
  if (result.fake_score >= 0.55) return `Score final acima do limiar técnico de IA (${result.fake_score.toFixed(3)} >= 0.55).`
  if (result.fake_score <= 0.42) return `Score final abaixo do limiar técnico de real (${result.fake_score.toFixed(3)} <= 0.42).`
  return `Score final em zona cinza (${result.fake_score.toFixed(3)}), com decisão por combinação ponderada dos sinais.`
}

function getClassificationStyle(classification: string, absoluteTrigger?: string | null) {
  if (!classification) {
    return { badge: 'badge-incerto', color: 'var(--color-warning)', icon: HelpCircle, label: 'Incerto' }
  }
  
  // Caso de Prova Absoluta (Sprint 9)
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

/** Tooltip educacional inline */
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
    transition: {
      staggerChildren: 0.1
    }
  }
}

const itemVariants: Variants = {
  hidden: { opacity: 0, y: 20 },
  visible: { opacity: 1, y: 0, transition: { type: "spring", stiffness: 300, damping: 25 } }
}

export function ResultCard({ result, previewUrl }: ResultCardProps) {
  const [isDownloadModalOpen, setIsDownloadModalOpen] = useState(false)
  const style = getClassificationStyle(result.classification, result.absolute_trigger)
  const Icon = style.icon
  const percentage = result.ia_probability_percent
  const reports = result.agent_reports ?? []
  const signals = reports.map((agent) => {
    const isCloningAgent = agent.agent_name.includes('Cloning') || agent.agent_name.includes('CMFD')
    const direction = getAgentDirection(agent.score)
    const weight = getAgentWeight(agent.agent_name)
    return { agent, isCloningAgent, direction, weight }
  })

  const summary = signals.reduce(
    (acc, item) => {
      if (item.direction === 'ia') {
        acc.ia += 1
        acc.iaWeight += item.weight.score
      } else if (item.direction === 'real') {
        acc.real += 1
        acc.realWeight += item.weight.score
      } else {
        acc.neutral += 1
      }
      return acc
    },
    { ia: 0, real: 0, neutral: 0, iaWeight: 0, realWeight: 0 },
  )

  const mixedSignals = summary.ia > 0 && summary.real > 0

  // SVG gauge variables
  const radius = 70
  const circumference = 2 * Math.PI * radius
  const progress = (percentage / 100) * circumference

  const metrics = [
    {
      label: 'ELA Score',
      value: result.ela_score.toFixed(2),
      icon: Zap,
      tooltip: 'Error Level Analysis — Detecta diferenças nos níveis de compressão JPEG. Imagens editadas ou geradas por IA apresentam inconsistências na compressão. Score > 0.8 indica alta probabilidade de manipulação.',
    },
    {
      label: 'PRNU Var',
      value: result.prnu_var.toFixed(4),
      icon: Activity,
      tooltip: 'Photo Response Non-Uniformity — Analisa o ruído microscópico de silício do sensor. Câmeras reais deixam uma "assinatura" fixa na imagem. Imagens geradas ou editadas quebram esse padrão ou possuem ruído sintético uniforme.',
    },
    {
      label: 'CFA Grad',
      value: result.cfa_grad.toFixed(4),
      icon: BarChart3,
      tooltip: 'Color Filter Array — Verifica o padrão de interpolação Bayer. Sensores reais usam grades de cores específicas. Geradores de IA falham ao replicar a microestrutura de interpolação perfeita de um sensor físico.',
    },
    {
      label: 'ML Model',
      value: result.ml_score.toFixed(2),
      icon: ShieldCheck,
      tooltip: 'Confiança do Modelo ViT — Inferência profunda da rede neural vision transformer calibrada especificamente para este sistema. Representa a confiança bruta do modelo na classificação.',
    },
  ]

  // Métricas Adicionais (Sprint 8-10)
  if (result.anatomy_score !== undefined) {
    metrics.push({
      label: 'Bioscore',
      value: result.anatomy_score.toFixed(2),
      icon: Activity,
      tooltip: 'Biometria Ocular — Detecta assimetrias pupilares e distorções anatômicas. Scores elevados indicam alucinações biológicas típicas de IAs generativas.',
    })
  }

  if (result.cmfd_features !== undefined && result.cmfd_features > 0) {
    metrics.push({
      label: 'Copypaste',
      value: result.cmfd_features.toString(),
      icon: Scissors,
      tooltip: 'Copy-Move Forgery Detection — Identifica blocos de pixels clonados. Um valor maior que zero é prova matemática de edição por carimbo ou recorte.',
    })
  }

  if (result.fft_lines_count !== undefined) {
    metrics.push({
      label: 'FFT Lines',
      value: result.fft_lines_count.toString(),
      icon: ScanEye,
      tooltip: 'Transformada de Hough no Espectro de Fourier — Detecta padrões geométricos e grades invisíveis. Linhas retas no espectro são prova física de geração por IA ou amostragem digital.',
    })
  }

  if (result.laplace_anomaly_score !== undefined) {
    metrics.push({
      label: 'Laplace Edge',
      value: (result.laplace_anomaly_score || 0).toFixed(2),
      icon: Waves,
      tooltip: 'Variância do Laplaciano — Detecta anomalias de borda. IAs costumam ter fundos excessivamente lisos ou bordas com over-sharpening artificial.',
    })
  }

  if (result.rotation_stress_score !== undefined) {
    metrics.push({
      label: 'Rotation',
      value: (result.rotation_stress_score || 0).toFixed(2),
      icon: MoveUpRight,
      tooltip: 'Rotation Stress — Detecta artefatos de interpolação periódica. Valores altos indicam que partes da imagem foram giradas ou redimensionadas via software.',
    })
  }

  // Dimensões sempre no final
  metrics.push({
    label: 'Dimensões',
    value: result.received_size,
    icon: Maximize,
    tooltip: 'Tamanho original da imagem em pixels (Largura × Altura). Imagens de IA costumam ter resoluções padronizadas (512×512, 1024×1024, etc.).',
  })

  return (
    <motion.div
      className="space-y-6"
      variants={containerVariants}
      initial="hidden"
      animate="visible"
    >
      {/* Principal: Gauge + Badge */}
      <motion.div variants={itemVariants} className="card p-8">
        <div className="flex flex-col md:flex-row items-center gap-8">
          {/* Gauge circular */}
          <div className="relative shrink-0">
            <svg width="180" height="180" className="-rotate-90">
              {/* Background circle */}
              <circle
                cx="90" cy="90" r={radius}
                fill="none"
                stroke="var(--color-border-default)"
                strokeWidth="6"
                strokeOpacity="0.5"
              />
              {/* Progress circle */}
              <circle
                cx="90" cy="90" r={radius}
                fill="none"
                stroke={style.color}
                strokeWidth="7"
                strokeLinecap="round"
                strokeDasharray={circumference}
                strokeDashoffset={circumference - progress}
                className="gauge-circle"
                style={{
                  '--gauge-circumference': circumference,
                  '--gauge-offset': circumference - progress,
                  filter: `drop-shadow(0 0 6px ${style.color})`,
                } as React.CSSProperties}
              />
            </svg>
            <div className="absolute inset-0 flex flex-col items-center justify-center">
              <span className="text-4xl font-bold tracking-tight" style={{ color: style.color }}>
                {percentage.toFixed(1)}%
              </span>
              <span className="text-[0.65rem] mt-1 font-medium tracking-wider uppercase" style={{ color: 'var(--color-text-muted)' }}>
                probabilidade IA
              </span>
            </div>
          </div>

          {/* Badge + info */}
          <div className="flex-1 text-center md:text-left">
            <div className="flex items-center justify-center md:justify-start gap-3 mb-4">
              <Icon className="w-7 h-7" style={{ color: style.color }} />
              <span className={style.badge} style={{ fontSize: '0.8rem', padding: '0.35rem 1rem' }}>
                {style.label}
              </span>
            </div>
            <p className="text-sm leading-relaxed mb-5" style={{ color: 'var(--color-text-secondary)' }}>
              {result.classification_text}
            </p>

            {/* Credits info */}
            <div
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-medium"
              style={{
                background: result.credit_used ? 'var(--color-warning-glow)' : 'var(--color-success-glow)',
                color: result.credit_used ? 'var(--color-warning)' : 'var(--color-success)',
                border: `1px solid ${result.credit_used ? 'rgba(245,158,11,0.2)' : 'rgba(0,180,255,0.2)'}`,
              }}
            >
              {result.credit_message} — {result.credits_remaining} créditos restantes
            </div>
          </div>
        </div>
      </motion.div>

      {/* NOVO: Painel de Matriz 2D (Fase 3) */}
      {(result.source_score !== undefined || result.tampering_score !== undefined) && (
        <motion.div variants={itemVariants} className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="card p-5 border-l-4" style={{ borderColor: (result.source_score || 0) > 0.65 ? 'var(--color-danger)' : (result.source_score || 0) < 0.35 ? 'var(--color-success)' : 'var(--color-warning)' }}>
            <div className="flex items-center gap-3 mb-2">
              <Target className="w-5 h-5" style={{ color: 'var(--color-accent)' }} />
              <h4 className="text-xs font-bold uppercase tracking-wider">Eixo de Origem</h4>
            </div>
            <p className="text-lg font-bold mb-1">{result.classificacao_origem || 'Indefinida'}</p>
            <div className="flex items-center justify-between text-[0.65rem] text-[var(--color-text-muted)]">
                <span>Score: {result.source_score?.toFixed(2)}</span>
                <span>{((result.source_score || 0) * 100).toFixed(0)}% IA vs Câmera</span>
            </div>
          </div>

          <div className="card p-5 border-l-4" style={{ borderColor: (result.tampering_score || 0) > 0.60 ? 'var(--color-danger)' : (result.tampering_score || 0) < 0.30 ? 'var(--color-success)' : 'var(--color-warning)' }}>
            <div className="flex items-center gap-3 mb-2">
              <Layers className="w-5 h-5" style={{ color: 'var(--color-accent)' }} />
              <h4 className="text-xs font-bold uppercase tracking-wider">Eixo de Integridade</h4>
            </div>
            <p className="text-lg font-bold mb-1">{result.classificacao_integridade || 'Indefinida'}</p>
            <div className="flex items-center justify-between text-[0.65rem] text-[var(--color-text-muted)]">
                <span>Score: {result.tampering_score?.toFixed(2)}</span>
                <span>{((result.tampering_score || 0) * 100).toFixed(0)}% Modificação</span>
            </div>
          </div>
        </motion.div>
      )}

      {/* NOVO: Sinais Dominantes e Suprimidos (Fase 3) */}
      {(result.dominant_signals?.length || 0) > 0 && (
        <motion.div variants={itemVariants} className="card p-5 bg-[var(--color-bg-secondary)] border-dashed">
            <div className="flex flex-col md:flex-row gap-6">
                <div className="flex-1">
                    <h4 className="text-[0.65rem] font-bold uppercase tracking-widest text-[var(--color-text-muted)] mb-3 flex items-center gap-2">
                        <Fingerprint className="w-3.5 h-3.5" /> Sinais Dominantes
                    </h4>
                    <div className="flex flex-wrap gap-2">
                        {result.dominant_signals?.map(sig => (
                            <span key={sig} className="px-2 py-1 rounded bg-[var(--color-accent-glow)] text-[var(--color-accent)] text-[0.65rem] font-mono border border-[var(--color-accent-strong)]">
                                {sig.replace(/_/g, ' ')}
                            </span>
                        ))}
                    </div>
                </div>
                
                {(result.suppressed_signals?.length || 0) > 0 && (
                    <div className="flex-1">
                        <h4 className="text-[0.65rem] font-bold uppercase tracking-widest text-[var(--color-text-muted)] mb-3 flex items-center gap-2">
                            <ShieldCheck className="w-3.5 h-3.5" /> Sinais Suprimidos (PFV)
                        </h4>
                        <div className="flex flex-wrap gap-2 opacity-60">
                            {result.suppressed_signals?.map(sig => (
                                <span key={sig} className="px-2 py-1 rounded bg-[var(--color-bg-primary)] text-[var(--color-text-muted)] text-[0.65rem] font-mono border border-[var(--color-border-subtle)]">
                                    {sig}
                                </span>
                            ))}
                        </div>
                    </div>
                )}
            </div>
        </motion.div>
      )}

      {/* REFORMULADO: Galeria de Evidências Tripla (Fase 2 & 3) */}
      {(result.ela_heatmap_full || result.fft_heatmap || result.prnu_heatmap) && (
        <motion.div variants={itemVariants} className="card p-6">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-sm font-semibold flex items-center gap-2" style={{ color: 'var(--color-text-secondary)' }}>
              Galeria de Evidências Físicas
              <Tooltip text="Compare a imagem original com as diferentes camadas de análise forense matemática." />
            </h3>
            <div className="flex gap-2">
                <span className="text-[0.6rem] px-2 py-1 rounded bg-blue-500/10 text-blue-400 border border-blue-500/20">Fase 3 Ready</span>
            </div>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
            {/* Imagem Original */}
            <div className="space-y-2">
                <p className="text-[0.65rem] font-bold uppercase tracking-widest text-center" style={{ color: 'var(--color-text-muted)' }}>Mundo Real</p>
                <div className="aspect-square rounded-lg overflow-hidden border border-[var(--color-border-subtle)] bg-[var(--color-bg-secondary)] group relative cursor-zoom-in">
                    <img src={previewUrl || result.thumbnail || ''} className="w-full h-full object-cover transition-transform group-hover:scale-110" />
                    <div className="absolute inset-0 bg-black/40 opacity-0 group-hover:opacity-100 transition-opacity flex items-center justify-center">
                        <span className="text-[0.6rem] font-bold text-white uppercase tracking-tighter">Original</span>
                    </div>
                </div>
            </div>

            {/* Heatmap ELA */}
            {result.ela_heatmap_full && (
                <div className="space-y-2">
                    <p className="text-[0.65rem] font-bold uppercase tracking-widest text-center" style={{ color: 'var(--color-warning)' }}>Compressão (ELA)</p>
                    <div className="aspect-square rounded-lg overflow-hidden border border-[var(--color-border-subtle)] bg-black group relative cursor-zoom-in">
                        <img src={result.ela_heatmap_full} className="w-full h-full object-cover" />
                        <div className="absolute top-1 right-1">
                            <Tooltip text="Analisa anomalias nos níveis de erro JPEG." />
                        </div>
                    </div>
                </div>
            )}

            {/* Heatmap FFT */}
            {result.fft_heatmap && (
                <div className="space-y-2">
                    <p className="text-[0.65rem] font-bold uppercase tracking-widest text-center" style={{ color: 'var(--color-danger)' }}>Espectro (FFT)</p>
                    <div className="aspect-square rounded-lg overflow-hidden border border-[var(--color-border-subtle)] bg-black group relative cursor-zoom-in">
                        <img src={result.fft_heatmap} className="w-full h-full object-cover" />
                        <div className="absolute top-1 right-1">
                            <Tooltip text="Transformada de Fourier com Hough. Linhas vermelhas = geomatria artificial detectada." />
                        </div>
                    </div>
                </div>
            )}

            {/* Heatmap PRNU */}
            {result.prnu_heatmap && (
                <div className="space-y-2">
                    <p className="text-[0.65rem] font-bold uppercase tracking-widest text-center" style={{ color: 'var(--color-accent)' }}>Ruído (PRNU)</p>
                    <div className="aspect-square rounded-lg overflow-hidden border border-[var(--color-border-subtle)] bg-black group relative cursor-zoom-in">
                        <img src={result.prnu_heatmap} className="w-full h-full object-cover" />
                        <div className="absolute top-1 right-1">
                            <Tooltip text="Mapa térmico do ruído do sensor (Fase 2). IAs possuem ruído liso e artificial." />
                        </div>
                    </div>
                </div>
            )}
          </div>
        </motion.div>
      )}

      {/* Thumbnail da imagem original (para histórico sem heatmap) */}
      {!result.ela_heatmap_full && result.thumbnail && (
        <motion.div variants={itemVariants} className="card p-6">
          <h3 className="text-sm font-semibold mb-4" style={{ color: 'var(--color-text-secondary)' }}>
            Imagem Analisada
          </h3>
          <div className="rounded-lg overflow-hidden" style={{ border: '1px solid var(--color-border-subtle)' }}>
            <img
              src={result.thumbnail}
              alt="Imagem original analisada"
              className="w-full object-contain max-h-[300px]"
              style={{ background: 'var(--color-bg-secondary)' }}
            />
          </div>
        </motion.div>
      )}

      {/* Métricas técnicas com tooltips */}
      <motion.div variants={itemVariants} className="card p-6">
        <h3 className="text-sm font-semibold mb-4 flex items-center gap-2" style={{ color: 'var(--color-text-secondary)' }}>
          Métricas Técnicas Forenses
          <Tooltip text="Cada métrica analisa um aspecto diferente da imagem. Passe o mouse sobre o ícone ℹ de cada métrica para entender o que ela significa." />
        </h3>
        <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
          {metrics.map((m) => (
            <div key={m.label} className="metric-card">
              <div className="flex items-center gap-1.5 mb-2">
                <m.icon className="w-3.5 h-3.5" style={{ color: 'var(--color-accent)' }} />
                <span className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--color-text-muted)' }}>
                  {m.label}
                </span>
                <Tooltip text={m.tooltip} />
              </div>
              <p className="text-xl font-bold font-mono tracking-tight" style={{ color: 'var(--color-text-primary)' }}>
                {m.value}
              </p>
            </div>
          ))}
        </div>
      </motion.div>

      {/* Fake Score detalhado */}
      <motion.div variants={itemVariants} className="card p-5">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-xs font-semibold uppercase tracking-wider" style={{ color: 'var(--color-text-muted)' }}>
              Fake Score Final
            </span>
            <Tooltip text="Score combinado de todas as análises (0 a 1). Acima de 0.55 = Provável IA. Abaixo de 0.35 = Provável Real. Entre = Incerto. Calculado com pesos entre ML, ELA, FFT e metadados." />
          </div>
          <span className="text-2xl font-bold font-mono" style={{ color: style.color }}>
            {result.fake_score.toFixed(4)}
          </span>
        </div>
        {/* Progress bar */}
        <div
          className="w-full h-2 rounded-full mt-3 overflow-hidden"
          style={{ background: 'var(--color-bg-primary)' }}
        >
          <div
            className="h-full rounded-full transition-all duration-1000 ease-out"
            style={{
              width: `${Math.min(100, result.fake_score * 100)}%`,
              background: `linear-gradient(90deg, var(--color-success), var(--color-warning), var(--color-danger))`,
            }}
          />
        </div>
        <div className="flex justify-between mt-1.5">
          <span className="text-[0.6rem]" style={{ color: 'var(--color-success)' }}>Real</span>
          <span className="text-[0.6rem]" style={{ color: 'var(--color-warning)' }}>Incerto</span>
          <span className="text-[0.6rem]" style={{ color: 'var(--color-danger)' }}>IA</span>
        </div>
      </motion.div>

      {/* Avaliação Multi-Agentes (Freemium: Mostramos apenas os votos, escondemos as explicações) */}
      {reports.length > 0 && (
        <motion.div variants={itemVariants} className="card p-6 relative">
          <h3 className="text-sm font-semibold mb-4 flex items-center gap-2" style={{ color: 'var(--color-text-primary)' }}>
            <span className="text-lg">🤖</span> Agentes de Inteligência Artificial
            <Tooltip text="Nosso sistema de agentes especializados avaliou sua imagem independentemente. Compre o laudo premium para ler os pareceres técnicos completos de cada um." />
          </h3>

          <div className="rounded-xl border p-4 mb-4 motion-safe:transition-transform motion-safe:duration-300" style={{
            background: 'linear-gradient(145deg, rgba(59,130,246,0.08) 0%, rgba(15,23,42,0.45) 100%)',
            borderColor: 'rgba(59,130,246,0.25)',
            backdropFilter: 'blur(10px)',
            willChange: 'transform',
          }}>
            <p className="text-xs font-semibold uppercase tracking-wider mb-2" style={{ color: 'var(--color-accent)' }}>
              Como interpretar (linguagem simples)
            </p>
            <p className="text-xs leading-relaxed mb-3" style={{ color: 'var(--color-text-secondary)' }}>
              Os agentes abaixo mostram sinais parciais. O veredito final usa pesos diferentes entre os testes e regras de prioridade.
              Por isso, podem existir sinais mistos sem contradição técnica.
            </p>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-2 text-xs">
              <div className="rounded-md px-3 py-2" style={{ background: 'rgba(244,63,94,0.08)', border: '1px solid rgba(244,63,94,0.2)' }}>
                <span style={{ color: 'var(--color-danger)' }}>Pró-IA:</span> {summary.ia}
              </div>
              <div className="rounded-md px-3 py-2" style={{ background: 'rgba(0,180,255,0.08)', border: '1px solid rgba(0,180,255,0.2)' }}>
                <span style={{ color: 'var(--color-success)' }}>Pró-real:</span> {summary.real}
              </div>
              <div className="rounded-md px-3 py-2" style={{ background: 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.2)' }}>
                <span style={{ color: 'var(--color-warning)' }}>Inconclusivos:</span> {summary.neutral}
              </div>
            </div>
            <p className="text-[0.72rem] mt-3" style={{ color: 'var(--color-text-muted)' }}>
              Fator decisivo: {getDecisiveReason(result)}
            </p>
            {mixedSignals && (
              <p className="text-[0.72rem] mt-1" style={{ color: 'var(--color-text-muted)' }}>
                Existem sinais mistos nesta imagem. O sistema priorizou os sinais de maior peso para chegar ao resultado final.
              </p>
            )}
          </div>
          
          <div className="space-y-3">
            {signals.map(({ agent, isCloningAgent, direction, weight }, i) => {
              const isAi = direction === 'ia'
              const isReal = direction === 'real'
              const signalText = getSignalText(direction, isCloningAgent)
              
              return (
                <div key={i} className="flex items-start justify-between p-3 rounded-md bg-[var(--color-bg-primary)] border border-[var(--color-border-subtle)]">
                  <div className="flex flex-col gap-1 pr-4">
                    <div className="flex items-center gap-3">
                      <div className={`w-2 h-2 shrink-0 rounded-full mt-0.5 ${isAi ? 'bg-[var(--color-danger)]' : isReal ? 'bg-[var(--color-success)]' : 'bg-[var(--color-warning)]'}`} />
                      <span className="text-sm font-semibold">{agent.agent_name}</span>
                    </div>
                    <span className="text-[0.65rem] md:text-xs text-[var(--color-text-muted)] ml-5 leading-snug">
                      {getAgentDescription(agent.agent_name)}
                    </span>
                  </div>
                  
                  <div className="flex items-center gap-4 shrink-0 mt-0.5">
                    <div className="flex flex-col items-end">
                      <span className="text-xs font-semibold" style={{ color: isAi ? 'var(--color-danger)' : isReal ? 'var(--color-success)' : 'var(--color-warning)' }}>
                        {signalText}
                      </span>
                      <span className="text-[0.65rem] text-[var(--color-text-muted)]">
                        Peso no veredito: {weight.label}
                      </span>
                      <span className="text-[0.65rem] text-[var(--color-text-muted)]">
                        Confiança interna: {agent.confidence}%
                      </span>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
          
          {/* Supervisor Summary (Veredito Oculto) */}
          {result.supervisor_confidence && (
            <div className="mt-5 p-3 rounded-lg flex flex-col items-center text-center" style={{ background: 'var(--color-accent-glow)', border: '1px solid var(--color-accent-strong)' }}>
              <span className="text-xs uppercase tracking-wider font-semibold mb-1" style={{ color: 'var(--color-accent)' }}>Veredito do Agente Supervisor</span>
              <span className="text-sm text-[var(--color-text-secondary)]">
                Síntese final processada com {result.supervisor_confidence}% de confiança.
              </span>
              <span className="text-[0.7rem] mt-1 text-[var(--color-text-muted)]">
                Esta é a confiança da síntese textual do supervisor, não substitui o score matemático final.
              </span>
            </div>
          )}
        </motion.div>
      )}

      {/* Alerta de Outliers (Sprint 10) */}
      {result.disqualified_tests && result.disqualified_tests.length > 0 && (
        <motion.div variants={itemVariants} className="card p-4 border-l-4 border-amber-500 bg-amber-500/5">
          <div className="flex items-start gap-3">
            <Info className="w-5 h-5 text-amber-500 shrink-0 mt-0.5" />
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-amber-500 mb-1">Evidências Desqualificadas (Outliers)</h4>
              <p className="text-[0.7rem] text-[var(--color-text-secondary)] leading-relaxed">
                Os seguintes testes foram matematicamente ignorados nesta análise por apresentarem resultados anômalos que divergem do consenso majoritário das provas fundamentais:
              </p>
              <ul className="mt-2 space-y-1">
                {result.disqualified_tests.map((test, i) => (
                  <li key={i} className="text-[0.65rem] font-mono text-amber-600 flex items-center gap-2">
                    <span className="w-1 h-1 rounded-full bg-amber-500" />
                    {test}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </motion.div>
      )}

      {/* Freemium Upsell CTA Fortalecido */}
      <motion.div
        variants={itemVariants}
        className="card p-6 text-center shadow-lg relative overflow-hidden"
        style={{
          background: 'linear-gradient(135deg, rgba(201,168,76,0.1) 0%, rgba(10,10,10,0.9) 100%)',
          borderColor: 'var(--color-accent-strong)',
        }}
      >
        <div className="absolute -top-10 -right-10 w-32 h-32 rounded-full blur-3xl mix-blend-screen" style={{ background: 'var(--color-accent-glow)' }} />
        
        <h4 className="text-lg font-bold mb-2 text-transparent bg-clip-text" style={{ backgroundImage: 'var(--gradient-accent)' }}>
          Desbloqueie o Laudo Forense Completo
        </h4>
        <p className="text-sm leading-relaxed mb-5 max-w-lg mx-auto" style={{ color: 'var(--color-text-secondary)' }}>
          Quer ler os relatórios detalhados com as justificativas técnicas geradas por cada um dos 4 Agentes de IA? 
          Baixe o PDF Premium para provas legais e análises profundas.
        </p>
        
        <button 
          onClick={() => setIsDownloadModalOpen(true)}
          className="btn-primary mt-2 flex items-center justify-center gap-2 mx-auto" 
        >
          {result.plan === 'pro' || result.plan === 'advanced' || (result.reports_remaining ?? 0) > 0 ? (
            <>
              <FileDown className="w-4 h-4" />
              Baixar Laudo Técnico
            </>
          ) : (
            <>
              <Lock className="w-4 h-4" />
              Obter Laudo Premium (R$ 49,90)
            </>
          )}
        </button>
      </motion.div>

      {/* Modal de Download e Pagamento PIX (Sprint 13) */}
      <DownloadModal 
        isOpen={isDownloadModalOpen}
        onClose={() => setIsDownloadModalOpen(false)}
        analysisId={result.analysis_id || ''}
        plan={result.plan || 'free'}
        reportsRemaining={result.reports_remaining || 0}
      />
    </motion.div>
  )
}

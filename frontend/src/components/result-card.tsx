import type { AnalysisResponse } from '@/types/analysis'
import { ShieldAlert, ShieldCheck, HelpCircle, Zap, Activity, BarChart3, Maximize, Info } from 'lucide-react'

interface ResultCardProps {
  result: AnalysisResponse
  previewUrl: string
}

function getClassificationStyle(classification: string) {
  switch (classification) {
    case 'Provável IA':
      return { badge: 'badge-ia', color: 'var(--color-danger)', icon: ShieldAlert, label: 'Provável IA' }
    case 'Provável real':
      return { badge: 'badge-real', color: 'var(--color-success)', icon: ShieldCheck, label: 'Provável Real' }
    default:
      return { badge: 'badge-incerto', color: 'var(--color-warning)', icon: HelpCircle, label: 'Incerto' }
  }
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

export function ResultCard({ result, previewUrl }: ResultCardProps) {
  const style = getClassificationStyle(result.classification)
  const Icon = style.icon
  const percentage = result.ia_probability_percent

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
    {
      label: 'Dimensões',
      value: result.received_size,
      icon: Maximize,
      tooltip: 'Tamanho original da imagem em pixels (Largura × Altura). Imagens de IA costumam ter resoluções padronizadas (512×512, 1024×1024, etc.).',
    },
  ]

  return (
    <div className="space-y-6">
      {/* Principal: Gauge + Badge */}
      <div className="card p-8">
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
                border: `1px solid ${result.credit_used ? 'rgba(245,158,11,0.2)' : 'rgba(16,185,129,0.2)'}`,
              }}
            >
              {result.credit_message} — {result.credits_remaining} créditos restantes
            </div>
          </div>
        </div>
      </div>

      {/* Imagens lado a lado: Original vs ELA Heatmap */}
      {result.ela_heatmap_full && (
        <div className="card p-6">
          <h3 className="text-sm font-semibold mb-4 flex items-center gap-2" style={{ color: 'var(--color-text-secondary)' }}>
            Comparação Visual
            <Tooltip text="A imagem original é comparada com o Heatmap ELA. Áreas com cores quentes (vermelho/amarelo) no heatmap indicam regiões com compressão inconsistente — possível edição ou geração por IA." />
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <p className="text-xs mb-2 font-medium uppercase tracking-wider" style={{ color: 'var(--color-text-muted)' }}>
                Original
              </p>
              <div className="rounded-lg overflow-hidden" style={{ border: '1px solid var(--color-border-subtle)' }}>
                <img
                  src={previewUrl}
                  alt="Imagem original enviada para análise"
                  className="w-full object-contain max-h-[300px]"
                  style={{ background: 'var(--color-bg-secondary)' }}
                />
              </div>
            </div>
            <div>
              <p className="text-xs mb-2 font-medium uppercase tracking-wider" style={{ color: 'var(--color-text-muted)' }}>
                Heatmap ELA
              </p>
              <div className="rounded-lg overflow-hidden" style={{ border: '1px solid var(--color-border-subtle)' }}>
                <img
                  src={result.ela_heatmap_full}
                  alt="Mapa de calor ELA mostrando inconsistências de compressão"
                  className="w-full object-contain max-h-[300px]"
                  style={{ background: 'var(--color-bg-secondary)' }}
                />
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Métricas técnicas com tooltips */}
      <div className="card p-6">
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
      </div>

      {/* Fake Score detalhado */}
      <div className="card p-5">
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
      </div>

      {/* Upsell */}
      <div
        className="card p-5 text-center text-sm"
        style={{
          background: 'linear-gradient(135deg, rgba(139,92,246,0.08) 0%, rgba(59,130,246,0.08) 100%)',
          borderColor: 'rgba(139,92,246,0.2)',
        }}
      >
        <p style={{ color: 'var(--color-text-secondary)' }}>{result.upsell_message}</p>
      </div>
    </div>
  )
}

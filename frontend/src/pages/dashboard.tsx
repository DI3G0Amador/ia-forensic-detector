import { useNavigate } from 'react-router-dom'
import { Search, CreditCard, Shield, TrendingUp, Loader2, WalletCards } from 'lucide-react'
import { useCredits } from '@/hooks/use-credits'

export function DashboardPage() {
  const navigate = useNavigate()
  const { data: credits, isLoading: isLoadingCredits } = useCredits()

  return (
    <div className="space-y-8">
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
          Dashboard
        </h1>
        <p className="text-sm mt-1" style={{ color: 'var(--color-text-muted)' }}>
          Visão geral do seu detector forense
        </p>
      </div>

      {/* Stats Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {/* CTA — Nova Análise */}
        <button
          onClick={() => navigate('/analyze')}
          className="card p-6 text-left cursor-pointer group"
          style={{ border: '1px solid var(--color-accent)', boxShadow: 'var(--shadow-glow-blue)' }}
        >
          <div className="flex items-center gap-3 mb-3">
            <div
              className="w-10 h-10 rounded-lg flex items-center justify-center"
              style={{ background: 'var(--color-accent-glow)' }}
            >
              <Search className="w-5 h-5" style={{ color: 'var(--color-accent)' }} />
            </div>
            <span className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              Nova Análise
            </span>
          </div>
          <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>
            Envie uma imagem para detectar se foi gerada por IA
          </p>
        </button>

        {/* Créditos */}
        <div className="card p-6">
          <div className="flex items-center gap-3 mb-3">
            <div
              className="w-10 h-10 rounded-lg flex items-center justify-center"
              style={{ background: 'var(--color-success-glow)' }}
            >
              <CreditCard className="w-5 h-5" style={{ color: 'var(--color-success)' }} />
            </div>
            <span className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              Créditos
            </span>
          </div>
          {isLoadingCredits ? (
            <div className="flex items-center gap-2 h-9 text-xs" style={{ color: 'var(--color-text-muted)' }}>
              <Loader2 className="w-4 h-4 animate-spin" /> Verificando...
            </div>
          ) : (
            <p className="text-3xl font-bold" style={{ color: 'var(--color-success)' }}>
              {credits ?? 0}
            </p>
          )}
          <p className="text-xs mt-1" style={{ color: 'var(--color-text-muted)' }}>
            análises gratuitas restantes hoje
          </p>
        </div>

        {/* Precisão */}
        <div className="card p-6">
          <div className="flex items-center gap-3 mb-3">
            <div
              className="w-10 h-10 rounded-lg flex items-center justify-center"
              style={{ background: 'var(--color-neon-glow)' }}
            >
              <TrendingUp className="w-5 h-5" style={{ color: 'var(--color-neon)' }} />
            </div>
            <span className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              Precisão
            </span>
          </div>
          <p className="text-3xl font-bold" style={{ color: 'var(--color-neon)' }}>95%</p>
          <p className="text-xs mt-1" style={{ color: 'var(--color-text-muted)' }}>
            acurácia do modelo atual
          </p>
        </div>

        {/* Assinaturas */}
        <button
          onClick={() => navigate('/billing')}
          className="card p-6 text-left cursor-pointer group"
          style={{ border: '1px solid var(--color-border-default)' }}
        >
          <div className="flex items-center gap-3 mb-3">
            <div
              className="w-10 h-10 rounded-lg flex items-center justify-center"
              style={{ background: 'rgba(201,168,76,0.14)' }}
            >
              <WalletCards className="w-5 h-5" style={{ color: 'var(--color-gold)' }} />
            </div>
            <span className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              Assinaturas
            </span>
          </div>
          <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>
            Gerencie seu plano, créditos e pagamentos PIX.
          </p>
        </button>
      </div>

      {/* How it works */}
      <div className="card p-6">
        <h2 className="text-lg font-semibold mb-4" style={{ color: 'var(--color-text-primary)' }}>
          Como funciona
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {[
            {
              step: '01',
              icon: Shield,
              title: 'Upload seguro',
              desc: 'Envie qualquer imagem JPEG, PNG ou WebP.',
            },
            {
              step: '02',
              icon: Search,
              title: 'Análise forense',
              desc: 'Nosso motor analisa ELA, FFT, entropia e IA com modelo ViT.',
            },
            {
              step: '03',
              icon: TrendingUp,
              title: 'Resultado instantâneo',
              desc: 'Receba a probabilidade de IA com heatmap visual.',
            },
          ].map((item) => (
            <div key={item.step} className="flex gap-4">
              <span
                className="text-2xl font-bold shrink-0"
                style={{ color: 'var(--color-accent)', opacity: 0.3 }}
              >
                {item.step}
              </span>
              <div>
                <h3 className="font-medium" style={{ color: 'var(--color-text-primary)' }}>
                  {item.title}
                </h3>
                <p className="text-sm mt-1" style={{ color: 'var(--color-text-muted)' }}>
                  {item.desc}
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}

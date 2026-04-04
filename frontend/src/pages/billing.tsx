import { useMemo, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Loader2, QrCode, Copy, BadgeInfo, X, ShieldAlert } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import api from '@/lib/axios'
import { formatCpfCnpj, isValidCpfCnpj, normalizeCpfCnpj } from '@/lib/cpf-cnpj'

type PlanId = 'free' | 'basic' | 'advanced' | 'pro'

interface CatalogPlan {
  id: PlanId
  name: string
  price_monthly: number
  credits_per_month: number
  reports_per_month: number
  instagram_per_month: number
  videos_per_month: number
  history_window: string
  priority_support: boolean
  notes: string
}

interface CatalogPack {
  id: string
  name: string
  price: number
  type: 'credit_pack' | 'premium_report'
  credits: number
}

interface BillingCatalogResponse {
  plans: CatalogPlan[]
  packs: CatalogPack[]
}

interface BillingMeResponse {
  plan: PlanId
  credits_left: number
  reports_left: number
  instagram_left: number
  videos_left: number
  expires_at?: string | null
}

interface CheckoutResponse {
  purchase_id: string
  pix_payload: string
  pix_qr_code: string
  amount: number
}

export function BillingPage() {
  const queryClient = useQueryClient()
  const [checkout, setCheckout] = useState<CheckoutResponse | null>(null)
  const [copied, setCopied] = useState(false)
  const [reconcileMessage, setReconcileMessage] = useState<string | null>(null)
  const [cpfCnpj, setCpfCnpj] = useState('')

  const catalogQuery = useQuery({
    queryKey: ['billing-catalog'],
    queryFn: async () => {
      const res = await api.get<BillingCatalogResponse>('/payments/catalog')
      return res.data
    },
    staleTime: 1000 * 60 * 10,
  })

  const meQuery = useQuery({
    queryKey: ['billing-me'],
    queryFn: async () => {
      const res = await api.get<BillingMeResponse>('/payments/me')
      return res.data
    },
    staleTime: 1000 * 30,
  })

  const subscribeMutation = useMutation({
    mutationFn: async (planId: PlanId) => {
      const normalized = normalizeCpfCnpj(cpfCnpj)
      if (!isValidCpfCnpj(normalized)) {
        throw new Error('Informe CPF/CNPJ válido para gerar cobrança da assinatura.')
      }
      const res = await api.post<CheckoutResponse>(`/payments/subscribe/${planId}`, { cpf_cnpj: normalized })
      return res.data
    },
    onSuccess: (data) => setCheckout(data),
  })

  const buyPackMutation = useMutation({
    mutationFn: async (packId: string) => {
      const normalized = normalizeCpfCnpj(cpfCnpj)
      if (!isValidCpfCnpj(normalized)) {
        throw new Error('Informe CPF/CNPJ válido para gerar cobrança do pacote.')
      }
      const res = await api.post<CheckoutResponse>(`/payments/buy-credits/${packId}`, { cpf_cnpj: normalized })
      return res.data
    },
    onSuccess: (data) => setCheckout(data),
  })

  const checkPaymentMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post<{ pending_total: number; checked: number; processed: number; errors: string[] }>('/payments/reconcile-pending')
      return res.data
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['billing-me'] })
      queryClient.invalidateQueries({ queryKey: ['credits'] })
      if (data.processed > 0) {
        setReconcileMessage(`Pagamento confirmado. ${data.processed} compra(s) processada(s).`)
      } else {
        setReconcileMessage('Nenhum pagamento novo confirmado ainda. Tente novamente em alguns segundos.')
      }
    },
  })

  const plans = catalogQuery.data?.plans ?? []
  const packs = catalogQuery.data?.packs ?? []
  const currentPlan = meQuery.data?.plan ?? 'free'
  const actionError =
    (subscribeMutation.error as Error | null)?.message ||
    (buyPackMutation.error as Error | null)?.message ||
    null

  const planOrder: PlanId[] = ['free', 'basic', 'advanced', 'pro']
  const sortedPlans = useMemo(
    () => [...plans].sort((a, b) => planOrder.indexOf(a.id) - planOrder.indexOf(b.id)),
    [plans],
  )

  const copyPix = async () => {
    if (!checkout?.pix_payload) return
    await navigator.clipboard.writeText(checkout.pix_payload)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
      <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>Assinaturas e Pagamentos</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--color-text-muted)' }}>
          Gerencie seu plano mensal e compre pacotes avulsos com pagamento PIX.
        </p>
      </div>

      <div className="card p-5">
        <h2 className="text-base font-semibold mb-3" style={{ color: 'var(--color-text-primary)' }}>Seu plano atual</h2>
        {meQuery.isLoading ? (
          <div className="flex items-center gap-2 text-sm" style={{ color: 'var(--color-text-muted)' }}>
            <Loader2 className="w-4 h-4 animate-spin" /> Carregando dados da assinatura...
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-sm">
            <div className="rounded-lg p-3 border" style={{ borderColor: 'var(--color-border-subtle)' }}>
              <p className="text-xs uppercase" style={{ color: 'var(--color-text-muted)' }}>Plano</p>
              <p className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>{currentPlan.toUpperCase()}</p>
            </div>
            <div className="rounded-lg p-3 border" style={{ borderColor: 'var(--color-border-subtle)' }}>
              <p className="text-xs uppercase" style={{ color: 'var(--color-text-muted)' }}>Créditos</p>
              <p className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>{meQuery.data?.credits_left ?? 0}</p>
            </div>
            <div className="rounded-lg p-3 border" style={{ borderColor: 'var(--color-border-subtle)' }}>
              <p className="text-xs uppercase" style={{ color: 'var(--color-text-muted)' }}>Relatórios</p>
              <p className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>
                {currentPlan === 'advanced' || currentPlan === 'pro' ? 'Ilimitado' : (meQuery.data?.reports_left ?? 0)}
              </p>
            </div>
          </div>
        )}

        <div className="mt-4 rounded-lg border p-3" style={{ borderColor: 'var(--color-border-subtle)' }}>
          <p className="text-xs uppercase mb-2" style={{ color: 'var(--color-text-muted)' }}>
            Documento para cobrança (CPF/CNPJ)
          </p>
          <input
            value={cpfCnpj}
            onChange={(e) => setCpfCnpj(formatCpfCnpj(e.target.value))}
            placeholder="Digite CPF ou CNPJ"
            inputMode="numeric"
            maxLength={18}
            className="w-full px-3 py-2 rounded-lg bg-[var(--color-bg-primary)] border border-[var(--color-border-default)] text-sm"
            style={{ color: 'var(--color-text-primary)' }}
          />
        </div>
      </div>

      {actionError && (
        <div className="card p-4 border" style={{ borderColor: 'rgba(239,68,68,0.35)', background: 'rgba(239,68,68,0.08)' }}>
          <p className="text-sm" style={{ color: 'rgb(248,113,113)' }}>{actionError}</p>
        </div>
      )}

      <div className="space-y-3">
        <h2 className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>Planos mensais</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
          {sortedPlans.map((plan) => {
            const isCurrent = plan.id === currentPlan
            const isPaid = plan.id !== 'free'
            return (
              <div key={plan.id} className="card p-5 flex flex-col gap-4">
                <div>
                  <div className="flex items-center justify-between">
                    <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>{plan.name}</h3>
                    {isCurrent && <span className="text-xs px-2 py-1 rounded" style={{ background: 'var(--color-accent-glow)', color: 'var(--color-accent)' }}>Ativo</span>}
                  </div>
                  <p className="text-2xl font-bold mt-2" style={{ color: 'var(--color-gold)' }}>
                    R$ {plan.price_monthly.toFixed(2)}
                    <span className="text-xs ml-1" style={{ color: 'var(--color-text-muted)' }}>/mês</span>
                  </p>
                  <p className="text-xs mt-1" style={{ color: 'var(--color-text-muted)' }}>{plan.notes}</p>
                </div>

                <ul className="text-xs space-y-1" style={{ color: 'var(--color-text-secondary)' }}>
                  <li>{plan.credits_per_month} créditos/mês</li>
                  <li>{plan.reports_per_month < 0 ? 'Relatórios ilimitados' : `${plan.reports_per_month} relatórios/mês`}</li>
                  <li>{plan.instagram_per_month < 0 ? 'Instagram ilimitado' : `${plan.instagram_per_month} Instagram/mês`}</li>
                  <li>{plan.videos_per_month < 0 ? 'Vídeos ilimitados' : `${plan.videos_per_month} vídeos/mês`}</li>
                  <li>Histórico: {plan.history_window}</li>
                </ul>

                <button
                  disabled={!isPaid || isCurrent || subscribeMutation.isPending}
                  onClick={() => subscribeMutation.mutate(plan.id)}
                  className="mt-auto py-2 px-3 rounded-lg text-sm font-semibold border disabled:opacity-50"
                  style={{ borderColor: 'var(--color-accent)', color: 'var(--color-text-primary)' }}
                >
                  {!isPaid ? 'Plano padrão' : isCurrent ? 'Plano atual' : 'Assinar com PIX'}
                </button>
              </div>
            )
          })}
        </div>
      </div>

      <div className="space-y-3">
        <h2 className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>Pacotes avulsos</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {packs.filter((p) => p.type === 'credit_pack').map((pack) => (
            <div key={pack.id} className="card p-5">
              <h3 className="text-base font-semibold" style={{ color: 'var(--color-text-primary)' }}>{pack.name}</h3>
              <p className="text-xl font-bold mt-1" style={{ color: 'var(--color-gold)' }}>R$ {pack.price.toFixed(2)}</p>
              <button
                onClick={() => buyPackMutation.mutate(pack.id)}
                disabled={buyPackMutation.isPending}
                className="mt-4 py-2 px-3 rounded-lg text-sm font-semibold border"
                style={{ borderColor: 'var(--color-accent)', color: 'var(--color-text-primary)' }}
              >
                Comprar com PIX
              </button>
            </div>
          ))}
          {packs.filter((p) => p.type === 'premium_report').map((pack) => (
            <div key={pack.id} className="card p-5 border-dashed" style={{ borderColor: 'var(--color-border-default)' }}>
              <h3 className="text-base font-semibold" style={{ color: 'var(--color-text-primary)' }}>{pack.name}</h3>
              <p className="text-xl font-bold mt-1" style={{ color: 'var(--color-gold)' }}>R$ {pack.price.toFixed(2)}</p>
              <p className="text-xs mt-3" style={{ color: 'var(--color-text-muted)' }}>
                A compra avulsa de relatório é feita diretamente na tela de análise/histórico para vincular ao laudo correto.
              </p>
            </div>
          ))}
          <div className="card p-5 border-dashed" style={{ borderColor: 'var(--color-border-default)' }}>
            <h3 className="text-base font-semibold" style={{ color: 'var(--color-text-primary)' }}>Instagram e Vídeos</h3>
            <p className="text-xs mt-2" style={{ color: 'var(--color-text-muted)' }}>
              Recursos ainda não implementados. Os limites já aparecem nos planos para futura ativação.
            </p>
            <div className="mt-3 inline-flex items-center gap-2 text-xs" style={{ color: 'var(--color-warning)' }}>
              <BadgeInfo className="w-3.5 h-3.5" /> Em breve
            </div>
          </div>
        </div>
      </div>

      <AnimatePresence>
        {checkout && (
          <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
            {/* Backdrop */}
            <motion.div 
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => {
                setCheckout(null)
                setReconcileMessage(null)
              }}
              className="absolute inset-0 bg-black/80 backdrop-blur-sm"
            />

            {/* Modal Content */}
            <motion.div
              initial={{ scale: 0.9, opacity: 0, y: 20 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.9, opacity: 0, y: 20 }}
              className="relative w-full max-w-lg overflow-hidden card bg-[var(--color-bg-card)] border-[var(--color-border-default)] shadow-2xl"
              style={{ border: '2px solid var(--color-border-default)' }}
            >
              {/* Header */}
              <div className="flex items-center justify-between p-5 border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-secondary)]">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-5 h-5 text-[var(--color-accent)]" />
                  <h3 className="text-sm font-bold uppercase tracking-widest text-[var(--color-text-primary)]">
                    Confirme seu Pagamento
                  </h3>
                </div>
                <button 
                  onClick={() => {
                    setCheckout(null)
                    setReconcileMessage(null)
                  }}
                  className="p-1 hover:bg-white/10 rounded-full transition-colors"
                >
                  <X className="w-5 h-5 text-[var(--color-text-muted)]" />
                </button>
              </div>

              <div className="p-6">
                <div className="text-center mb-6">
                   <h4 className="text-sm font-bold uppercase tracking-widest text-[var(--color-accent)] mb-1">Pagamento PIX</h4>
                   <p className="text-[0.65rem] text-[var(--color-text-muted)] uppercase tracking-tight">Escaneie o QR Code ou use o Copia e Cola abaixo</p>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-[200px,1fr] gap-6 items-center">
                  <div className="relative mx-auto w-44 h-44 p-2 bg-white rounded-xl shadow-[0_0_30px_rgba(201,168,76,0.1)]">
                    <img src={`data:image/png;base64,${checkout.pix_qr_code}`} alt="QR PIX" className="w-full h-full object-contain" />
                  </div>
                  <div className="space-y-4">
                    <div className="p-3 border rounded-xl" style={{ borderColor: 'var(--color-border-subtle)', background: 'var(--color-bg-primary)' }}>
                      <p className="text-xs text-[var(--color-text-muted)] uppercase tracking-widest mb-1">Valor Total</p>
                      <p className="text-2xl font-bold" style={{ color: 'var(--color-gold)' }}>R$ {checkout.amount.toFixed(2)}</p>
                    </div>

                    <div className="space-y-2">
                      <div className="flex items-center justify-between">
                         <span className="text-[0.6rem] uppercase text-[var(--color-text-muted)]">PIX Copia e Cola</span>
                         {copied && <span className="text-[0.6rem] text-[var(--color-success)] uppercase font-bold animate-pulse">Copiado!</span>}
                      </div>
                      <div 
                        onClick={copyPix}
                        className="flex items-center gap-3 p-3 rounded-lg bg-[var(--color-bg-primary)] border border-[var(--color-border-default)] cursor-pointer hover:border-[var(--color-accent)] transition-all group"
                      >
                        <p className="text-[0.6rem] text-[var(--color-text-secondary)] truncate flex-1 uppercase tracking-tighter">
                          {checkout.pix_payload}
                        </p>
                        <Copy className="w-3.5 h-3.5 text-[var(--color-accent)] group-hover:scale-110 transition-transform" />
                      </div>
                    </div>

                    <div className="pt-2">
                      <button
                        onClick={() => checkPaymentMutation.mutate()}
                        className="w-full py-3 rounded-xl flex items-center justify-center gap-2 font-bold text-xs uppercase tracking-widest shadow-lg transition-all hover:-translate-y-0.5"
                        style={{ background: 'var(--gradient-accent)', color: '#000' }}
                      >
                        {checkPaymentMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <QrCode className="w-4 h-4" />}
                        Já paguei, atualizar status!
                      </button>
                    </div>
                    {reconcileMessage && (
                      <p className="text-[0.65rem] text-center" style={{ color: 'var(--color-warning)' }}>
                        {reconcileMessage}
                      </p>
                    )}
                  </div>
                </div>
              </div>

              {/* Footer Decor */}
              <div className="h-1 w-full flex">
                 <div className="h-full flex-1 bg-[var(--color-accent)] opacity-20" />
                 <div className="h-full flex-1 bg-[var(--color-accent)] opacity-50" />
                 <div className="h-full flex-1 bg-[var(--color-accent)]" />
                 <div className="h-full flex-1 bg-[var(--color-neon)]" />
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}

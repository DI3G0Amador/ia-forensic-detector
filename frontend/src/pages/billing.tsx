import { useMemo, useRef, useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Loader2, QrCode, Copy, BadgeInfo, X, ShieldAlert, CreditCard, Calendar, Ban, ChevronDown, ChevronUp, Receipt } from 'lucide-react'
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
  payment_method?: string
  next_billing_date?: string | null
  next_billing_amount?: number
}

interface CheckoutResponse {
  purchase_id: string
  pix_payload: string
  pix_qr_code: string
  amount: number
}

interface PurchaseRecord {
  id: string
  type: string
  amount: number
  status: string
  target_id: string
  created: string
}

const TYPE_LABELS: Record<string, string> = {
  credit_pack: 'Pacote de Créditos',
  subscription_plan: 'Assinatura',
  premium_report: 'Relatório Premium',
}

const STATUS_STYLES: Record<string, { bg: string; color: string; label: string }> = {
  paid: { bg: 'rgba(52, 211, 153, 0.1)', color: 'var(--color-success)', label: 'Pago' },
  pending: { bg: 'rgba(251, 191, 36, 0.1)', color: 'var(--color-warning)', label: 'Pendente' },
  expired: { bg: 'rgba(244, 63, 94, 0.1)', color: 'var(--color-danger)', label: 'Expirado' },
}

export function BillingPage() {
  const queryClient = useQueryClient()
  const [checkout, setCheckout] = useState<CheckoutResponse | null>(null)
  const [copied, setCopied] = useState(false)
  const [reconcileMessage, setReconcileMessage] = useState<string | null>(null)
  const [cpfCnpj, setCpfCnpj] = useState('')
  const [showCancelModal, setShowCancelModal] = useState(false)
  const [showHistory, setShowHistory] = useState(false)
  const [cpfShake, setCpfShake] = useState(false)
  const cpfInputRef = useRef<HTMLInputElement>(null)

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

  const historyQuery = useQuery({
    queryKey: ['billing-history'],
    queryFn: async () => {
      const res = await api.get<{ items: PurchaseRecord[] }>('/payments/history')
      return res.data.items
    },
    enabled: showHistory,
  })

  const subscribeMutation = useMutation({
    mutationFn: async (planId: PlanId) => {
      const normalized = normalizeCpfCnpj(cpfCnpj)
      if (!isValidCpfCnpj(normalized)) {
        cpfInputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
        setTimeout(() => { cpfInputRef.current?.focus(); setCpfShake(true); setTimeout(() => setCpfShake(false), 600) }, 400)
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
        cpfInputRef.current?.scrollIntoView({ behavior: 'smooth', block: 'center' })
        setTimeout(() => { cpfInputRef.current?.focus(); setCpfShake(true); setTimeout(() => setCpfShake(false), 600) }, 400)
        throw new Error('Informe CPF/CNPJ válido para gerar cobrança do pacote.')
      }
      const res = await api.post<CheckoutResponse>(`/payments/buy-credits/${packId}`, { cpf_cnpj: normalized })
      return res.data
    },
    onSuccess: (data) => setCheckout(data),
  })

  const cancelMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post('/payments/cancel')
      return res.data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['billing-me'] })
      queryClient.invalidateQueries({ queryKey: ['credits'] })
      setShowCancelModal(false)
    },
  })

  const checkPaymentMutation = useMutation({
    mutationFn: async () => {
      const res = await api.post<{ pending_total: number; checked: number; processed: number; errors: string[] }>('/payments/reconcile-pending')
      return res.data
    },
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['billing-me'] })
      queryClient.invalidateQueries({ queryKey: ['credits'] })
      queryClient.invalidateQueries({ queryKey: ['billing-history'] })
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
  const isPaidPlan = currentPlan !== 'free'
  const actionError =
    (subscribeMutation.error as Error | null)?.message ||
    (buyPackMutation.error as Error | null)?.message ||
    (cancelMutation.error as Error | null)?.message ||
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

  const formatDate = (dateStr: string | null | undefined) => {
    if (!dateStr) return '—'
    try {
      return new Date(dateStr).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit', year: 'numeric' })
    } catch {
      return dateStr
    }
  }

  return (
      <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>Assinaturas e Pagamentos</h1>
        <p className="text-sm mt-1" style={{ color: 'var(--color-text-muted)' }}>
          Gerencie seu plano mensal e compre pacotes avulsos com pagamento PIX.
        </p>
      </div>

      {/* ─── Seu plano atual + Próximo pagamento + Forma de pagamento ─── */}
      <div className="card p-5">
        <h2 className="text-base font-semibold mb-3" style={{ color: 'var(--color-text-primary)' }}>Seu plano atual</h2>
        {meQuery.isLoading ? (
          <div className="flex items-center gap-2 text-sm" style={{ color: 'var(--color-text-muted)' }}>
            <Loader2 className="w-4 h-4 animate-spin" /> Carregando dados da assinatura...
          </div>
        ) : (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-sm">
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
              <div className="rounded-lg p-3 border" style={{ borderColor: 'var(--color-border-subtle)' }}>
                <div className="flex items-center gap-1.5">
                  <CreditCard className="w-3 h-3" style={{ color: 'var(--color-text-muted)' }} />
                  <p className="text-xs uppercase" style={{ color: 'var(--color-text-muted)' }}>Pagamento</p>
                </div>
                <p className="font-semibold" style={{ color: 'var(--color-text-primary)' }}>PIX</p>
              </div>
            </div>

            {/* Próximo pagamento (só para planos pagos) */}
            {isPaidPlan && meQuery.data?.next_billing_date && (
              <div className="mt-3 rounded-lg p-3 border flex items-center justify-between" style={{ borderColor: 'var(--color-accent)', background: 'var(--color-accent-glow)' }}>
                <div className="flex items-center gap-2">
                  <Calendar className="w-4 h-4" style={{ color: 'var(--color-accent)' }} />
                  <div>
                    <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>Próxima cobrança</p>
                    <p className="text-sm font-semibold" style={{ color: 'var(--color-text-primary)' }}>
                      R$ {(meQuery.data.next_billing_amount ?? 0).toFixed(2)} em {formatDate(meQuery.data.next_billing_date)} via PIX
                    </p>
                  </div>
                </div>
              </div>
            )}

            {/* Cancelar assinatura (só para planos pagos) */}
            {isPaidPlan && (
              <div className="mt-3 flex justify-end">
                <button
                  onClick={() => setShowCancelModal(true)}
                  className="flex items-center gap-1.5 text-xs cursor-pointer transition-colors hover:opacity-80 px-3 py-1.5 rounded-lg border"
                  style={{ color: 'var(--color-danger)', borderColor: 'rgba(244, 63, 94, 0.3)' }}
                >
                  <Ban className="w-3.5 h-3.5" />
                  Cancelar assinatura
                </button>
              </div>
            )}
          </>
        )}

        <div
          className={`mt-4 rounded-lg border p-3 transition-all duration-300${cpfShake ? ' ring-2 ring-red-500/50' : ''}`}
          style={{
            borderColor: cpfShake ? 'var(--color-danger)' : 'var(--color-border-subtle)',
            animation: cpfShake ? 'shake 0.5s ease-in-out' : 'none',
          }}
        >
          <p className="text-xs uppercase mb-2" style={{ color: cpfShake ? 'var(--color-danger)' : 'var(--color-text-muted)' }}>
            {cpfShake ? '⚠️ Preencha o documento antes de comprar' : 'Documento para cobrança (CPF/CNPJ)'}
          </p>
          <input
            ref={cpfInputRef}
            value={cpfCnpj}
            onChange={(e) => setCpfCnpj(formatCpfCnpj(e.target.value))}
            placeholder="Digite CPF ou CNPJ"
            inputMode="numeric"
            maxLength={18}
            className="w-full px-3 py-2 rounded-lg bg-[var(--color-bg-primary)] border border-[var(--color-border-default)] text-sm"
            style={{
              color: 'var(--color-text-primary)',
              borderColor: cpfShake ? 'var(--color-danger)' : undefined,
            }}
          />
        </div>
      </div>

      {actionError && (
        <div className="card p-4 border" style={{ borderColor: 'rgba(239,68,68,0.35)', background: 'rgba(239,68,68,0.08)' }}>
          <p className="text-sm" style={{ color: 'rgb(248,113,113)' }}>{actionError}</p>
        </div>
      )}

      {/* ─── Histórico de pagamentos ─── */}
      <div className="card p-5">
        <button
          onClick={() => setShowHistory(!showHistory)}
          className="w-full flex items-center justify-between cursor-pointer"
        >
          <div className="flex items-center gap-2">
            <Receipt className="w-4 h-4" style={{ color: 'var(--color-accent)' }} />
            <h2 className="text-base font-semibold" style={{ color: 'var(--color-text-primary)' }}>Histórico de pagamentos</h2>
          </div>
          {showHistory ? <ChevronUp className="w-4 h-4" style={{ color: 'var(--color-text-muted)' }} /> : <ChevronDown className="w-4 h-4" style={{ color: 'var(--color-text-muted)' }} />}
        </button>

        <AnimatePresence>
          {showHistory && (
            <motion.div
              initial={{ height: 0, opacity: 0 }}
              animate={{ height: 'auto', opacity: 1 }}
              exit={{ height: 0, opacity: 0 }}
              transition={{ duration: 0.2 }}
              className="overflow-hidden"
            >
              <div className="mt-4">
                {historyQuery.isLoading ? (
                  <div className="flex items-center gap-2 text-sm py-4" style={{ color: 'var(--color-text-muted)' }}>
                    <Loader2 className="w-4 h-4 animate-spin" /> Carregando...
                  </div>
                ) : !historyQuery.data?.length ? (
                  <p className="text-sm py-4" style={{ color: 'var(--color-text-muted)' }}>Nenhum pagamento realizado.</p>
                ) : (
                  <div className="space-y-2">
                    {historyQuery.data.map((item) => {
                      const style = STATUS_STYLES[item.status] || STATUS_STYLES.pending
                      return (
                        <div key={item.id} className="flex items-center justify-between p-3 rounded-lg border text-sm" style={{ borderColor: 'var(--color-border-subtle)' }}>
                          <div className="flex-1 min-w-0">
                            <p className="font-medium truncate" style={{ color: 'var(--color-text-primary)' }}>
                              {TYPE_LABELS[item.type] || item.type}
                            </p>
                            <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>{formatDate(item.created)}</p>
                          </div>
                          <div className="flex items-center gap-3 shrink-0">
                            <span className="font-bold" style={{ color: 'var(--color-gold)' }}>R$ {Number(item.amount).toFixed(2)}</span>
                            <span className="text-xs px-2 py-0.5 rounded-full" style={{ background: style.bg, color: style.color }}>{style.label}</span>
                          </div>
                        </div>
                      )
                    })}
                  </div>
                )}
              </div>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      {/* ─── Planos mensais ─── */}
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

      {/* ─── Pacotes avulsos ─── */}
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

      {/* ─── Modal PIX Checkout ─── */}
      <AnimatePresence>
        {checkout && (
          <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
            <motion.div 
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              exit={{ opacity: 0 }}
              onClick={() => { setCheckout(null); setReconcileMessage(null) }}
              className="absolute inset-0 bg-black/80 backdrop-blur-sm"
            />
            <motion.div
              initial={{ scale: 0.9, opacity: 0, y: 20 }}
              animate={{ scale: 1, opacity: 1, y: 0 }}
              exit={{ scale: 0.9, opacity: 0, y: 20 }}
              className="relative w-full max-w-lg overflow-hidden card bg-[var(--color-bg-card)] border-[var(--color-border-default)] shadow-2xl"
              style={{ border: '2px solid var(--color-border-default)' }}
            >
              <div className="flex items-center justify-between p-5 border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-secondary)]">
                <div className="flex items-center gap-2">
                  <ShieldAlert className="w-5 h-5 text-[var(--color-accent)]" />
                  <h3 className="text-sm font-bold uppercase tracking-widest text-[var(--color-text-primary)]">
                    Confirme seu Pagamento
                  </h3>
                </div>
                <button onClick={() => { setCheckout(null); setReconcileMessage(null) }} className="p-1 hover:bg-white/10 rounded-full transition-colors">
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
                      <div onClick={copyPix} className="flex items-center gap-3 p-3 rounded-lg bg-[var(--color-bg-primary)] border border-[var(--color-border-default)] cursor-pointer hover:border-[var(--color-accent)] transition-all group">
                        <p className="text-[0.6rem] text-[var(--color-text-secondary)] truncate flex-1 uppercase tracking-tighter">{checkout.pix_payload}</p>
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
                      <p className="text-[0.65rem] text-center" style={{ color: 'var(--color-warning)' }}>{reconcileMessage}</p>
                    )}
                  </div>
                </div>
              </div>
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

      {/* ─── Modal Cancelar Assinatura ─── */}
      <AnimatePresence>
        {showCancelModal && (
          <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
            <motion.div
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}
              onClick={() => setShowCancelModal(false)}
              className="absolute inset-0 bg-black/80 backdrop-blur-sm"
            />
            <motion.div
              initial={{ scale: 0.9, opacity: 0 }} animate={{ scale: 1, opacity: 1 }} exit={{ scale: 0.9, opacity: 0 }}
              className="relative w-full max-w-md card p-6"
              style={{ border: '2px solid rgba(244, 63, 94, 0.3)' }}
            >
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-full flex items-center justify-center" style={{ background: 'rgba(244, 63, 94, 0.1)' }}>
                  <Ban className="w-5 h-5" style={{ color: 'var(--color-danger)' }} />
                </div>
                <div>
                  <h3 className="text-lg font-bold" style={{ color: 'var(--color-text-primary)' }}>Cancelar assinatura</h3>
                  <p className="text-xs" style={{ color: 'var(--color-text-muted)' }}>Esta ação não pode ser desfeita</p>
                </div>
              </div>

              <p className="text-sm mb-6" style={{ color: 'var(--color-text-secondary)' }}>
                Ao cancelar, você voltará ao <strong>plano gratuito</strong> com 3 créditos diários. 
                Seus créditos restantes do plano atual serão perdidos.
              </p>

              {cancelMutation.error && (
                <div className="mb-4 p-3 rounded-lg text-sm" style={{ background: 'rgba(239,68,68,0.08)', color: 'var(--color-danger)' }}>
                  {(cancelMutation.error as Error).message}
                </div>
              )}

              <div className="flex gap-3">
                <button
                  onClick={() => setShowCancelModal(false)}
                  className="flex-1 py-2 rounded-lg text-sm font-medium border cursor-pointer"
                  style={{ borderColor: 'var(--color-border-default)', color: 'var(--color-text-secondary)' }}
                >
                  Manter plano
                </button>
                <button
                  onClick={() => cancelMutation.mutate()}
                  disabled={cancelMutation.isPending}
                  className="flex-1 py-2 rounded-lg text-sm font-semibold flex items-center justify-center gap-2 cursor-pointer"
                  style={{ background: 'rgba(244, 63, 94, 0.15)', color: 'var(--color-danger)', border: '1px solid rgba(244, 63, 94, 0.3)' }}
                >
                  {cancelMutation.isPending ? <Loader2 className="w-4 h-4 animate-spin" /> : null}
                  Sim, cancelar
                </button>
              </div>
            </motion.div>
          </div>
        )}
      </AnimatePresence>
    </div>
  )
}

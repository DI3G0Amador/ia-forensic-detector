import { useEffect, useState } from 'react'
import { motion, AnimatePresence } from 'framer-motion'
import { 
  X, 
  Copy, 
  CheckCircle2, 
  CreditCard, 
  ShieldAlert, 
  Loader2,
  ChevronRight,
  Info
} from 'lucide-react'
import { useAuthStore } from '@/stores/auth-store'
import { formatCpfCnpj, isValidCpfCnpj, normalizeCpfCnpj } from '@/lib/cpf-cnpj'

interface DownloadModalProps {
  isOpen: boolean
  onClose: () => void
  analysisId: string
  plan: 'free' | 'basic' | 'advanced' | 'pro' | null
  reportsRemaining: number
}

type ModalStatus = 'idle' | 'generating' | 'payment_pending' | 'success' | 'error'

async function readErrorMessage(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json()
    if (typeof data?.message === 'string') return data.message
    if (data?.detail && typeof data.detail === 'string') return data.detail
  } catch {
    // ignore parse errors
  }
  return fallback
}

export function DownloadModal({ isOpen, onClose, analysisId, plan, reportsRemaining }: DownloadModalProps) {
  const { token } = useAuthStore()
  const [status, setStatus] = useState<ModalStatus>('idle')
  const [pixData, setPixData] = useState<{ payload: string; qrCode: string } | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)
  const [cpfCnpj, setCpfCnpj] = useState('')

  // Reset status ao abrir
  useEffect(() => {
    if (isOpen) {
      setStatus('idle')
      setError(null)
      setPixData(null)
      setCpfCnpj('')
    }
  }, [isOpen])

  const hasCredits = plan === 'advanced' || plan === 'pro' || reportsRemaining > 0

  const handleStartPurchase = async () => {
    if (!analysisId || !token) {
      setError('ID de análise ou Sessão não encontrada.')
      setStatus('error')
      return
    }

    setStatus('generating')
    setError(null)

    const normalized = normalizeCpfCnpj(cpfCnpj)
    if (!isValidCpfCnpj(normalized)) {
      setError('Informe um CPF/CNPJ válido para cobrança.')
      setStatus('idle')
      return
    }
    
    try {
      const res = await fetch(`/api/payments/buy-report/${analysisId}`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${token}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ cpf_cnpj: normalized }),
      })

      if (!res.ok) {
        const msg = await readErrorMessage(res, 'Falha ao gerar cobrança PIX.')
        throw new Error(msg)
      }
      
      const data = await res.json()
      setPixData({
        payload: data.pix_payload,
        qrCode: data.pix_qr_code
      })
      setStatus('payment_pending')
    } catch (err: any) {
      setError(err.message)
      setStatus('error')
    }
  }

  const handleDownload = async () => {
    if (!analysisId || !token) {
        alert('Sessão expirada ou ID inválido. Tente novamente.')
        return
    }

    try {
      const res = await fetch(`/api/report/${analysisId}/download`, {
        headers: { 'Authorization': `Bearer ${token}` }
      })
      
      if (!res.ok) {
          const msg = await readErrorMessage(res, 'Falha no download. Verifique seus créditos.')
          if (res.status === 402) {
              setError(msg)
              setStatus('idle') // Volta pro início se não pagou
              return
          }
          setError(msg)
          setStatus('error')
          return
      }
      
      const blob = await res.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `laudo_forense_${analysisId}.pdf`
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      onClose()
    } catch (err: any) {
      setError(err.message ?? 'Erro inesperado no download.')
      setStatus('error')
    }
  }

  const copyToClipboard = () => {
    if (!pixData?.payload) return
    navigator.clipboard.writeText(pixData.payload)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const checkPaymentStatus = async () => {
      // Simplificação: apenas tentamos o download. 
      // Se o backend liberar, é porque foi pago.
      handleDownload()
  }

  if (!isOpen) return null

  return (
    <AnimatePresence>
      <div className="fixed inset-0 z-[100] flex items-center justify-center p-4">
        {/* Backdrop */}
        <motion.div 
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          className="absolute inset-0 bg-black/80 backdrop-blur-sm"
        />

        {/* Modal Content */}
        <motion.div
          initial={{ scale: 0.9, opacity: 0, y: 20 }}
          animate={{ scale: 1, opacity: 1, y: 0 }}
          exit={{ scale: 0.9, opacity: 0, y: 20 }}
          className="relative w-full max-w-md overflow-hidden card bg-[var(--color-bg-card)] border-[var(--color-border-default)] shadow-2xl"
          style={{ border: '2px solid var(--color-border-default)' }}
        >
          {/* Header */}
          <div className="flex items-center justify-between p-5 border-b border-[var(--color-border-subtle)] bg-[var(--color-bg-secondary)]">
            <div className="flex items-center gap-2">
              <ShieldAlert className="w-5 h-5 text-[var(--color-accent)]" />
              <h3 className="text-sm font-bold uppercase tracking-widest text-[var(--color-text-primary)]">
                Laudo Forense PDF
              </h3>
            </div>
            <button onClick={onClose} className="p-1 hover:bg-white/10 rounded-full transition-colors">
              <X className="w-5 h-5 text-[var(--color-text-muted)]" />
            </button>
          </div>

          <div className="p-6">
            {/* IDLE STATE */}
            {status === 'idle' && (
              <div className="space-y-6">
                {error && (
                  <div className="p-3 rounded-lg border border-red-500/30 bg-red-500/10">
                    <p className="text-xs text-red-400">{error}</p>
                  </div>
                )}
                <div className="text-center">
                  <p className="text-sm text-[var(--color-text-secondary)] leading-relaxed">
                    Para baixar este laudo com validade jurídica e todas as provas técnicas, escolha uma opção abaixo.
                  </p>
                </div>

                <div className="space-y-3">
                  <div className="p-3 rounded-lg border" style={{ borderColor: 'var(--color-border-subtle)' }}>
                    <p className="text-[0.65rem] mb-2 uppercase tracking-widest" style={{ color: 'var(--color-text-muted)' }}>
                      CPF/CNPJ para cobrança avulsa
                    </p>
                    <input
                      value={cpfCnpj}
                      onChange={(e) => setCpfCnpj(formatCpfCnpj(e.target.value))}
                      placeholder="Somente para esta cobrança"
                      inputMode="numeric"
                      maxLength={18}
                      className="w-full px-3 py-2 rounded-lg bg-[var(--color-bg-primary)] border border-[var(--color-border-default)] text-sm"
                      style={{ color: 'var(--color-text-primary)' }}
                    />
                  </div>

                  {hasCredits ? (
                    <button 
                      onClick={handleDownload}
                      className="w-full flex items-center justify-between p-4 rounded-xl border border-[var(--color-success)] bg-[var(--color-success-glow)] group hover:bg-[var(--color-success)]/20 transition-all"
                    >
                      <div className="flex items-center gap-3">
                        <CheckCircle2 className="w-6 h-6 text-[var(--color-success)]" />
                        <div className="text-left">
                          <p className="text-sm font-bold text-[var(--color-success)]">Usar Crédito de Relatório</p>
                          <p className="text-[0.65rem] text-[var(--color-success)]/80 uppercase tracking-tighter">
                            {plan === 'pro' || plan === 'advanced' ? 'Assinatura Ativa (Ilimitado)' : `${reportsRemaining} relatórios disponíveis`}
                          </p>
                        </div>
                      </div>
                      <ChevronRight className="w-4 h-4 text-[var(--color-success)] group-hover:translate-x-1 transition-transform" />
                    </button>
                  ) : (
                    <div className="p-4 rounded-xl border border-[var(--color-border-subtle)] bg-[var(--color-bg-primary)] opacity-50 relative overflow-hidden text-center">
                       <p className="text-xs text-[var(--color-text-muted)] italic">Nenhum crédito de plano disponível</p>
                    </div>
                  )}

                  <button 
                    onClick={handleStartPurchase}
                    className="w-full flex items-center justify-between p-4 rounded-xl border border-[var(--color-accent)] bg-[var(--color-accent-glow)] group hover:border-[var(--color-accent)] transition-all"
                    style={{ background: 'linear-gradient(135deg, var(--color-accent-glow) 0%, transparent 100%)' }}
                  >
                    <div className="flex items-center gap-3">
                      <CreditCard className="w-6 h-6 text-[var(--color-accent)]" />
                      <div className="text-left">
                        <p className="text-sm font-bold text-[var(--color-text-primary)]">Compra Individual</p>
                        <p className="text-[0.7rem] font-mono text-[var(--color-accent)]">R$ 49,90 via PIX</p>
                      </div>
                    </div>
                    <div className="flex items-center gap-1 text-[var(--color-accent)] font-bold text-xs uppercase tracking-widest">
                      Pagar
                      <ChevronRight className="w-4 h-4 group-hover:translate-x-1 transition-transform" />
                    </div>
                  </button>
                </div>

                <div className="flex items-center gap-2 p-3 rounded-lg bg-[var(--color-bg-secondary)] border border-[var(--color-border-subtle)]">
                   <Info className="w-4 h-4 text-[var(--color-neon)] shrink-0" />
                   <p className="text-[0.65rem] text-[var(--color-text-muted)]">
                     O laudo premium inclui assinaturas digitais, análise microscópica de cada agente e certificação de não-IA se o veredito for Real.
                   </p>
                </div>
              </div>
            )}

            {/* GENERATING / LOADING STATE */}
            {status === 'generating' && (
              <div className="py-12 flex flex-col items-center justify-center text-center">
                <div className="relative mb-6">
                  <Loader2 className="w-12 h-12 text-[var(--color-accent)] animate-spin" />
                  <div className="absolute inset-0 blur-xl bg-[var(--color-accent)]/20 animate-pulse" />
                </div>
                <h4 className="text-sm font-bold uppercase tracking-widest mb-2">Gerando Cobrança</h4>
                <p className="text-xs text-[var(--color-text-muted)] font-mono">ESTABELECENDO CONEXÃO SEGURA COM GATEWAY...</p>
              </div>
            )}

            {/* PAYMENT PENDING STATE */}
            {status === 'payment_pending' && pixData && (
              <div className="space-y-6">
                 <div className="text-center">
                   <h4 className="text-sm font-bold uppercase tracking-widest text-[var(--color-accent)] mb-1 text-center">Pagamento PIX</h4>
                   <p className="text-[0.65rem] text-[var(--color-text-muted)] uppercase tracking-tight">Escaneie o QR Code ou use o Copia e Cola abaixo</p>
                 </div>

                 {/* QR CODE CONTAINER */}
                 <div className="relative mx-auto w-48 h-48 p-2 bg-white rounded-xl shadow-[0_0_30px_rgba(201,168,76,0.1)]">
                    <img 
                      src={`data:image/png;base64,${pixData.qrCode}`} 
                      alt="PIX QR Code" 
                      className="w-full h-full object-contain"
                    />
                    <div className="absolute inset-0 bg-transparent scan-animation pointer-events-none" />
                 </div>

                 <div className="space-y-3">
                   {/* COPIA E COLA */}
                   <div className="flex flex-col gap-1.5 font-mono">
                      <div className="flex items-center justify-between">
                         <span className="text-[0.6rem] uppercase text-[var(--color-text-muted)]">PIX Copia e Cola</span>
                         {copied && <span className="text-[0.6rem] text-[var(--color-success)] uppercase font-bold animate-pulse">Copiado!</span>}
                      </div>
                      <div 
                        onClick={copyToClipboard}
                        className="flex items-center gap-3 p-3 rounded-lg bg-[var(--color-bg-primary)] border border-[var(--color-border-default)] cursor-pointer hover:border-[var(--color-accent)] transition-all group"
                      >
                        <p className="text-[0.6rem] text-[var(--color-text-secondary)] truncate flex-1 uppercase tracking-tighter">
                          {pixData.payload}
                        </p>
                        <Copy className="w-3.5 h-3.5 text-[var(--color-accent)] group-hover:scale-110 transition-transform" />
                      </div>
                   </div>

                   <button 
                    onClick={checkPaymentStatus}
                    className="w-full py-4 rounded-xl flex items-center justify-center gap-2 font-bold text-xs uppercase tracking-widest shadow-lg transition-all hover:-translate-y-0.5"
                    style={{ background: 'var(--gradient-accent)', color: '#000' }}
                   >
                     Já paguei. Verificar!
                   </button>
                   
                   <p className="text-[0.6rem] text-center text-[var(--color-text-muted)] italic">
                     Após o pagamento, o download será liberado automaticamente.
                   </p>
                 </div>
              </div>
            )}

            {/* ERROR STATE */}
            {status === 'error' && (
              <div className="py-8 text-center space-y-4">
                <div className="w-12 h-12 bg-red-500/10 rounded-full flex items-center justify-center mx-auto border border-red-500/20">
                  <X className="w-6 h-6 text-red-500" />
                </div>
                <h4 className="text-sm font-bold text-red-500 uppercase">Erro na Operação</h4>
                <p className="text-xs text-[var(--color-text-muted)]">{error ?? 'Não foi possível gerar a cobrança.'}</p>
                <button 
                  onClick={() => setStatus('idle')}
                  className="px-6 py-2 rounded-lg bg-[var(--color-bg-secondary)] border border-[var(--color-border-default)] text-xs font-bold"
                >
                  Tentar Novamente
                </button>
              </div>
            )}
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
    </AnimatePresence>
  )
}

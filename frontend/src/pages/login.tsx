import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { zodResolver } from '@hookform/resolvers/zod'
import { z } from 'zod'
import { useNavigate, Link } from 'react-router-dom'
import { useAuthStore } from '@/stores/auth-store'
import pb from '@/lib/pocketbase'
import { Eye, EyeOff, Loader2, ArrowLeft, Mail } from 'lucide-react'

const loginSchema = z.object({
  email: z.string().email('Email inválido'),
  password: z.string().min(6, 'Mínimo 6 caracteres'),
})

type LoginForm = z.infer<typeof loginSchema>

export function LoginPage() {
  const [showPassword, setShowPassword] = useState(false)
  const [showForgot, setShowForgot] = useState(false)
  const [forgotEmail, setForgotEmail] = useState('')
  const [forgotLoading, setForgotLoading] = useState(false)
  const [forgotSuccess, setForgotSuccess] = useState(false)
  const [forgotError, setForgotError] = useState<string | null>(null)
  const { login, isLoading, error, clearError } = useAuthStore()
  const navigate = useNavigate()

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  })

  const onSubmit = async (data: LoginForm) => {
    clearError()
    await login(data.email, data.password)
    const token = localStorage.getItem('auth_token')
    if (token) navigate('/dashboard')
  }

  const handleForgotPassword = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!forgotEmail) return
    setForgotLoading(true)
    setForgotError(null)
    try {
      await pb.collection('users').requestPasswordReset(forgotEmail)
      setForgotSuccess(true)
    } catch {
      setForgotError('Não foi possível enviar o email. Verifique o endereço e tente novamente.')
    } finally {
      setForgotLoading(false)
    }
  }

  return (
    <div
      className="min-h-screen flex items-center justify-center px-4"
      style={{ background: 'var(--gradient-forensic)' }}
    >
      <div className="w-full max-w-md">
        {/* Logo */}
        <div className="text-center mb-8">
          <img
            src="/logo.jpg"
            alt="ExplorAI Forense"
            className="w-20 h-20 rounded-2xl object-cover mx-auto mb-4 logo-ring"
          />
          <h1 className="text-3xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            Explor<span style={{ color: 'var(--color-accent)' }}>AI</span>
          </h1>
          <p className="mt-1 text-sm font-medium tracking-widest uppercase" style={{ color: 'var(--color-gold)' }}>
            Forense
          </p>
          <p className="mt-2 text-sm" style={{ color: 'var(--color-text-muted)' }}>
            Detector forense de imagens geradas por IA
          </p>
        </div>

        {/* Card */}
        <div className="card p-8">
          {showForgot ? (
            /* ─── Esqueci minha senha ─── */
            <>
              <button
                type="button"
                onClick={() => { setShowForgot(false); setForgotSuccess(false); setForgotError(null) }}
                className="flex items-center gap-1.5 text-sm mb-5 cursor-pointer transition-colors hover:opacity-80"
                style={{ color: 'var(--color-accent)' }}
              >
                <ArrowLeft className="w-4 h-4" />
                Voltar ao login
              </button>

              <h2 className="text-xl font-semibold mb-2" style={{ color: 'var(--color-text-primary)' }}>
                Recuperar senha
              </h2>
              <p className="text-sm mb-6" style={{ color: 'var(--color-text-muted)' }}>
                Digite seu email e enviaremos um link para redefinir sua senha.
              </p>

              {forgotSuccess ? (
                <div
                  className="p-4 rounded-lg text-sm flex items-start gap-3"
                  style={{
                    background: 'rgba(52, 211, 153, 0.1)',
                    color: 'var(--color-success)',
                    border: '1px solid rgba(52, 211, 153, 0.3)',
                  }}
                >
                  <Mail className="w-5 h-5 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-medium">Email enviado!</p>
                    <p className="mt-1 opacity-80">
                      Se o email <strong>{forgotEmail}</strong> estiver cadastrado, você receberá um link para redefinir sua senha.
                    </p>
                  </div>
                </div>
              ) : (
                <form onSubmit={handleForgotPassword} className="space-y-5">
                  {forgotError && (
                    <div
                      className="p-3 rounded-lg text-sm"
                      style={{
                        background: 'var(--color-danger-glow)',
                        color: 'var(--color-danger)',
                        border: '1px solid rgba(244, 63, 94, 0.3)',
                      }}
                    >
                      {forgotError}
                    </div>
                  )}

                  <div>
                    <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                      Email
                    </label>
                    <input
                      type="email"
                      className="input-field"
                      placeholder="seu@email.com"
                      value={forgotEmail}
                      onChange={(e) => setForgotEmail(e.target.value)}
                      required
                    />
                  </div>

                  <button type="submit" className="btn-primary w-full flex items-center justify-center gap-2" disabled={forgotLoading}>
                    {forgotLoading ? (
                      <>
                        <Loader2 className="w-4 h-4 animate-spin" />
                        Enviando...
                      </>
                    ) : (
                      'Enviar link de recuperação'
                    )}
                  </button>
                </form>
              )}
            </>
          ) : (
            /* ─── Login normal ─── */
            <>
              <h2 className="text-xl font-semibold mb-6" style={{ color: 'var(--color-text-primary)' }}>
                Entrar na conta
              </h2>

              <form onSubmit={handleSubmit(onSubmit)} className="space-y-5">
                {error && (
                  <div
                    className="p-3 rounded-lg text-sm"
                    style={{
                      background: 'var(--color-danger-glow)',
                      color: 'var(--color-danger)',
                      border: '1px solid rgba(244, 63, 94, 0.3)',
                    }}
                  >
                    {error}
                  </div>
                )}

                <div>
                  <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                    Email
                  </label>
                  <input
                    type="email"
                    className="input-field"
                    placeholder="seu@email.com"
                    {...register('email')}
                  />
                  {errors.email && (
                    <p className="text-xs mt-1" style={{ color: 'var(--color-danger)' }}>
                      {errors.email.message}
                    </p>
                  )}
                </div>

                <div>
                  <label className="block text-sm font-medium mb-1.5" style={{ color: 'var(--color-text-secondary)' }}>
                    Senha
                  </label>
                  <div className="relative">
                    <input
                      type={showPassword ? 'text' : 'password'}
                      className="input-field pr-10"
                      placeholder="••••••••"
                      {...register('password')}
                    />
                    <button
                      type="button"
                      onClick={() => setShowPassword(!showPassword)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 cursor-pointer"
                      style={{ color: 'var(--color-text-muted)' }}
                    >
                      {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                  {errors.password && (
                    <p className="text-xs mt-1" style={{ color: 'var(--color-danger)' }}>
                      {errors.password.message}
                    </p>
                  )}
                </div>

                {/* Esqueci minha senha */}
                <div className="text-right">
                  <button
                    type="button"
                    onClick={() => { setShowForgot(true); clearError() }}
                    className="text-xs cursor-pointer transition-colors hover:opacity-80"
                    style={{ color: 'var(--color-accent)' }}
                  >
                    Esqueci minha senha
                  </button>
                </div>

                <button type="submit" className="btn-primary w-full flex items-center justify-center gap-2" disabled={isLoading}>
                  {isLoading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Entrando...
                    </>
                  ) : (
                    'Entrar'
                  )}
                </button>
              </form>

              <p className="text-center mt-6 text-sm" style={{ color: 'var(--color-text-muted)' }}>
                Não tem conta?{' '}
                <Link to="/register" className="font-medium" style={{ color: 'var(--color-accent)' }}>
                  Criar conta grátis
                </Link>
              </p>
            </>
          )}
        </div>
      </div>
    </div>
  )
}


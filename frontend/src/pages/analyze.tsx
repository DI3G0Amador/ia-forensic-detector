import { useState, useEffect } from 'react'
import { useAnalysis } from '@/hooks/use-analysis'
import { UploadDropzone } from '@/components/upload-dropzone'
import { ResultCard } from '@/components/result-card'
import { Shield, RotateCcw, Loader2 } from 'lucide-react'

const loadingMessages = [
  { title: "Inicializando Motor Forense...", desc: "Calculando limites de brilho, variação e entropia da evidência" },
  { title: "Manager Certeiro mapeando...", desc: "Buscando assinaturas C2PA e extraindo perfis de atalho" },
  { title: "Metadata Specialist verificando...", desc: "Varrendo dados EXIF por metadados de câmeras físicas" },
  { title: "ELA Specialist (Error Level Analysis)...", desc: "Criando mapa de calor térmico e caçando anomalias de compressão JPEG" },
  { title: "Noise & PRNU Specialist operando...", desc: "Aplicando Transformada Wavelet para isolar ruído do silício do sensor" },
  { title: "ViT Machine Learning rodando...", desc: "Calculando vetores de atenção na Rede Neural Transformer" },
  { title: "Supervisor Finalizando...", desc: "Sintetizando os relatórios multi-agentes e emitindo laudo conclusivo" }
]

export function AnalyzePage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string>('')
  const [imageBase64, setImageBase64] = useState<string>('')
  const [thumbnail, setThumbnail] = useState<string>('')
  const [loadingStep, setLoadingStep] = useState(0)
  const analysis = useAnalysis()

  useEffect(() => {
    if (!analysis.isPending) {
      setLoadingStep(0)
      return
    }

    // Cronograma simulado de carregamento dos agentes (15 segundos total)
    const timers = [
      setTimeout(() => setLoadingStep(1), 1500),
      setTimeout(() => setLoadingStep(2), 3500),
      setTimeout(() => setLoadingStep(3), 6000),
      setTimeout(() => setLoadingStep(4), 8500),
      setTimeout(() => setLoadingStep(5), 11000),
      setTimeout(() => setLoadingStep(6), 13500)
    ]

    return () => timers.forEach(clearTimeout)
  }, [analysis.isPending])

  const handleImageReady = (file: File, base64: string, preview: string, thumb: string) => {
    setSelectedFile(file)
    setImageBase64(base64)
    setPreviewUrl(preview)
    setThumbnail(thumb)
    analysis.reset()
  }

  const handleAnalyze = () => {
    if (!selectedFile) return
    analysis.mutate({ file: selectedFile, allowScreenshot: false, thumbnail })
  }

  const handleForceAnalyze = () => {
    if (!selectedFile) return
    analysis.mutate({ file: selectedFile, allowScreenshot: true, thumbnail })
  }

  const handleReset = () => {
    setSelectedFile(null)
    setPreviewUrl('')
    setImageBase64('')
    analysis.reset()
  }

  const currentMessage = loadingMessages[Math.min(loadingStep, loadingMessages.length - 1)]

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            Análise Forense
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--color-text-muted)' }}>
            Envie uma imagem para detectar se foi gerada por inteligência artificial
          </p>
        </div>
        {(analysis.data || analysis.isError) && (
          <button
            onClick={handleReset}
            className="flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium cursor-pointer transition-all"
            style={{
              background: 'var(--color-bg-card)',
              color: 'var(--color-text-secondary)',
              border: '1px solid var(--color-border-default)',
            }}
          >
            <RotateCcw className="w-4 h-4" />
            Nova análise
          </button>
        )}
      </div>

      {/* Upload area (oculta quando há resultado ou modal ativo) */}
      {!analysis.data && !analysis.isPending && (
        <>
          <UploadDropzone onImageReady={handleImageReady} disabled={analysis.isPending} />
          {imageBase64 && (
            <button
              onClick={handleAnalyze}
              className="btn-primary w-full flex items-center justify-center gap-2 py-3 text-base"
            >
              <Shield className="w-5 h-5" />
              Iniciar Análise Forense
            </button>
          )}
        </>
      )}

      {/* Modal Screenshot Pre-Check */}
      {analysis.data?.requires_confirmation && (
        <div className="card p-6" style={{ background: 'var(--color-bg-elevated)', border: '1px solid var(--color-warning)' }}>
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full flex items-center justify-center shrink-0" style={{ background: 'var(--color-warning-glow)' }}>
              <span className="text-xl">⚠️</span>
            </div>
            <div>
              <h2 className="text-lg font-bold" style={{ color: 'var(--color-warning)' }}>Atenção: Print de Tela Detectado</h2>
              <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>{analysis.data.screenshot_reason}</p>
            </div>
          </div>
          
          <div className="space-y-4 mb-6">
            <p style={{ color: 'var(--color-text-primary)' }}>
              Esta imagem parece ser uma captura de tela (screenshot). Prints removem evidências físicas importantes, como o ruído do sensor da câmera e metadados microscópicos.
            </p>
            <p style={{ color: 'var(--color-text-secondary)' }}>
              Se você prosseguir, faremos uma <b>Análise Otimizada para Prints</b>, focando mais na anatomia e inteligência artificial do que na matriz de pixels. 
            </p>
            <div className="p-3 rounded-lg text-sm" style={{ background: 'var(--color-success-glow)', border: '1px solid rgba(0, 180, 255, 0.3)', color: 'var(--color-success)' }}>
              💡 <b>Garantia:</b> Você só consumirá 1 crédito se o veredito final for que a imagem contém Inteligência Artificial. Se for inconclusivo ou real, não custará nada.
            </div>
          </div>

          <div className="flex gap-4">
            <button
              onClick={handleReset}
              className="flex-1 py-3 px-4 rounded-lg text-sm font-semibold border transition-all cursor-pointer hover:bg-[var(--color-bg-secondary)]"
              style={{ borderColor: 'var(--color-border-default)', color: 'var(--color-text-primary)' }}
            >
              Cancelar e Enviar Original
            </button>
            <button
              onClick={handleForceAnalyze}
              className="flex-1 py-3 px-4 rounded-lg text-sm font-semibold transition-all cursor-pointer shadow-lg"
              style={{ background: 'var(--color-warning)', color: '#000' }}
            >
              Prosseguir Otimizado
            </button>
          </div>
        </div>
      )}

      {/* Loading: Skeleton loader resembling ResultCard */}
      {analysis.isPending && (
        <div className="space-y-6 animate-pulse">
          <div className="card p-8 flex flex-col md:flex-row items-center gap-8">
            {/* Imagem em análise (Scanner) */}
            <div className="relative shrink-0 w-[180px] h-[180px] rounded-2xl overflow-hidden scan-animation border-[2px]" style={{ borderColor: 'var(--color-accent-glow)' }}>
              {previewUrl ? (
                <img
                  src={previewUrl}
                  alt="Analisando evidência..."
                  className="w-full h-full object-cover opacity-80"
                  style={{ filter: 'brightness(0.7)' }}
                />
              ) : (
                <div className="w-full h-full bg-[var(--color-bg-elevated)]" />
              )}
            </div>
            {/* Skeleton Text */}
            <div className="flex-1 w-full space-y-4">
              <div className="flex items-center gap-3">
                <div className="w-7 h-7 rounded-full" style={{ background: 'var(--color-bg-elevated)' }} />
                <div className="w-24 h-6 rounded-full" style={{ background: 'var(--color-bg-elevated)' }} />
              </div>
              <div className="space-y-2">
                <div className="w-full h-4 rounded-full" style={{ background: 'var(--color-bg-secondary)' }} />
                <div className="w-3/4 h-4 rounded-full" style={{ background: 'var(--color-bg-secondary)' }} />
              </div>
              <div className="mt-6">
                <div className="flex items-center gap-2 mb-2">
                  <Loader2 className="w-4 h-4 animate-spin" style={{ color: 'var(--color-accent)' }} />
                  <span className="text-sm font-semibold" style={{ color: 'var(--color-accent)' }}>
                    {currentMessage.title}
                  </span>
                </div>
                <div className="w-full h-1.5 rounded-full overflow-hidden" style={{ background: 'var(--color-bg-primary)' }}>
                  <div 
                    className="h-full rounded-full transition-all duration-1000 ease-out"
                    style={{ 
                      width: `${((loadingStep + 1) / loadingMessages.length) * 100}%`,
                      background: 'var(--color-accent)'
                    }}
                  />
                </div>
                <p className="text-xs mt-2" style={{ color: 'var(--color-text-muted)' }}>{currentMessage.desc}</p>
              </div>
            </div>
          </div>
          {/* Skeleton Metrics */}
          <div className="card p-6">
            <div className="w-40 h-5 rounded-md mb-4" style={{ background: 'var(--color-bg-elevated)' }} />
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-3">
              {[1,2,3,4,5].map(i => (
                <div key={i} className="metric-card space-y-3">
                  <div className="w-16 h-3 rounded-full" style={{ background: 'var(--color-bg-secondary)' }} />
                  <div className="w-20 h-6 rounded-md" style={{ background: 'var(--color-bg-secondary)' }} />
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Error */}
      {analysis.isError && (
        <div
          className="card p-6 text-center"
          style={{
            background: 'var(--color-danger-glow)',
            borderColor: 'rgba(239, 68, 68, 0.3)',
          }}
        >
          <p className="font-medium mb-2" style={{ color: 'var(--color-danger)' }}>
            Erro na análise
          </p>
          <p className="text-sm" style={{ color: 'var(--color-text-secondary)' }}>
            {analysis.error instanceof Error
              ? analysis.error.message
              : 'Ocorreu um erro ao processar a imagem. Tente novamente.'}
          </p>
        </div>
      )}

      {/* Result */}
      {analysis.data && !analysis.data.requires_confirmation && (
        <ResultCard result={analysis.data} previewUrl={previewUrl} />
      )}
    </div>
  )
}

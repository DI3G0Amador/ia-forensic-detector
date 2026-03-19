import { useState } from 'react'
import { useAnalysis } from '@/hooks/use-analysis'
import { UploadDropzone } from '@/components/upload-dropzone'
import { ResultCard } from '@/components/result-card'
import { Shield, RotateCcw, Loader2 } from 'lucide-react'

export function AnalyzePage() {
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState<string>('')
  const [imageBase64, setImageBase64] = useState<string>('')
  const analysis = useAnalysis()

  const handleImageReady = (file: File, base64: string, preview: string) => {
    setSelectedFile(file)
    setImageBase64(base64)
    setPreviewUrl(preview)
    analysis.reset()
  }

  const handleAnalyze = () => {
    if (!selectedFile) return
    analysis.mutate(selectedFile)
  }

  const handleReset = () => {
    setSelectedFile(null)
    setPreviewUrl('')
    setImageBase64('')
    analysis.reset()
  }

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

      {/* Upload area (oculta quando há resultado) */}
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

      {/* Loading: scanning animation */}
      {analysis.isPending && (
        <div className="card p-12 flex flex-col items-center justify-center text-center">
          <div className="relative w-48 h-48 mb-6 scan-animation rounded-xl overflow-hidden">
            {previewUrl && (
              <img
                src={previewUrl}
                alt="Analisando..."
                className="w-full h-full object-cover"
                style={{ filter: 'brightness(0.6)' }}
              />
            )}
          </div>
          <div className="flex items-center gap-2 mb-2">
            <Loader2 className="w-5 h-5 animate-spin" style={{ color: 'var(--color-accent)' }} />
            <span className="text-lg font-semibold" style={{ color: 'var(--color-text-primary)' }}>
              Analisando imagem...
            </span>
          </div>
          <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>
            Executando ELA, FFT, PRNU, CFA e inferência do modelo ViT
          </p>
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
      {analysis.data && <ResultCard result={analysis.data} previewUrl={previewUrl} />}
    </div>
  )
}

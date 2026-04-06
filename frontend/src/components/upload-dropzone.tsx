import { useCallback, useState, useRef } from 'react'
import { Upload, Image as ImageIcon, X } from 'lucide-react'
import { motion, AnimatePresence } from 'framer-motion'
import { generateThumbnail } from '@/lib/thumbnail'

interface UploadDropzoneProps {
  onImageReady: (file: File, base64: string, preview: string, thumbnail: string) => void
  disabled?: boolean
}

const MAX_SIZE_MB = 20
const ACCEPTED_TYPES = ['image/jpeg', 'image/png', 'image/webp']

export function UploadDropzone({ onImageReady, disabled }: UploadDropzoneProps) {
  const [isDragging, setIsDragging] = useState(false)
  const [preview, setPreview] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const fileInputRef = useRef<HTMLInputElement>(null)

  const processFile = useCallback(
    async (file: File) => {
      setError(null)

      if (!ACCEPTED_TYPES.includes(file.type)) {
        setError('Formato inválido. Use JPEG, PNG ou WebP.')
        return
      }

      if (file.size > MAX_SIZE_MB * 1024 * 1024) {
        setError(`Arquivo muito grande. Máximo ${MAX_SIZE_MB}MB.`)
        return
      }

      const reader = new FileReader()
      reader.onload = async () => {
        const dataUrl = reader.result as string
        setPreview(dataUrl)

        const base64 = dataUrl.split(',')[1]
        const thumbnail = await generateThumbnail(file)
        onImageReady(file, base64, dataUrl, thumbnail)
      }
      reader.readAsDataURL(file)
    },
    [onImageReady]
  )

  const handleDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      setIsDragging(false)
      if (disabled) return
      const file = e.dataTransfer.files[0]
      if (file) processFile(file)
    },
    [processFile, disabled]
  )

  const handleDragOver = (e: React.DragEvent) => {
    e.preventDefault()
    if (!disabled) setIsDragging(true)
  }

  const handleDragLeave = () => setIsDragging(false)

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (file) processFile(file)
  }

  const clearPreview = () => {
    setPreview(null)
    setError(null)
    if (fileInputRef.current) fileInputRef.current.value = ''
  }

  return (
    <div className="w-full">
      <AnimatePresence mode="wait">
        {preview ? (
          /* Preview da imagem selecionada */
          <motion.div
            key="preview"
            initial={{ opacity: 0, scale: 0.95 }}
            animate={{ opacity: 1, scale: 1 }}
            exit={{ opacity: 0, scale: 0.95 }}
            transition={{ duration: 0.2 }}
            className="relative card p-4"
          >
            <button
              onClick={clearPreview}
              className="absolute top-3 right-3 w-8 h-8 rounded-full flex items-center justify-center cursor-pointer z-10 hover:bg-red-500/20 transition-colors"
              style={{ background: 'rgba(0,0,0,0.7)', color: 'var(--color-text-primary)' }}
              aria-label="Remover imagem"
            >
              <X className="w-4 h-4" />
            </button>
            <img
              src={preview}
              alt="Preview"
              className="w-full max-h-[400px] object-contain rounded-lg"
              style={{ background: 'var(--color-bg-secondary)' }}
            />
          </motion.div>
        ) : (
          /* Zona de drop */
          <motion.div
            key="dropzone"
            initial={{ opacity: 0 }}
            animate={{ opacity: 1, scale: isDragging ? 1.02 : 1 }}
            exit={{ opacity: 0 }}
            whileHover={disabled ? {} : { scale: 1.01 }}
            whileTap={disabled ? {} : { scale: 0.98 }}
            transition={{ duration: 0.2 }}
            onDrop={handleDrop}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onClick={() => !disabled && fileInputRef.current?.click()}
            role="button"
            tabIndex={disabled ? -1 : 0}
            onKeyDown={(e) => {
              if (e.key === 'Enter' || e.key === ' ') {
                e.preventDefault()
                if (!disabled) fileInputRef.current?.click()
              }
            }}
            aria-disabled={disabled}
            className="card p-12 flex flex-col items-center justify-center text-center cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
            style={{
              borderStyle: 'dashed',
              borderWidth: '2px',
              borderColor: isDragging ? 'var(--color-accent)' : 'var(--color-border-default)',
              background: isDragging ? 'var(--color-accent-glow)' : 'var(--color-bg-card)',
              opacity: disabled ? 0.5 : 1,
            }}
          >
            <motion.div
              animate={{ y: isDragging ? -5 : 0 }}
              className="w-16 h-16 rounded-2xl flex items-center justify-center mb-4"
              style={{ background: 'var(--color-accent-glow)' }}
            >
              {isDragging ? (
                <ImageIcon className="w-8 h-8" style={{ color: 'var(--color-accent)' }} />
              ) : (
                <Upload className="w-8 h-8" style={{ color: 'var(--color-accent)' }} />
              )}
            </motion.div>
            <p className="font-medium mb-1" style={{ color: 'var(--color-text-primary)' }}>
              {isDragging ? 'Solte a imagem aqui' : 'Arraste uma imagem ou clique para selecionar'}
            </p>
            <p className="text-sm" style={{ color: 'var(--color-text-muted)' }}>
              JPEG, PNG ou WebP — Máximo {MAX_SIZE_MB}MB
            </p>
          </motion.div>
        )}
      </AnimatePresence>

      <AnimatePresence>
        {error && (
          <motion.p
            initial={{ opacity: 0, y: -10 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -10 }}
            className="text-sm mt-3 text-center"
            style={{ color: 'var(--color-danger)' }}
          >
            {error}
          </motion.p>
        )}
      </AnimatePresence>

      <input
        ref={fileInputRef}
        type="file"
        accept={ACCEPTED_TYPES.join(',')}
        onChange={handleFileSelect}
        className="hidden"
        aria-hidden="true"
        tabIndex={-1}
      />
    </div>
  )
}

/**
 * Gera uma miniatura (thumbnail) leve de uma imagem usando Canvas API.
 * Redimensiona para 128px de largura e comprime como JPEG a 70% de qualidade.
 * Resultado: ~5-10KB (vs 2-5MB do original)
 */
export function generateThumbnail(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const img = new Image()
    img.onload = () => {
      const canvas = document.createElement('canvas')
      const THUMB_WIDTH = 128
      const scale = THUMB_WIDTH / img.width
      canvas.width = THUMB_WIDTH
      canvas.height = Math.round(img.height * scale)

      const ctx = canvas.getContext('2d')
      if (!ctx) {
        reject(new Error('Canvas context unavailable'))
        return
      }

      ctx.drawImage(img, 0, 0, canvas.width, canvas.height)
      const dataUrl = canvas.toDataURL('image/jpeg', 0.7)
      resolve(dataUrl)
    }
    img.onerror = () => reject(new Error('Failed to load image'))
    img.src = URL.createObjectURL(file)
  })
}

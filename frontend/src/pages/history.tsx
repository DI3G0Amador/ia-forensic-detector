import { useState, useEffect, useRef } from 'react'
import api from '@/lib/axios'
import { useAuthStore } from '@/stores/auth-store'
import { ShieldAlert, ShieldCheck, HelpCircle, Clock, Filter, ChevronDown, ChevronUp, Scissors, Image as ImageIcon, Trash2, Loader2 } from 'lucide-react'
import { ResultCard } from '@/components/result-card'

interface AnalysisRecord {
  id: string
  created: string
  is_ia: boolean
  result_json: string
}

interface ParsedResult {
  classification?: string
  ia_probability_percent?: number
  classification_text?: string
  absolute_trigger?: string | null
  [key: string]: any
}

type FilterType = 'all' | 'ia' | 'real' | 'incerto'

export function HistoryPage() {
  const [records, setRecords] = useState<AnalysisRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<FilterType>('all')
  const [expandedId, setExpandedId] = useState<string | null>(null)
  const { isAuthenticated } = useAuthStore()
  const fetchedRef = useRef(false)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  useEffect(() => {
    if (!isAuthenticated || fetchedRef.current) return
    fetchedRef.current = true

    async function fetchHistory() {
      try {
        const response = await api.get('/analysis/history')
        setRecords(response.data.items || [])
      } catch (err) {
        console.error('Erro ao buscar histórico:', err)
      } finally {
        setLoading(false)
      }
    }
    fetchHistory()
  }, [isAuthenticated])

  const handleDelete = async (id: string) => {
    if (!confirm('Deseja realmente excluir este registro?')) return
    
    setDeletingId(id)
    try {
      await api.delete(`/analysis/history/${id}`)
      setRecords(prev => prev.filter(r => r.id !== id))
    } catch (err) {
      console.error('Erro ao excluir:', err)
      alert('Falha ao excluir o registro.')
    } finally {
      setDeletingId(null)
    }
  }

  const filteredRecords = records.filter((r) => {
    if (filter === 'all') return true
    try {
      const parsed: ParsedResult = typeof r.result_json === 'string' ? JSON.parse(r.result_json) : r.result_json || {}
      const c = parsed.classification || ''
      if (filter === 'ia') return c.includes('IA') || c.includes('Photoshop') || c.includes('Manipulação') || !!parsed.absolute_trigger && parsed.absolute_trigger !== 'immunity'
      if (filter === 'real') return (c.includes('real') || parsed.absolute_trigger === 'immunity') && !c.includes('Photoshop') && !c.includes('Manipulação')
      if (filter === 'incerto') return c === 'Incerto' && !parsed.absolute_trigger
    } catch {
      return true
    }
    return true
  })

  const getIcon = (classification: string | undefined, absoluteTrigger?: string | null) => {
    if (absoluteTrigger === 'immunity') return { Icon: ShieldCheck, color: 'var(--color-success)' }
    if (absoluteTrigger === 'anatomy' || absoluteTrigger === 'cmfd') return { Icon: ShieldAlert, color: 'var(--color-danger)' }
    
    if (!classification) return { Icon: HelpCircle, color: 'var(--color-warning)' }
    if (classification.includes('Photoshop') || classification.includes('Manipulação')) {
      return { Icon: Scissors, color: 'var(--color-danger)' }
    }
    if (classification.includes('IA')) return { Icon: ShieldAlert, color: 'var(--color-danger)' }
    if (classification.includes('real')) return { Icon: ShieldCheck, color: 'var(--color-success)' }
    return { Icon: HelpCircle, color: 'var(--color-warning)' }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between flex-wrap gap-4">
        <div>
          <h1 className="text-2xl font-bold" style={{ color: 'var(--color-text-primary)' }}>
            Histórico de Análises
          </h1>
          <p className="text-sm mt-1" style={{ color: 'var(--color-text-muted)' }}>
            {records.length} análises realizadas
          </p>
        </div>

        {/* Filtros */}
        <div className="flex items-center gap-2">
          <Filter className="w-4 h-4" style={{ color: 'var(--color-text-muted)' }} />
          {(['all', 'ia', 'real', 'incerto'] as FilterType[]).map((f) => (
            <button
              key={f}
              onClick={() => setFilter(f)}
              className="px-3 py-1.5 rounded-lg text-xs font-medium transition-all cursor-pointer"
              style={{
                background: filter === f ? 'var(--color-accent-glow)' : 'transparent',
                color: filter === f ? 'var(--color-accent)' : 'var(--color-text-muted)',
                border: `1px solid ${filter === f ? 'var(--color-accent)' : 'var(--color-border-default)'}`,
              }}
            >
              {f === 'all' ? 'Todos' : f === 'ia' ? 'IA' : f === 'real' ? 'Real' : 'Incerto'}
            </button>
          ))}
        </div>
      </div>

      {loading ? (
        <div className="card p-12 text-center">
          <p style={{ color: 'var(--color-text-muted)' }}>Carregando...</p>
        </div>
      ) : filteredRecords.length === 0 ? (
        <div className="card p-12 text-center">
          <p style={{ color: 'var(--color-text-muted)' }}>
            {filter === 'all' ? 'Nenhuma análise realizada ainda.' : 'Nenhuma análise com esse filtro.'}
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {filteredRecords.map((record) => {
            let parsed: ParsedResult = {}
            try {
              parsed = typeof record.result_json === 'string' ? JSON.parse(record.result_json) : record.result_json || {}
            } catch {
              // empty
            }
            const { Icon, color } = getIcon(parsed.classification, parsed.absolute_trigger)
            const date = new Date(record.created).toLocaleString('pt-BR')
            const isExpanded = expandedId === record.id

            return (
              <div key={record.id} className="flex flex-col gap-2">
                <div 
                  className="card p-4 flex items-center gap-4 cursor-pointer hover:border-[var(--color-accent)] transition-all"
                  onClick={() => setExpandedId(isExpanded ? null : record.id)}
                >
                  {/* Thumbnail da imagem */}
                  {parsed.thumbnail ? (
                    <div
                      className="w-16 h-16 rounded-lg overflow-hidden shrink-0"
                      style={{ border: '1px solid var(--color-border-subtle)', background: 'var(--color-bg-secondary)' }}
                    >
                      <img
                        src={parsed.thumbnail}
                        alt="Miniatura da imagem analisada"
                        className="w-full h-full object-cover"
                        loading="lazy"
                      />
                    </div>
                  ) : (
                    <div
                      className="w-16 h-16 rounded-lg flex items-center justify-center shrink-0"
                      style={{ background: 'var(--color-bg-secondary)', border: '1px solid var(--color-border-subtle)' }}
                    >
                      <ImageIcon className="w-6 h-6" style={{ color: 'var(--color-text-muted)' }} />
                    </div>
                  )}

                  <div
                    className="w-10 h-10 rounded-lg flex items-center justify-center shrink-0"
                    style={{ background: `color-mix(in srgb, ${color} 15%, transparent)` }}
                  >
                    <Icon className="w-5 h-5" style={{ color }} />
                  </div>

                  <div className="flex-1 min-w-0">
                    <p className="font-medium text-sm truncate" style={{ color: 'var(--color-text-primary)' }}>
                      {parsed.classification_text ?? 'Análise'}
                    </p>
                    <div className="flex items-center gap-2 mt-0.5">
                      <Clock className="w-3 h-3" style={{ color: 'var(--color-text-muted)' }} />
                      <span className="text-xs" style={{ color: 'var(--color-text-muted)' }}>
                        {date}
                      </span>
                    </div>
                  </div>

                  <div className="text-right shrink-0 flex items-center gap-4">
                    <span
                      className="text-lg font-bold font-mono"
                      style={{ color }}
                    >
                      {parsed.ia_probability_percent !== undefined
                        ? `${Math.round(parsed.ia_probability_percent || 0)}%`
                        : '—'}
                    </span>
                    
                    <button
                      onClick={(e) => { e.stopPropagation(); handleDelete(record.id); }}
                      disabled={deletingId === record.id}
                      className="p-2 rounded-lg hover:bg-[var(--color-bg-secondary)] transition-colors group cursor-pointer"
                      title="Excluir análise"
                    >
                      {deletingId === record.id ? (
                        <Loader2 className="w-4 h-4 animate-spin text-muted" />
                      ) : (
                        <Trash2 className="w-4 h-4 text-[var(--color-text-muted)] group-hover:text-[var(--color-danger)]" />
                      )}
                    </button>

                    {isExpanded ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
                  </div>
                </div>
                
                {/* Expanded Details */}
                {isExpanded && (
                  <div className="pl-4 border-l-2 border-[var(--color-accent)] ml-4 animate-in slide-in-from-top-4 fade-in duration-300">
                    <ResultCard 
                      result={{ ...parsed, analysis_id: record.id } as any} 
                      previewUrl={parsed.ela_heatmap_full || parsed.thumbnail || ''} 
                    />
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

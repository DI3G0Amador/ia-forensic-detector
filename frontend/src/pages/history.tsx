import { useState, useEffect } from 'react'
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
  combined_verdict?: string
  combined_summary?: string
  classificacao_origem?: string
  classificacao_integridade?: string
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
  const [page, setPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)
  const [deletingId, setDeletingId] = useState<string | null>(null)

  useEffect(() => {
    if (!isAuthenticated) return

    async function fetchHistory() {
      setLoading(true)
      try {
        const response = await api.get(`/analysis/history?page=${page}&per_page=10`)
        setRecords(response.data.items || [])
        setTotalPages(response.data.totalPages || 1)
      } catch (err) {
        console.error('Erro ao buscar histórico:', err)
      } finally {
        setLoading(false)
      }
    }
    fetchHistory()
  }, [isAuthenticated, page])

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
      const c = (parsed.classification || '').toLowerCase()
      const verdict = (parsed.combined_verdict || '').toLowerCase()
      const origem = (parsed.classificacao_origem || '').toLowerCase()
      if (filter === 'ia') return origem.includes('sintético') || c.includes('ia') || verdict.includes('origem ia') || (!!parsed.absolute_trigger && parsed.absolute_trigger !== 'immunity')
      if (filter === 'real') return (origem.includes('câmera') || origem.includes('ruído de sensor') || c.includes('proveniência real') || parsed.absolute_trigger === 'immunity') && !verdict.includes('origem ia')
      if (filter === 'incerto') return origem.includes('incerta') || c.includes('incerta') || verdict.includes('origem incerta')
    } catch {
      return true
    }
    return true
  })

  const getIcon = (classification: string | undefined, absoluteTrigger?: string | null, combinedVerdict?: string | null) => {
    const normalized = (classification || '').toLowerCase()
    const combined = (combinedVerdict || '').toLowerCase()
    if (absoluteTrigger === 'immunity') return { Icon: ShieldCheck, color: 'var(--color-success)' }
    if (absoluteTrigger === 'anatomy' || absoluteTrigger === 'cmfd') return { Icon: ShieldAlert, color: 'var(--color-danger)' }
    
    if (!classification) return { Icon: HelpCircle, color: 'var(--color-warning)' }
    if (combined.includes('origem ia') || normalized.includes('ia')) return { Icon: ShieldAlert, color: 'var(--color-danger)' }
    if (normalized.includes('photoshop') || normalized.includes('manipulação') || normalized.includes('editada')) {
      return { Icon: Scissors, color: 'var(--color-danger)' }
    }
    if (normalized.includes('real') || normalized.includes('proveniência')) return { Icon: ShieldCheck, color: 'var(--color-success)' }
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
        <div className="space-y-4">
          {[...Array(5)].map((_, i) => (
            <div key={i} className="card p-4 flex items-center gap-4">
              <div className="w-16 h-16 rounded-lg bg-[var(--color-bg-secondary)] animate-pulse" />
              <div className="w-10 h-10 rounded-lg bg-[var(--color-bg-secondary)] animate-pulse" />
              <div className="flex-1 space-y-2">
                <div className="h-4 bg-[var(--color-bg-secondary)] rounded w-1/3 animate-pulse" />
                <div className="h-3 bg-[var(--color-bg-secondary)] rounded w-1/4 animate-pulse" />
              </div>
              <div className="w-12 h-6 bg-[var(--color-bg-secondary)] rounded animate-pulse" />
            </div>
          ))}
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
            const { Icon, color } = getIcon(parsed.classification, parsed.absolute_trigger, parsed.combined_verdict)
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
                      {parsed.combined_verdict || parsed.classification_text || parsed.classification || 'Análise'}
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
                      previewUrl={parsed.thumbnail || ''} 
                    />
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {/* Pagination Controls */}
      {!loading && totalPages > 1 && (
        <div className="flex items-center justify-center gap-2 mt-6">
          <button
            onClick={() => setPage((p) => Math.max(1, p - 1))}
            disabled={page === 1}
            className="px-3 py-1.5 rounded-lg text-sm font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            style={{
              background: 'var(--color-bg-secondary)',
              color: 'var(--color-text-primary)',
              border: '1px solid var(--color-border-subtle)',
            }}
          >
            Anterior
          </button>
          
          <span className="text-sm font-medium" style={{ color: 'var(--color-text-muted)' }}>
            Página {page} de {totalPages}
          </span>
          
          <button
            onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
            disabled={page === totalPages}
            className="px-3 py-1.5 rounded-lg text-sm font-medium transition-all disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer"
            style={{
              background: 'var(--color-bg-secondary)',
              color: 'var(--color-text-primary)',
              border: '1px solid var(--color-border-subtle)',
            }}
          >
            Próximo
          </button>
        </div>
      )}
    </div>
  )
}

import { useState, useEffect } from 'react'
import pb from '@/lib/pocketbase'
import { useAuthStore } from '@/stores/auth-store'
import { ShieldAlert, ShieldCheck, HelpCircle, Clock, Filter } from 'lucide-react'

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
}

type FilterType = 'all' | 'ia' | 'real' | 'incerto'

export function HistoryPage() {
  const [records, setRecords] = useState<AnalysisRecord[]>([])
  const [loading, setLoading] = useState(true)
  const [filter, setFilter] = useState<FilterType>('all')
  const { token } = useAuthStore()

  useEffect(() => {
    async function fetchHistory() {
      if (!token) return
      try {
        pb.authStore.save(token)
        const result = await pb.collection('analyses').getList<AnalysisRecord>(1, 50, {
          sort: '-created',
        })
        setRecords(result.items)
      } catch {
        // silently fail
      } finally {
        setLoading(false)
      }
    }
    fetchHistory()
  }, [token])

  const filteredRecords = records.filter((r) => {
    if (filter === 'all') return true
    try {
      const parsed: ParsedResult = JSON.parse(r.result_json)
      if (filter === 'ia') return parsed.classification === 'Provável IA'
      if (filter === 'real') return parsed.classification === 'Provável real'
      if (filter === 'incerto') return parsed.classification === 'Incerto'
    } catch {
      return true
    }
    return true
  })

  const getIcon = (classification: string | undefined) => {
    switch (classification) {
      case 'Provável IA': return { Icon: ShieldAlert, color: 'var(--color-danger)' }
      case 'Provável real': return { Icon: ShieldCheck, color: 'var(--color-success)' }
      default: return { Icon: HelpCircle, color: 'var(--color-warning)' }
    }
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
        <div className="space-y-3">
          {filteredRecords.map((record) => {
            let parsed: ParsedResult = {}
            try {
              parsed = JSON.parse(record.result_json)
            } catch {
              // empty
            }
            const { Icon, color } = getIcon(parsed.classification)
            const date = new Date(record.created).toLocaleString('pt-BR')

            return (
              <div key={record.id} className="card p-4 flex items-center gap-4">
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

                <div className="text-right shrink-0">
                  <span
                    className="text-lg font-bold font-mono"
                    style={{ color }}
                  >
                    {parsed.ia_probability_percent !== undefined
                      ? `${parsed.ia_probability_percent.toFixed(1)}%`
                      : '—'}
                  </span>
                </div>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

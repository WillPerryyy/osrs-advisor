import { useState, useMemo } from 'react'
import type { Quest } from '../types'

// Difficulty badge: background + text colours for the dark theme
const DIFF_STYLE: Record<string, { bg: string; text: string; label: string }> = {
  Novice:       { bg: '#0d1f0d', text: '#4a9e5c', label: 'Novice' },
  Intermediate: { bg: '#0a1628', text: '#5a9fd4', label: 'Inter.' },
  Experienced:  { bg: '#1e1408', text: '#d4853a', label: 'Exper.' },
  Master:       { bg: '#1e0e08', text: '#c9944a', label: 'Master' },
  Grandmaster:  { bg: '#220a0a', text: '#c94a4a', label: 'G.Mstr' },
}

interface Props {
  quests: Quest[]
  completed: string[]
  onChange: (completed: string[]) => void
}

export default function QuestsList({ quests, completed, onChange }: Props) {
  const [search, setSearch] = useState('')
  const [f2pOnly, setF2pOnly] = useState(false)

  const completedSet = useMemo(() => new Set(completed), [completed])

  const filtered = useMemo(() => {
    return quests.filter(q => {
      if (f2pOnly && q.is_members) return false
      if (search && !q.name.toLowerCase().includes(search.toLowerCase())) return false
      return true
    })
  }, [quests, search, f2pOnly])

  const toggle = (name: string) => {
    if (completedSet.has(name)) {
      onChange(completed.filter(n => n !== name))
    } else {
      onChange([...completed, name])
    }
  }

  const selectAllF2p = () => {
    const f2pNames = quests.filter(q => !q.is_members).map(q => q.name)
    onChange(Array.from(new Set([...completed, ...f2pNames])))
  }

  return (
    <div className="flex flex-col gap-2">

      {/* Search field with icon */}
      <div className="relative">
        <svg
          className="absolute left-2.5 top-1/2 -translate-y-1/2 pointer-events-none"
          width="13" height="13" viewBox="0 0 24 24" fill="none"
          stroke="#6a5040" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round"
        >
          <circle cx="11" cy="11" r="8"/>
          <line x1="21" y1="21" x2="16.65" y2="16.65"/>
        </svg>
        <input
          type="text"
          placeholder="Search quests…"
          value={search}
          onChange={e => setSearch(e.target.value)}
          className="input-stone pl-7"
        />
      </div>

      {/* Toolbar row */}
      <div className="flex items-center gap-1.5 flex-wrap">
        <button
          onClick={() => setF2pOnly(v => !v)}
          className={`btn-ghost text-xs px-2 py-0.5 ${f2pOnly ? 'border-[#4a9e5c] text-[#4a9e5c]' : ''}`}
        >
          F2P only
        </button>
        <button onClick={selectAllF2p} className="btn-ghost text-xs px-2 py-0.5">
          Select F2P
        </button>
        <button onClick={() => onChange([])} className="btn-ghost text-xs px-2 py-0.5">
          Clear
        </button>
        <span className="ml-auto font-mono-osrs text-[11px] text-parchment-dim">
          <span className="text-parchment">{completed.length}</span>
          <span className="text-stone-rim mx-0.5">/</span>
          {quests.length}
          <span className="ml-1 text-parchment-dim opacity-70">done</span>
        </span>
      </div>

      {/* Quest rows */}
      <div className="flex flex-col gap-px max-h-64 overflow-y-auto pr-0.5">
        {filtered.length === 0 && (
          <div className="text-sm text-parchment-dim py-3 text-center italic">No quests match</div>
        )}
        {filtered.map(quest => {
          const done = completedSet.has(quest.name)
          const diff = quest.difficulty ? DIFF_STYLE[quest.difficulty] : null
          return (
            <label
              key={quest.id}
              className={`flex items-center gap-2 py-1 px-1.5 rounded-sm cursor-pointer transition-colors select-none ${
                done ? 'bg-[#0e1c0e]' : 'hover:bg-stone-mid'
              }`}
            >
              <input
                type="checkbox"
                checked={done}
                onChange={() => toggle(quest.name)}
                className="checkbox-osrs"
              />
              <span
                className={`flex-1 text-sm leading-tight transition-colors ${
                  done ? 'text-parchment-dim line-through decoration-[#3a3020]' : 'text-parchment'
                }`}
                style={{ fontFamily: 'var(--font-body)' }}
              >
                {quest.name}
              </span>
              <div className="flex items-center gap-1 shrink-0">
                {diff && (
                  <span
                    className="text-[10px] px-1.5 py-px rounded-sm font-mono-osrs tracking-tight"
                    style={{ background: diff.bg, color: diff.text, border: `1px solid ${diff.text}22` }}
                  >
                    {diff.label}
                  </span>
                )}
                {!quest.is_members && (
                  <span className="text-[10px] px-1.5 py-px rounded-sm font-mono-osrs" style={{ background: '#0d1f0d', color: '#4a9e5c', border: '1px solid #4a9e5c22' }}>
                    F2P
                  </span>
                )}
              </div>
            </label>
          )
        })}
      </div>
    </div>
  )
}

import { useState, useMemo, useEffect } from 'react'
import type { ProfileCheckResponse, AccessibleItem } from '../types'

interface Props {
  result: ProfileCheckResponse | null
  loading: boolean
}

type Tab      = 'training' | 'money' | 'quests'
type SortMode = 'xp' | 'gp' | 'balanced'

function fmt(n: number) {
  if (Math.abs(n) >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`
  if (Math.abs(n) >= 1_000)     return `${Math.round(n / 1_000)}k`
  return `${n}`
}

function cleanDescription(raw: string): string {
  return raw
    .replace(/\uFFFD/g, '–')
    .replace(/\u00e2\u20ac\u201c/g, '–')   // UTF-8 en-dash stored as Latin-1 mojibake
    .replace(/\u00e2\u20ac\u2122/g, "'")   // UTF-8 right-quote mojibake
    .replace(/\u00e2\u20ac\u0153/g, '"')   // UTF-8 open-quote mojibake
    .replace(/\u00e2\u20ac\u009d/g, '"')   // UTF-8 close-quote mojibake
    .replace(/\s+/g, ' ')
    .trim()
}

// ── Combat skill grouping ─────────────────────────────────────────────────────
// Attack, Strength, Defence all train together via monster killing — shown as
// a single "Combat" option in the filter dropdown rather than three separate entries
const COMBAT_SKILLS = new Set(['Attack', 'Strength', 'Defence'])

function resolveFilterSkill(skillName: string | null): string | null {
  if (!skillName) return null
  return COMBAT_SKILLS.has(skillName) ? 'Combat' : skillName
}

// ── Skill → colour ────────────────────────────────────────────────────────────
const SKILL_COLOURS: Record<string, { bg: string; text: string }> = {
  Combat:       { bg: '#1e0a0a', text: '#c87060' },   // unified melee combat colour
  Attack:       { bg: '#2a0d0d', text: '#d45050' },
  Strength:     { bg: '#0d1e0d', text: '#50a050' },
  Defence:      { bg: '#0d1428', text: '#5a80d4' },
  Ranged:       { bg: '#141f08', text: '#88b840' },
  Prayer:       { bg: '#1c1808', text: '#c9a830' },
  Magic:        { bg: '#160828', text: '#9060d4' },
  Hitpoints:    { bg: '#2a1414', text: '#c87878' },
  Agility:      { bg: '#081c28', text: '#30a0c0' },
  Herblore:     { bg: '#0a1c0a', text: '#50b840' },
  Thieving:     { bg: '#180828', text: '#a060c8' },
  Crafting:     { bg: '#1e1408', text: '#c09050' },
  Fletching:    { bg: '#141e08', text: '#80a840' },
  Slayer:       { bg: '#200808', text: '#c03030' },
  Mining:       { bg: '#0a1428', text: '#6090c0' },
  Smithing:     { bg: '#1e1008', text: '#d07838' },
  Fishing:      { bg: '#081828', text: '#3090c0' },
  Cooking:      { bg: '#1e1008', text: '#d06040' },
  Firemaking:   { bg: '#1e1008', text: '#e08020' },
  Woodcutting:  { bg: '#1a1208', text: '#a07840' },
  Farming:      { bg: '#0a1e0a', text: '#50b840' },
  Runecrafting: { bg: '#0a1428', text: '#80b8d8' },
  Hunter:       { bg: '#0a1c0a', text: '#408850' },
  Construction: { bg: '#1c1408', text: '#a07848' },
  Sailing:      { bg: '#081828', text: '#3080d0' },
}

const INTENSITY_META: Record<string, { label: string; color: string; tip: string }> = {
  'Very Low':  { label: 'Very AFK',  color: '#4a9e5c', tip: 'Almost no attention required' },
  Low:         { label: 'AFK',       color: '#5a9fd4', tip: 'Low attention needed' },
  Medium:      { label: 'Semi-AFK',  color: '#c9944a', tip: 'Moderate attention' },
  High:        { label: 'Active',    color: '#d4853a', tip: 'Frequent interaction needed' },
  'Very High': { label: 'Intensive', color: '#c94a4a', tip: 'High focus or tick-perfect play' },
}

const DIFF_COLOR: Record<string, string> = {
  Novice: '#4a9e5c', Intermediate: '#5a9fd4', Experienced: '#d4853a',
  Master: '#c9944a', Grandmaster: '#c94a4a',
}

// ── Filter + sort helper (pure, outside component) ────────────────────────────
function applyFiltersAndSort(
  items: AccessibleItem[],
  skillFilter: string,
  sortMode: SortMode,
): AccessibleItem[] {
  const filtered = skillFilter === 'all'
    ? items
    : skillFilter === 'Combat'
      ? items.filter(i => i.skill_name !== null && COMBAT_SKILLS.has(i.skill_name))
      : items.filter(i => i.skill_name === skillFilter)

  const score = (i: AccessibleItem): number => {
    if (sortMode === 'xp') return i.xp_per_hour ?? -Infinity
    if (sortMode === 'gp') return i.gp_per_hour ?? -Infinity
    // balanced: ~10k xp/hr ≈ 100k gp/hr (dimensionless composite)
    return (i.xp_per_hour ?? 0) / 1000 + Math.max(i.gp_per_hour ?? 0, 0) / 10_000
  }

  return [...filtered].sort((a, b) => score(b) - score(a))
}

// ── Sub-components ────────────────────────────────────────────────────────────
function Pill({ label, bg, text }: { label: string; bg: string; text: string }) {
  return (
    <span className="text-xs px-2 py-0.5 rounded-sm whitespace-nowrap"
      style={{ background: bg, color: text, border: `1px solid ${text}28`, fontFamily: 'var(--font-body)', fontWeight: 500 }}>
      {label}
    </span>
  )
}

function StatRow({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-px py-1.5" style={{ borderBottom: '1px solid #1e1c18' }}>
      <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5625rem', color: '#6a5040', textTransform: 'uppercase', letterSpacing: '0.1em' }}>
        {label}
      </span>
      <div style={{ fontFamily: 'var(--font-body)', fontSize: '0.8125rem', lineHeight: 1.4 }}>
        {children}
      </div>
    </div>
  )
}

interface FilterBarProps {
  skillOptions:  string[]
  skillFilter:   string
  onSkillChange: (v: string) => void
  sortMode:      SortMode
  onSortChange:  (v: SortMode) => void
  hiddenCount:   number
}

const SORT_OPTIONS: { mode: SortMode; label: string; sub: string; color: string }[] = [
  { mode: 'xp',       label: 'XP / hr',  sub: 'Fastest gains',   color: '#4a9e5c' },
  { mode: 'gp',       label: 'GP / hr',  sub: 'Most profitable', color: '#f0c040' },
  { mode: 'balanced', label: 'Balanced', sub: 'XP & GP mix',     color: '#c9944a' },
]

function FilterBar({ skillOptions, skillFilter, onSkillChange, sortMode, onSortChange, hiddenCount }: FilterBarProps) {
  const activeSkillColor = skillFilter !== 'all' ? (SKILL_COLOURS[skillFilter]?.text ?? '#c9944a') : null

  return (
    <div style={{
      background: 'linear-gradient(180deg, #2c2418 0%, #1e1a10 100%)',
      border: '1px solid #4a3d33',
      borderTop: '2px solid #c9944a',
      borderRadius: '2px',
      padding: '0.875rem 1rem 0.75rem',
      display: 'flex',
      gap: '0',
      alignItems: 'stretch',
    }}>

      {/* ── Skill filter ─────────────────────────────────────────────────── */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', flexShrink: 0, minWidth: '152px' }}>
        <span style={{
          fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: '#6a5040',
          textTransform: 'uppercase', letterSpacing: '0.18em',
        }}>
          Skill
        </span>
        <div style={{ position: 'relative', display: 'flex', alignItems: 'center', gap: '0.375rem' }}>
          <div style={{ position: 'relative', flex: 1 }}>
            <select
              value={skillFilter}
              onChange={e => onSkillChange(e.target.value)}
              style={{
                width: '100%',
                background: activeSkillColor ? `${activeSkillColor}12` : '#18150f',
                border: `1px solid ${activeSkillColor ?? '#4a3d33'}`,
                borderRadius: '2px',
                color: activeSkillColor ?? '#d4b896',
                fontFamily: 'var(--font-body)',
                fontSize: '0.875rem',
                padding: '0.45rem 1.75rem 0.45rem 0.625rem',
                appearance: 'none',
                WebkitAppearance: 'none',
                cursor: 'pointer',
                outline: 'none',
                boxShadow: activeSkillColor ? `0 0 6px ${activeSkillColor}28` : 'inset 0 2px 4px rgba(0,0,0,.4)',
                transition: 'border-color 0.2s, box-shadow 0.2s, color 0.2s',
              }}>
              <option value="all">All Skills</option>
              {skillOptions.map(s => <option key={s} value={s}>{s}</option>)}
            </select>
            <span style={{
              position: 'absolute', right: '0.5rem', top: '50%', transform: 'translateY(-50%)',
              color: activeSkillColor ?? '#6a5040', fontSize: '0.45rem', pointerEvents: 'none',
            }}>▼</span>
          </div>
          {/* Clear filter button */}
          {skillFilter !== 'all' && (
            <button
              type="button"
              onClick={() => onSkillChange('all')}
              title="Clear skill filter"
              style={{
                flexShrink: 0, width: '24px', height: '24px', display: 'flex', alignItems: 'center',
                justifyContent: 'center', background: '#18150f', border: '1px solid #4a3d33',
                borderRadius: '2px', color: '#6a5040', fontSize: '0.65rem', cursor: 'pointer',
                transition: 'border-color 0.15s, color 0.15s',
              }}
              onMouseEnter={e => { const el = e.currentTarget; el.style.borderColor = '#c94a4a'; el.style.color = '#c94a4a' }}
              onMouseLeave={e => { const el = e.currentTarget; el.style.borderColor = '#4a3d33'; el.style.color = '#6a5040' }}>
              ✕
            </button>
          )}
        </div>
        {/* Hidden count sits under skill filter */}
        {hiddenCount > 0 && (
          <span style={{
            fontFamily: 'var(--font-mono)', fontSize: '0.5625rem',
            color: '#c9944a', letterSpacing: '0.05em',
          }}>
            {hiddenCount} hidden by filter
          </span>
        )}
      </div>

      {/* ── Vertical divider ─────────────────────────────────────────────── */}
      <div style={{ width: '1px', background: '#3a2e24', margin: '0 1rem', flexShrink: 0 }} />

      {/* ── Sort priority ────────────────────────────────────────────────── */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.4rem', flex: 1 }}>
        <span style={{
          fontFamily: 'var(--font-mono)', fontSize: '0.5rem', color: '#6a5040',
          textTransform: 'uppercase', letterSpacing: '0.18em',
        }}>
          Optimise for
        </span>
        <div style={{ display: 'flex', gap: '0.5rem', height: '100%' }}>
          {SORT_OPTIONS.map(({ mode, label, sub, color }) => {
            const active = sortMode === mode
            return (
              <button
                key={mode}
                type="button"
                onClick={() => onSortChange(mode)}
                style={{
                  flex: 1,
                  display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center',
                  gap: '0.2rem',
                  padding: '0.5rem 0.5rem',
                  background: active ? `${color}18` : '#18150f',
                  border: `1px solid ${active ? color : '#3a2e24'}`,
                  borderRadius: '2px',
                  cursor: 'pointer',
                  transition: 'all 0.18s',
                  boxShadow: active
                    ? `0 0 10px ${color}30, inset 0 1px 0 ${color}25`
                    : 'inset 0 2px 4px rgba(0,0,0,.3)',
                }}>
                <span style={{
                  fontFamily: 'var(--font-display)',
                  fontSize: '0.8125rem',
                  fontWeight: 600,
                  color: active ? color : '#6a5040',
                  letterSpacing: '0.06em',
                  transition: 'color 0.18s',
                }}>
                  {label}
                </span>
                <span style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '0.5rem',
                  color: active ? `${color}99` : '#3a2e24',
                  letterSpacing: '0.1em',
                  textTransform: 'uppercase',
                  transition: 'color 0.18s',
                }}>
                  {sub}
                </span>
              </button>
            )
          })}
        </div>
      </div>
    </div>
  )
}

// ── Expanded detail panel ─────────────────────────────────────────────────────
function ItemExpanded({ item }: { item: AccessibleItem }) {
  const desc       = item.description ? cleanDescription(item.description) : null
  const intensity  = item.intensity ? INTENSITY_META[item.intensity] : null
  // Show 'Combat' label (and unified colour) for Attack/Strength/Defence items
  const skillLabel = item.skill_name
    ? (COMBAT_SKILLS.has(item.skill_name) ? 'Combat' : item.skill_name)
    : null
  const skillCol   = skillLabel ? SKILL_COLOURS[skillLabel] : null
  const gpPositive = item.gp_per_hour != null && item.gp_per_hour >= 0
  const missingSet = new Set(item.missing.map(m => m.description))

  const skillReqNodes = item.skill_requirements.length > 0
    ? item.skill_requirements.map((sr, i) => {
        const unmet = [...missingSet].some(d => d.startsWith(`${sr.skill_name} ${sr.level_required}`))
        return (
          <div key={i} className="flex items-center gap-1.5">
            <span style={{ fontSize: '0.6875rem', color: unmet ? '#c9944a' : '#4a9e5c' }}>{unmet ? '▸' : '✓'}</span>
            <span style={{ color: unmet ? '#d4853a' : '#a0b890' }}>
              {sr.skill_name} {sr.level_required}
              {sr.is_boostable ? <span style={{ color: '#6a5040' }}> (b)</span> : null}
            </span>
          </div>
        )
      })
    : [<span key="none" style={{ color: '#4a3d33' }}>None</span>]

  const questReqNodes = item.quest_requirements.length > 0
    ? item.quest_requirements.map((qr, i) => {
        const unmet = [...missingSet].some(d => d.includes(qr.required_quest))
        return (
          <div key={i} className="flex items-center gap-1.5">
            <span style={{ fontSize: '0.6875rem', color: unmet ? '#c9944a' : '#4a9e5c' }}>{unmet ? '▸' : '✓'}</span>
            <span style={{ color: unmet ? '#d4853a' : '#a0b890' }}>{qr.required_quest}</span>
          </div>
        )
      })
    : [<span key="none" style={{ color: '#4a3d33' }}>None</span>]

  return (
    <div className="flex flex-col gap-2 pt-2 mt-1.5" style={{ borderTop: '1px solid #2a2218' }}>

      {/* ── Row 1: Tags ─────────────────────────────────────────────────────── */}
      <div className="flex flex-wrap gap-1.5 items-center">
        {skillCol && skillLabel && (
          <Pill label={skillLabel} bg={skillCol.bg} text={skillCol.text} />
        )}
        {item.difficulty && (
          <Pill label={item.difficulty}
            bg={`${DIFF_COLOR[item.difficulty] ?? '#a08060'}18`}
            text={DIFF_COLOR[item.difficulty] ?? '#a08060'} />
        )}
        {item.length && <Pill label={item.length} bg="#18150f" text="#a08060" />}
        {item.series && <Pill label={`Series: ${item.series}`} bg="#18150f" text="#8870a0" />}
        {intensity && (
          <span className="text-xs px-2 py-0.5 rounded-sm whitespace-nowrap" title={intensity.tip}
            style={{ background: '#18150f', color: intensity.color, border: `1px solid ${intensity.color}28`, fontFamily: 'var(--font-body)', fontWeight: 500 }}>
            {intensity.label}
          </span>
        )}
        <span className="text-xs px-2 py-0.5 rounded-sm ml-auto whitespace-nowrap"
          style={item.is_members
            ? { background: '#1c1808', color: '#c9a830', border: '1px solid #c9a83028' }
            : { background: '#0d1f0d', color: '#4a9e5c', border: '1px solid #4a9e5c28' }}>
          {item.is_members ? '⚔ Members' : 'Free to Play'}
        </span>
      </div>

      {/* ── Row 2: Two-column body ───────────────────────────────────────────── */}
      <div className="flex gap-3 items-start">

        {/* Left: description */}
        <div className="flex-1 min-w-0">
          {desc
            ? <p style={{ margin: 0, fontSize: '0.875rem', color: '#b09878', fontFamily: 'var(--font-body)', lineHeight: 1.55 }}>{desc}</p>
            : <p style={{ margin: 0, fontSize: '0.875rem', color: '#4a3d33', fontFamily: 'var(--font-body)', fontStyle: 'italic' }}>No description available.</p>
          }
        </div>

        {/* Right: uniform stat block */}
        <div style={{ width: '160px', flexShrink: 0 }}>
          <StatRow label="GP / hr">
            {item.gp_per_hour != null
              ? <span style={{ color: gpPositive ? '#4a9e5c' : '#c94a4a', fontFamily: 'var(--font-mono)' }}>
                  {gpPositive ? '+' : '−'}{fmt(Math.abs(item.gp_per_hour))} gp
                </span>
              : item.quest_points != null
                ? <span style={{ color: '#c9a830', fontFamily: 'var(--font-mono)' }}>{item.quest_points} QP reward</span>
                : <span style={{ color: '#4a3d33' }}>—</span>
            }
          </StatRow>
          <StatRow label="XP / hr">
            {item.xp_per_hour != null
              ? <span style={{ color: '#d4b896', fontFamily: 'var(--font-mono)' }}>{fmt(item.xp_per_hour)} xp</span>
              : <span style={{ color: '#4a3d33' }}>—</span>
            }
          </StatRow>
          <StatRow label="Skill reqs">
            <div className="flex flex-col gap-0.5 text-xs">{skillReqNodes}</div>
          </StatRow>
          <StatRow label="Quest reqs">
            <div className="flex flex-col gap-0.5 text-xs">{questReqNodes}</div>
          </StatRow>
        </div>
      </div>

      {/* ── Row 3: Wiki link ─────────────────────────────────────────────────── */}
      {item.wiki_url && (
        <a href={item.wiki_url} target="_blank" rel="noopener noreferrer"
          className="flex items-center justify-center gap-2 py-1.5 rounded-sm transition-all"
          style={{ background: '#18150f', border: '1px solid #3d3428', color: '#a08060', fontSize: '0.8125rem', fontFamily: 'var(--font-body)', textDecoration: 'none' }}
          onMouseEnter={e => { const el = e.currentTarget; el.style.borderColor = '#c9944a'; el.style.color = '#f0c040' }}
          onMouseLeave={e => { const el = e.currentTarget; el.style.borderColor = '#3d3428'; el.style.color = '#a08060' }}>
          <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>
            <polyline points="15 3 21 3 21 9"/>
            <line x1="10" y1="14" x2="21" y2="3"/>
          </svg>
          View on OSRS Wiki
        </a>
      )}
    </div>
  )
}

// ── Collapsed row ─────────────────────────────────────────────────────────────
function ItemRow({ item, nearly, expanded, onToggle }: {
  item: AccessibleItem; nearly?: boolean; expanded: boolean; onToggle: () => void
}) {
  const meta: string[] = []
  if (item.skill_name)   meta.push(resolveFilterSkill(item.skill_name) ?? item.skill_name)
  if (item.xp_per_hour)  meta.push(`${fmt(item.xp_per_hour)} xp/hr`)
  if (item.gp_per_hour)  meta.push(`${fmt(item.gp_per_hour)} gp/hr`)
  if (item.quest_points) meta.push(`${item.quest_points} QP`)
  if (item.difficulty)   meta.push(item.difficulty)

  const accent      = nearly ? '#c9944a' : '#4a9e5c'
  const rowBg       = nearly ? '#1e1408' : '#0f1e0f'
  const borderColor = expanded ? accent : (nearly ? '#3a2010' : '#1a3a20')

  return (
    <div className="rounded-sm text-sm cursor-pointer select-none"
      style={{ background: rowBg, border: `1px solid ${borderColor}`, padding: '0.5rem 0.625rem', transition: 'border-color 0.15s' }}
      onClick={onToggle}>
      <div className="flex items-center gap-1.5">
        <span style={{ color: accent, fontSize: '0.875rem', lineHeight: 1 }}>{nearly ? '▸' : '✓'}</span>
        <span style={{ fontFamily: 'var(--font-body)', fontWeight: 500, color: '#d4b896', flex: 1 }}>{item.name}</span>
        {meta.length > 0 && (
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.6875rem', color: '#a08060', whiteSpace: 'nowrap' }}>
            {meta.join(' · ')}
          </span>
        )}
        <span style={{ color: '#6a5040', fontSize: '0.5625rem', marginLeft: '0.375rem', display: 'inline-block', transform: expanded ? 'rotate(180deg)' : 'none', transition: 'transform 0.2s' }}>
          ▼
        </span>
      </div>
      {expanded && <ItemExpanded item={item} />}
    </div>
  )
}

// ── Tab section ───────────────────────────────────────────────────────────────
function TabSection({ accessible, nearly, emptyText, expandedId, onToggle }: {
  accessible: AccessibleItem[]; nearly: AccessibleItem[]; emptyText: string
  expandedId: number | null; onToggle: (id: number) => void
}) {
  return (
    <div className="flex flex-col gap-3">
      {accessible.length === 0 && nearly.length === 0 ? (
        <div className="text-sm text-parchment-dim py-4 text-center italic">{emptyText}</div>
      ) : (
        <>
          {accessible.length > 0 && (
            <div className="flex flex-col gap-1">
              <div className="heading-category text-green-osrs">Available now ({accessible.length})</div>
              <div className="flex flex-col gap-1">
                {accessible.map(item => (
                  <ItemRow key={item.id} item={item} expanded={expandedId === item.id} onToggle={() => onToggle(item.id)} />
                ))}
              </div>
            </div>
          )}
          {nearly.length > 0 && (
            <div className="flex flex-col gap-1">
              <div className="heading-category text-bronze">Nearly available ({nearly.length})</div>
              <div className="flex flex-col gap-1">
                {nearly.map(item => (
                  <ItemRow key={item.id} item={item} nearly expanded={expandedId === item.id} onToggle={() => onToggle(item.id)} />
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// ── Main ──────────────────────────────────────────────────────────────────────
export default function ContentResults({ result, loading }: Props) {
  const [tab, setTab]             = useState<Tab>('training')
  const [expandedId, setExpanded] = useState<number | null>(null)
  const [skillFilter, setSkillFilter] = useState<string>('all')
  const [sortMode, setSortMode]       = useState<SortMode>('xp')

  const toggleExpand = (id: number) => setExpanded(prev => prev === id ? null : id)

  // Reset filters when a new profile check arrives
  useEffect(() => {
    setSkillFilter('all')
    setSortMode('xp')
  }, [result])

  // useMemo MUST be before early returns to satisfy Rules of Hooks
  const skillOptions = useMemo(() => {
    if (!result) return []
    const seen = new Set<string>()
    for (const item of [
      ...result.accessible_training,
      ...result.nearly_accessible_training,
      ...result.accessible_money,
    ]) {
      // Group Attack/Strength/Defence → 'Combat' in the filter dropdown
      const label = resolveFilterSkill(item.skill_name)
      if (label) seen.add(label)
    }
    return [...seen].sort()
  }, [result])

  if (loading) {
    return <div className="flex items-center justify-center h-48 text-parchment-dim text-sm italic">Checking profile…</div>
  }

  if (!result) {
    return (
      <div className="flex flex-col items-center justify-center h-48 gap-3 text-parchment-dim text-sm text-center">
        <div style={{
          width: '48px', height: '48px', borderRadius: '50%',
          background: 'radial-gradient(circle, rgba(201,148,74,0.12) 0%, transparent 70%)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          border: '1px solid rgba(201,148,74,0.15)',
        }}>
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#c9944a" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/>
            <polyline points="14 2 14 8 20 8"/>
            <line x1="16" y1="13" x2="8" y2="13"/>
            <line x1="16" y1="17" x2="8" y2="17"/>
            <line x1="10" y1="9" x2="8" y2="9"/>
          </svg>
        </div>
        <div>
          <p style={{ fontFamily: 'var(--font-body)', color: '#a08060', marginBottom: '0.25rem' }}>
            Set your skills and quests, then click
          </p>
          <p className="font-display text-gold tracking-wide" style={{ fontSize: '0.8125rem', fontWeight: 600 }}>
            Check available content
          </p>
        </div>
        <p style={{ fontFamily: 'var(--font-mono)', fontSize: '0.5625rem', color: '#4a3d33', letterSpacing: '0.1em' }}>
          TRAINING &middot; MONEY MAKING &middot; QUESTS
        </p>
      </div>
    )
  }

  // Apply skill filter + sort to training and money lists
  const filteredTrainingAcc    = applyFiltersAndSort(result.accessible_training,       skillFilter, sortMode)
  const filteredTrainingNearly = applyFiltersAndSort(result.nearly_accessible_training, skillFilter, sortMode)
  const filteredMoneyAcc       = applyFiltersAndSort(result.accessible_money,           skillFilter, sortMode)

  const hiddenCount = (() => {
    if (tab === 'quests') return 0
    if (tab === 'training')
      return (result.accessible_training.length + result.nearly_accessible_training.length)
             - filteredTrainingAcc.length - filteredTrainingNearly.length
    return result.accessible_money.length - filteredMoneyAcc.length
  })()

  const tabs: { key: Tab; label: string; count: number }[] = [
    { key: 'training', label: 'Training',    count: result.accessible_training.length },
    { key: 'money',    label: 'Money Making', count: result.accessible_money.length },
    { key: 'quests',   label: 'Quests',       count: result.accessible_quests.length },
  ]

  return (
    <div className="flex flex-col gap-3 h-full">
      <div className="flex gap-2 flex-wrap text-xs text-parchment-dim">
        {Object.entries(result.counts).map(([k, v]) => (
          <span key={k} className="bg-stone-light border border-stone-rim font-mono-osrs px-2 py-0.5 rounded-sm">{k}: {v}</span>
        ))}
      </div>

      {/* Filter bar — hidden on quests tab */}
      {tab !== 'quests' && (
        <FilterBar
          skillOptions={skillOptions}
          skillFilter={skillFilter}
          onSkillChange={setSkillFilter}
          sortMode={sortMode}
          onSortChange={setSortMode}
          hiddenCount={hiddenCount}
        />
      )}

      <div className="flex border-b border-stone-rim">
        {tabs.map(t => (
          <button key={t.key} onClick={() => {
            setTab(t.key)
            setExpanded(null)
            if (t.key === 'training') setSortMode('xp')
            if (t.key === 'money')    setSortMode('gp')
          }}
            className={`px-3 py-1.5 text-sm font-display font-medium transition-colors border-b-2 -mb-px tracking-wide ${
              tab === t.key ? 'border-gold text-gold' : 'border-transparent text-parchment-dim hover:text-parchment'
            }`}>
            {t.label}
            <span className={`ml-1 text-xs font-mono-osrs ${tab === t.key ? 'text-gold' : 'text-parchment-dim'}`}>{t.count}</span>
          </button>
        ))}
      </div>

      <div className="flex-1 overflow-y-auto pr-0.5">
        {tab === 'training' && (
          <TabSection
            accessible={filteredTrainingAcc}
            nearly={filteredTrainingNearly}
            emptyText={skillFilter !== 'all' && result.accessible_training.length > 0
              ? `No ${skillFilter} methods visible — clear the skill filter`
              : 'No training methods found for this profile'}
            expandedId={expandedId}
            onToggle={toggleExpand}
          />
        )}
        {tab === 'money' && (
          <TabSection
            accessible={filteredMoneyAcc}
            nearly={[]}
            emptyText={skillFilter !== 'all' && result.accessible_money.length > 0
              ? `No ${skillFilter} methods visible — clear the skill filter`
              : 'No money making methods found for this profile'}
            expandedId={expandedId}
            onToggle={toggleExpand}
          />
        )}
        {tab === 'quests' && (
          <TabSection
            accessible={result.accessible_quests}
            nearly={result.nearly_accessible_quests}
            emptyText="No available quests found for this profile"
            expandedId={expandedId}
            onToggle={toggleExpand}
          />
        )}
      </div>
    </div>
  )
}

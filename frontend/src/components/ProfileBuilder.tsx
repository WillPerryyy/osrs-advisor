import { useState, useRef } from 'react'
import type { Quest, PlayerProfile } from '../types'
import { importHiscores } from '../api/client'
import SkillsGrid from './SkillsGrid'
import QuestsList from './QuestsList'

interface Props {
  profile: PlayerProfile
  quests: Quest[]
  onChange: (profile: PlayerProfile) => void
  onCheck: () => void
  onReset: () => void
  onExport: () => void
  onImportFile: (profile: PlayerProfile) => void
  loading: boolean
}

export default function ProfileBuilder({
  profile, quests, onChange, onCheck, onReset, onExport, onImportFile, loading,
}: Props) {
  const [hiscoresLoading, setHiscoresLoading] = useState(false)
  const [hiscoresError, setHiscoresError] = useState<string | null>(null)
  const fileRef = useRef<HTMLInputElement>(null)

  const set = <K extends keyof PlayerProfile>(key: K, value: PlayerProfile[K]) =>
    onChange({ ...profile, [key]: value })

  const handleImportHiscores = async () => {
    if (!profile.username?.trim()) return
    setHiscoresLoading(true)
    setHiscoresError(null)
    try {
      const levels = await importHiscores(profile.username.trim())
      onChange({ ...profile, levels })
    } catch (e) {
      setHiscoresError(e instanceof Error ? e.message : 'Import failed')
    } finally {
      setHiscoresLoading(false)
    }
  }

  const handleFileImport = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return
    const reader = new FileReader()
    reader.onload = ev => {
      try {
        const parsed = JSON.parse(ev.target?.result as string) as PlayerProfile
        onImportFile(parsed)
      } catch {
        // ignore malformed JSON silently
      }
    }
    reader.readAsText(file)
    // reset so same file can be re-imported
    e.target.value = ''
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Header + persistence buttons */}
      <div className="flex items-center gap-1.5">
        <h2 className="font-display text-sm font-semibold text-gold tracking-wide flex-1">Character</h2>
        <div className="flex gap-1">
          <button onClick={onExport} className="btn-ghost" title="Export profile as JSON">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="7 10 12 15 17 10"/><line x1="12" y1="15" x2="12" y2="3"/>
            </svg>
          </button>
          <button onClick={() => fileRef.current?.click()} className="btn-ghost" title="Import profile from JSON">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><polyline points="17 8 12 3 7 8"/><line x1="12" y1="3" x2="12" y2="15"/>
            </svg>
          </button>
          <button onClick={onReset} className="btn-danger" title="Reset all profile data">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <polyline points="1 4 1 10 7 10"/><path d="M3.51 15a9 9 0 1 0 2.13-9.36L1 10"/>
            </svg>
          </button>
        </div>
        <input ref={fileRef} type="file" accept=".json" className="hidden" onChange={handleFileImport} />
      </div>

      {/* Username + hiscores import */}
      <div className="flex flex-col gap-1">
        <label className="heading-category">Username</label>
        <div className="flex gap-1">
          <input
            type="text"
            placeholder="RSN…"
            value={profile.username ?? ''}
            onChange={e => set('username', e.target.value || null)}
            onKeyDown={e => e.key === 'Enter' && handleImportHiscores()}
            className="input-stone flex-1"
          />
          <button
            onClick={handleImportHiscores}
            disabled={hiscoresLoading || !profile.username?.trim()}
            className="btn-amber"
          >
            {hiscoresLoading ? '…' : 'Import'}
          </button>
        </div>
        {hiscoresError && (
          <span className="text-xs text-red-osrs">{hiscoresError}</span>
        )}
      </div>

      <hr className="section-sep" />

      {/* Membership toggle */}
      <div className="flex flex-col gap-1.5">
        <label className="heading-category">Account type</label>
        <div className="seg-group">
          <button
            type="button"
            onClick={() => set('is_members', false)}
            className={`seg-btn ${!profile.is_members ? 'seg-active-f2p' : ''}`}
          >
            Free to Play
          </button>
          <button
            type="button"
            onClick={() => set('is_members', true)}
            className={`seg-btn ${profile.is_members ? 'seg-active-members' : ''}`}
          >
            ⚔ Members
          </button>
        </div>
      </div>

      {/* GP budget */}
      <div className="flex flex-col gap-1.5">
        <label className="heading-category flex items-center gap-1.5">
          <img
            src="https://oldschool.runescape.wiki/images/Coins_10000.png"
            width={14} height={14} alt=""
            className="object-contain"
            onError={e => (e.currentTarget.style.display = 'none')}
          />
          GP Budget
        </label>
        <input
          type="number"
          min={0}
          step={100000}
          value={profile.gp_budget}
          onChange={e => set('gp_budget', Math.max(0, Number(e.target.value) || 0))}
          className="input-stone"
          placeholder="0"
        />
        <div className="flex gap-1">
          {[0, 100_000, 1_000_000, 5_000_000, 10_000_000, 50_000_000].map(v => (
            <button
              key={v}
              type="button"
              onClick={() => set('gp_budget', v)}
              className={`btn-ghost flex-1 text-[10px] px-0.5 py-0.5 ${profile.gp_budget === v ? 'border-bronze text-bronze' : ''}`}
            >
              {v === 0 ? 'None' : v >= 1_000_000 ? `${v / 1_000_000}M` : `${v / 1_000}k`}
            </button>
          ))}
        </div>
      </div>

      <hr className="section-sep" />

      {/* Skills */}
      <div>
        <div className="heading-category mb-2">Skills</div>
        <SkillsGrid
          levels={profile.levels}
          onChange={(skill, level) => set('levels', { ...profile.levels, [skill]: level })}
        />
      </div>

      <hr className="section-sep" />

      {/* Quests */}
      <div>
        <div className="heading-category mb-2">
          Quests
          {profile.completed_quests.length > 0 && (
            <span className="ml-1 font-normal text-parchment-dim normal-case tracking-normal" style={{ fontFamily: 'var(--font-body)', fontSize: '0.7rem' }}>
              ({profile.completed_quests.length} completed)
            </span>
          )}
        </div>
        <QuestsList
          quests={quests}
          completed={profile.completed_quests}
          onChange={completed => set('completed_quests', completed)}
        />
      </div>

      {/* Check button */}
      <button
        onClick={onCheck}
        disabled={loading}
        className="btn-gold"
      >
        {loading ? 'Checking…' : 'Check available content'}
      </button>
    </div>
  )
}

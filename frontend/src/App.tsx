import { useState, useEffect, useCallback, useRef } from 'react'
import type { Quest, PlayerProfile, ProfileCheckResponse } from './types'
import { DEFAULT_PROFILE } from './types'
import { getQuests, checkPlayer } from './api/client'
import ProfileBuilder from './components/ProfileBuilder'
import ContentResults from './components/ContentResults'

const LS_KEY = 'osrs-advisor-profile'

function loadProfile(): PlayerProfile {
  try {
    const raw = localStorage.getItem(LS_KEY)
    if (raw) return { ...DEFAULT_PROFILE, ...JSON.parse(raw) }
  } catch {
    // ignore corrupt storage
  }
  return DEFAULT_PROFILE
}

export default function App() {
  const [quests, setQuests] = useState<Quest[]>([])
  const [profile, setProfile] = useState<PlayerProfile>(loadProfile)
  const [result, setResult] = useState<ProfileCheckResponse | null>(null)
  const [checking, setChecking] = useState(false)
  const [checkError, setCheckError] = useState<string | null>(null)
  const saveTimer = useRef<ReturnType<typeof setTimeout> | null>(null)

  // Load quests on mount
  useEffect(() => {
    getQuests().then(setQuests).catch(console.error)
  }, [])

  // Auto-save profile to localStorage (debounced 500ms)
  useEffect(() => {
    if (saveTimer.current) clearTimeout(saveTimer.current)
    saveTimer.current = setTimeout(() => {
      localStorage.setItem(LS_KEY, JSON.stringify(profile))
    }, 500)
    return () => {
      if (saveTimer.current) clearTimeout(saveTimer.current)
    }
  }, [profile])

  const handleCheck = useCallback(async () => {
    setChecking(true)
    setCheckError(null)
    try {
      const res = await checkPlayer(profile)
      setResult(res)
    } catch (e) {
      setCheckError(e instanceof Error ? e.message : 'Check failed')
    } finally {
      setChecking(false)
    }
  }, [profile])

  const handleReset = () => {
    localStorage.removeItem(LS_KEY)
    setProfile(DEFAULT_PROFILE)
    setResult(null)
  }

  const handleExport = () => {
    const blob = new Blob([JSON.stringify(profile, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `osrs-profile-${profile.username ?? 'unnamed'}.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  const handleImportFile = (imported: PlayerProfile) => {
    setProfile({ ...DEFAULT_PROFILE, ...imported })
    setResult(null)
  }

  return (
    <div className="min-h-screen bg-obsidian p-4">
      <div className="max-w-6xl mx-auto">
        {/* Page header */}
        <header className="mb-6 text-center">
          <div className="flex items-center justify-center gap-3 mb-1">
            <span className="header-ornament" aria-hidden="true" />
            <h1 className="font-display text-2xl font-bold text-gold tracking-widest" style={{ textShadow: '0 0 20px rgba(240,192,64,0.25)' }}>
              OSRS Advisor
            </h1>
            <span className="header-ornament" aria-hidden="true" style={{ transform: 'scaleX(-1)' }} />
          </div>
          <p className="text-xs text-parchment-dim tracking-wide font-display uppercase" style={{ letterSpacing: '0.2em' }}>
            Enter your stats to discover available content
          </p>
        </header>

        {/* Main layout */}
        <div className="flex flex-col lg:flex-row gap-4">
          {/* Left panel — Profile Builder */}
          <div className="panel w-full lg:w-72 shrink-0 self-start">
            <ProfileBuilder
              profile={profile}
              quests={quests}
              onChange={setProfile}
              onCheck={handleCheck}
              onReset={handleReset}
              onExport={handleExport}
              onImportFile={handleImportFile}
              loading={checking}
            />
          </div>

          {/* Right panel — Results */}
          <div className="panel flex-1 min-h-[500px]">
            {checkError && (
              <div className="mb-3 text-sm text-red-osrs bg-red-osrs border border-[#8b2a2a] rounded-sm px-3 py-2">
                {checkError}
              </div>
            )}
            <ContentResults result={result} loading={checking} />
          </div>
        </div>
      </div>
    </div>
  )
}

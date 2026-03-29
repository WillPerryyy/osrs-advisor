import type { PlayerProfile, ProfileCheckResponse, Quest, Skill } from '../types'

const BASE = '/api'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(BASE + path, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!res.ok) {
    const text = await res.text().catch(() => res.statusText)
    throw new Error(`${res.status}: ${text}`)
  }
  return res.json() as Promise<T>
}

export const getSkills = (): Promise<Skill[]> =>
  request('/skills')

export const getQuests = (): Promise<Quest[]> =>
  request('/quests')

export const checkPlayer = (profile: PlayerProfile): Promise<ProfileCheckResponse> =>
  request('/player/check', { method: 'POST', body: JSON.stringify(profile) })

export const importHiscores = (username: string): Promise<Record<string, number>> =>
  request(`/hiscores/${encodeURIComponent(username)}`)

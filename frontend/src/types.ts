// Mirrors backend Pydantic models

export interface Skill {
  id: number
  name: string
}

export interface Quest {
  id: number
  name: string
  wiki_url: string | null
  is_members: number
  quest_points: number
  difficulty: string | null
  length: string | null
  series: string | null
  skill_requirements: SkillRequirementOut[]
  quest_requirements: QuestRequirementOut[]
}

export interface SkillRequirementOut {
  skill_id: number
  skill_name: string
  level_required: number
  is_boostable: number
}

export interface QuestRequirementOut {
  required_quest: string
}

export interface PlayerProfile {
  username: string | null
  is_members: boolean
  levels: Record<string, number>
  completed_quests: string[]
  gp_budget: number
}

export interface MissingRequirement {
  type: 'skill' | 'quest' | 'membership'
  description: string
}

export interface AccessibleItem {
  id: number
  name: string
  wiki_url: string | null
  content_type: string | null
  skill_name: string | null
  xp_per_hour: number | null
  gp_per_hour: number | null
  quest_points: number | null
  difficulty: string | null
  length: string | null
  series: string | null
  intensity: string | null
  description: string | null
  is_members: number
  skill_requirements: SkillRequirementOut[]
  quest_requirements: { required_quest: string }[]
  missing: MissingRequirement[]
}

export interface ProfileCheckResponse {
  accessible_training: AccessibleItem[]
  accessible_money: AccessibleItem[]
  accessible_quests: AccessibleItem[]
  nearly_accessible_training: AccessibleItem[]
  nearly_accessible_quests: AccessibleItem[]
  counts: Record<string, number>
  profile: PlayerProfile
}

export const SKILL_CATEGORIES: Record<string, string[]> = {
  Combat:   ['Attack', 'Strength', 'Defence', 'Ranged', 'Prayer', 'Magic', 'Hitpoints'],
  Gathering:['Mining', 'Fishing', 'Woodcutting', 'Farming', 'Hunter'],
  Artisan:  ['Crafting', 'Smithing', 'Herblore', 'Fletching', 'Cooking', 'Firemaking', 'Runecrafting', 'Construction'],
  Support:  ['Agility', 'Thieving', 'Slayer'],
  Other:    ['Sailing'], // New OSRS skill — frontend only, not yet in backend DB
}

export const ALL_SKILLS = Object.values(SKILL_CATEGORIES).flat()

export const DIFFICULTY_COLOURS: Record<string, string> = {
  Novice:       'bg-green-100 text-green-800',
  Intermediate: 'bg-blue-100 text-blue-800',
  Experienced:  'bg-yellow-100 text-yellow-800',
  Master:       'bg-orange-100 text-orange-800',
  Grandmaster:  'bg-red-100 text-red-800',
}

export const DEFAULT_PROFILE: PlayerProfile = {
  username: null,
  is_members: true,
  levels: Object.fromEntries(ALL_SKILLS.map(s => [s, 1])),
  completed_quests: [],
  gp_budget: 0,
}

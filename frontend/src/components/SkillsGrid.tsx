// OSRS canonical skill tab layout: 3 columns × 8 rows
// Matches the in-game skills interface exactly (with Sailing as the 24th skill)
const OSRS_LAYOUT: string[][] = [
  ['Attack',       'Hitpoints',    'Mining'],
  ['Strength',     'Agility',      'Smithing'],
  ['Defence',      'Herblore',     'Fishing'],
  ['Ranged',       'Thieving',     'Cooking'],
  ['Prayer',       'Crafting',     'Firemaking'],
  ['Magic',        'Fletching',    'Woodcutting'],
  ['Runecrafting', 'Slayer',       'Farming'],
  ['Construction', 'Hunter',       'Sailing'],
]

const SKILL_ABBREV: Record<string, string> = {
  Attack: 'Att', Strength: 'Str', Defence: 'Def', Ranged: 'Rng',
  Prayer: 'Pray', Magic: 'Mag', Hitpoints: 'HP', Agility: 'Agi',
  Herblore: 'Herb', Thieving: 'Thv', Crafting: 'Craft', Fletching: 'Fletch',
  Slayer: 'Slay', Mining: 'Mine', Smithing: 'Smith', Fishing: 'Fish',
  Cooking: 'Cook', Firemaking: 'FM', Woodcutting: 'WC', Farming: 'Farm',
  Runecrafting: 'RC', Construction: 'Con', Hunter: 'Hunt', Sailing: 'Sail',
}

const ICON_OVERRIDES: Record<string, string> = {
  Runecrafting: 'https://oldschool.runescape.wiki/images/Runecraft_icon.png',
}

function iconUrl(skill: string) {
  return ICON_OVERRIDES[skill] ?? `https://oldschool.runescape.wiki/images/${skill.replace(/ /g, '_')}_icon.png`
}

interface Props {
  levels: Record<string, number>
  onChange: (skill: string, level: number) => void
}

export default function SkillsGrid({ levels, onChange }: Props) {
  return (
    <div className="grid grid-cols-3 gap-1">
      {OSRS_LAYOUT.flat().map(skill => (
        <label
          key={skill}
          title={skill}
          className="flex items-center gap-1 bg-stone-dark border border-stone-rim rounded-sm px-1.5 py-1 cursor-pointer hover:border-bronze transition-colors group"
        >
          <img
            src={iconUrl(skill)}
            alt={skill}
            width={18}
            height={18}
            className="shrink-0 object-contain"
            onError={e => (e.currentTarget.style.display = 'none')}
          />
          <span style={{
            fontFamily: 'var(--font-mono)',
            fontSize: '0.5625rem',
            color: '#6a5040',
            lineHeight: 1,
            minWidth: 0,
            overflow: 'hidden',
            whiteSpace: 'nowrap',
          }}>
            {SKILL_ABBREV[skill] ?? skill.slice(0, 4)}
          </span>
          <input
            type="number"
            min={1}
            max={99}
            value={levels[skill] ?? 1}
            onChange={e => {
              const v = Math.max(1, Math.min(99, Number(e.target.value) || 1))
              onChange(skill, v)
            }}
            style={{
              background: 'transparent',
              border: 'none',
              outline: 'none',
              boxShadow: 'none',
              fontFamily: 'var(--font-mono)',
              fontSize: '0.8125rem',
              color: '#f0c040',
              width: '2rem',
              textAlign: 'right',
              padding: 0,
              marginLeft: 'auto',
              MozAppearance: 'textfield',
            } as React.CSSProperties}
          />
        </label>
      ))}
    </div>
  )
}

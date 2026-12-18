import { useEffect, useState } from 'react'
import { Globe2 } from 'lucide-react'

const images = import.meta.glob<string>('/node_modules/flag-icons/flags/4x3/[a-z][a-z].svg', {
  exhaustive: true, import: 'default', query: '?no-inline',
})
const regionNames = new Intl.DisplayNames(['en'], { type: 'region', fallback: 'none' })
const flagsByCountry = new Map<string, () => Promise<string>>()

function normalize(value: string) {
  return value.trim().normalize('NFKD').replace(/\p{M}/gu, '').toLowerCase()
}

for (const [path, load] of Object.entries(images)) {
  const code = path.slice(-6, -4)
  flagsByCountry.set(code, load)
  const name = regionNames.of(code.toUpperCase())
  if (name) flagsByCountry.set(normalize(name), load)
}

for (const [alias, code] of Object.entries({
  uk: 'gb', gbr: 'gb', usa: 'us', 'united states of america': 'us',
  uae: 'ae', turkey: 'tr', 'czech republic': 'cz', 'russian federation': 'ru',
})) {
  const load = flagsByCountry.get(code)
  if (load) flagsByCountry.set(alias, load)
}

export default function CountryFlag({ country }: { country: string }) {
  const load = flagsByCountry.get(normalize(country))
  const [image, setImage] = useState<{ load: typeof load; url: string }>()
  useEffect(() => {
    if (!load) return
    let active = true
    load().then((url) => { if (active) setImage({ load, url }) }).catch(() => {
      if (active) setImage(undefined)
    })
    return () => { active = false }
  }, [load])

  return image && image.load === load
    ? <img className="command-country-flag" src={image.url} width={15} height={15} alt="" />
    : <Globe2 className="command-country-flag" size={15} aria-hidden="true" />
}

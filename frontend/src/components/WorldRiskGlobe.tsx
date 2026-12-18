import { useEffect, useRef, useState, type CSSProperties } from 'react'
import { ChevronLeft, ChevronRight, Pause, Play } from 'lucide-react'
import landDots from '../assets/world-land-dots.png'

const size = 420
const center = size / 2
const radius = 183
const radians = Math.PI / 180
const pitchSin = Math.sin(11 * radians)
const pitchCos = Math.cos(11 * radians)

type Vector = { x: number; y: number; z: number }
export type GlobeMarker = { id: string; latitude: number; longitude: number; color: string }

function spherePoint(latitude: number, longitude: number): Vector {
  const phi = latitude * radians
  const lambda = longitude * radians
  return { x: Math.cos(phi) * Math.sin(lambda), y: -Math.sin(phi), z: Math.cos(phi) * Math.cos(lambda) }
}

function project({ x, y, z }: Vector, sine: number, cosine: number): Vector {
  const depth = x * sine + z * cosine
  return {
    x: center + radius * (x * cosine - z * sine),
    y: center + radius * (y * pitchCos + depth * pitchSin),
    z: depth * pitchCos - y * pitchSin,
  }
}

async function loadLand() {
  const image = new Image()
  image.src = landDots
  await image.decode()
  const canvas = document.createElement('canvas')
  canvas.width = image.naturalWidth
  canvas.height = image.naturalHeight
  const ctx = canvas.getContext('2d', { willReadFrequently: true })
  if (!ctx) return []
  ctx.drawImage(image, 0, 0)
  const { data } = ctx.getImageData(0, 0, canvas.width, canvas.height)
  const land: Vector[] = []
  // Invert the projection used to produce the bundled Natural Earth dot raster.
  for (let y = 4; y < canvas.height - 4; y += 5) {
    const latitude = 84 - y * 149 / canvas.height
    const parallel = 0.88 + 0.12 * Math.cos(latitude * radians)
    for (let x = 4; x < canvas.width - 4; x += 5) {
      if (!data[((y + 1) * canvas.width + x + 1) * 4 + 3]) continue
      land.push(spherePoint(latitude, (x - canvas.width / 2) * 380 / (parallel * canvas.width)))
    }
  }
  return land
}

let landPromise: Promise<Vector[]> | undefined

const grid = [
  ...[-60, -30, 0, 30, 60].map((latitude) =>
    Array.from({ length: 73 }, (_, index) => spherePoint(latitude, 5 * index - 180))),
  ...[-150, -120, -90, -60, -30, 0, 30, 60, 90, 120, 150, 180].map((longitude) =>
    Array.from({ length: 37 }, (_, index) => spherePoint(5 * index - 90, longitude))),
]

function drawGlobe(ctx: CanvasRenderingContext2D, land: Vector[], bearing: number) {
  const sine = Math.sin(bearing)
  const cosine = Math.cos(bearing)
  ctx.clearRect(0, 0, size, size)

  const ocean = ctx.createRadialGradient(center - 54, center - 58, 8, center, center, radius)
  ocean.addColorStop(0, '#12394f')
  ocean.addColorStop(0.78, '#082538')
  ocean.addColorStop(1, '#041221')
  ctx.beginPath()
  ctx.arc(center, center, radius, 0, Math.PI * 2)
  ctx.fillStyle = ocean
  ctx.fill()
  ctx.save()
  ctx.clip()

  ctx.strokeStyle = '#4acbe23b'
  ctx.lineWidth = 1
  for (const line of grid) {
    ctx.beginPath()
    let drawing = false
    for (const point of line) {
      const projected = project(point, sine, cosine)
      if (projected.z < 0) {
        drawing = false
      } else {
        if (drawing) ctx.lineTo(projected.x, projected.y)
        else ctx.moveTo(projected.x, projected.y)
        drawing = true
      }
    }
    ctx.stroke()
  }

  ctx.fillStyle = '#60e1e3'
  for (const point of land) {
    const projected = project(point, sine, cosine)
    if (projected.z <= 0) continue
    ctx.globalAlpha = 0.24 + projected.z * 0.64
    ctx.fillRect(projected.x, projected.y, 2.3, 2.3)
  }
  ctx.restore()

  ctx.beginPath()
  ctx.arc(center, center, radius, 0, Math.PI * 2)
  ctx.strokeStyle = '#5bdfebc0'
  ctx.lineWidth = 1.5
  ctx.shadowColor = '#33cef9'
  ctx.shadowBlur = 11
  ctx.stroke()
  ctx.shadowBlur = 0
}

export default function WorldRiskGlobe({ markers, selected, onSelect }: {
  markers: GlobeMarker[]
  selected?: string
  onSelect: (id: string) => void
}) {
  const stage = useRef<HTMLDivElement>(null)
  const canvas = useRef<HTMLCanvasElement>(null)
  const markerElements = useRef(new Map<string, HTMLButtonElement>())
  const bearing = useRef(-37 * radians)
  const redraw = useRef(() => {})
  const [paused, setPaused] = useState(false)

  useEffect(() => {
    const viewport = stage.current
    const ctx = canvas.current?.getContext('2d')
    if (!viewport || !ctx) return
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)')
    const locations = markers.map((marker) => ({ id: marker.id, point: spherePoint(marker.latitude, marker.longitude) }))
    let land: Vector[] = []
    let active = true
    let visible = false
    let timestamp = 0
    let frame = 0

    function draw() {
      if (!ctx) return
      const angle = bearing.current
      drawGlobe(ctx, land, angle)
      const sine = Math.sin(angle)
      const cosine = Math.cos(angle)
      for (const location of locations) {
        const button = markerElements.current.get(location.id)
        if (!button) continue
        const point = project(location.point, sine, cosine)
        button.hidden = point.z < 0.14
        button.style.left = `${point.x / size * 100}%`
        button.style.top = `${point.y / size * 100}%`
      }
    }
    redraw.current = draw

    function animate(now: number) {
      if (!viewport) return
      if (now - timestamp >= 32) {
        if (timestamp && !viewport.matches(':hover, :focus-within')) {
          bearing.current = (bearing.current + Math.min(now - timestamp, 50) * 0.00019) % (2 * Math.PI)
          draw()
        }
        timestamp = now
      }
      frame = requestAnimationFrame(animate)
    }

    function updateMotion() {
      cancelAnimationFrame(frame)
      timestamp = 0
      if (visible && !paused && !reducedMotion.matches && !document.hidden) frame = requestAnimationFrame(animate)
    }

    const observer = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting
      updateMotion()
    })
    observer.observe(viewport)
    reducedMotion.addEventListener('change', updateMotion)
    document.addEventListener('visibilitychange', updateMotion)
    draw()
    const request = landPromise ??= loadLand().catch(() => {
      landPromise = undefined
      return []
    })
    void request.then((points) => {
      if (!active) return
      land = points
      draw()
    })

    return () => {
      active = false
      observer.disconnect()
      cancelAnimationFrame(frame)
      reducedMotion.removeEventListener('change', updateMotion)
      document.removeEventListener('visibilitychange', updateMotion)
      redraw.current = () => {}
    }
  }, [markers, paused])

  function turn(degrees: number) {
    bearing.current += degrees * radians
    redraw.current()
  }

  return <>
    <div className="flow-world-stage" ref={stage}>
      <canvas ref={canvas} className="flow-world-globe" width={size} height={size}
        role="img" aria-label="Rotating 3D world map" />
      {markers.map((marker) => <button type="button" className="flow-map-marker" key={marker.id}
        ref={(element) => {
          if (element) markerElements.current.set(marker.id, element)
          else markerElements.current.delete(marker.id)
        }}
        style={{ '--marker-color': marker.color } as CSSProperties}
        aria-label={`Show demo account ${marker.id}`} aria-pressed={marker.id === selected}
        onClick={() => onSelect(marker.id)}><span aria-hidden="true" /></button>)}
    </div>
    <div className="flow-preview-tools flow-globe-tools" aria-label="Globe controls">
      <button type="button" aria-label="Rotate globe west" onClick={() => turn(-45)}><ChevronLeft size={14} /></button>
      <button type="button" aria-label="Rotate globe east" onClick={() => turn(45)}><ChevronRight size={14} /></button>
      <button type="button" className="flow-globe-motion" aria-label={paused ? 'Play globe rotation' : 'Pause globe rotation'}
        onClick={() => setPaused((value) => !value)}>{paused ? <Play size={13} /> : <Pause size={13} />}</button>
    </div>
  </>
}

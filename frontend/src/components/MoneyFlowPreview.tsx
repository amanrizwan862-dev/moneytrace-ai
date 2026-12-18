import { useEffect, useMemo, useRef, useState, type CSSProperties, type PointerEvent } from 'react'
import { ArrowUpRight, Minus, Network, Plus, RotateCcw } from 'lucide-react'
import { Link } from 'react-router-dom'
import { getNetwork, type NetworkData } from '../services/workspace'
import WorldRiskGlobe from './WorldRiskGlobe'

const width = 960
const height = 460
const plotHeight = 400
const previewLimit = 72
const colors = { high: '#ff7982', medium: '#ffc271', low: '#55efd1' }
// Fixed display positions on the basemap for the built-in fictional dataset.
const demoMapPositions = [
  { latitude: 37, longitude: -98 },
  { latitude: -13, longitude: -54 },
  { latitude: 48, longitude: 10 },
  { latitude: 22, longitude: 79 },
  { latitude: -27, longitude: 135 },
]

type Transfer = NetworkData['edges'][number]
type Point = { x: number; y: number; activity: number; hotspot: boolean }

function sampleTransfers(transfers: Transfer[]) {
  if (transfers.length <= previewLimit) return transfers

  // Preserve the highest-ranked transfers and sample the remaining risk-ordered results for context.
  const priorityCount = 24
  const contextCount = previewLimit - priorityCount
  const context = transfers.slice(priorityCount)
  return [
    ...transfers.slice(0, priorityCount),
    ...Array.from({ length: contextCount }, (_, index) => context[Math.floor(index * context.length / contextCount)]),
  ]
}

function positionAccounts(edges: Transfer[]) {
  const neighbors = new Map<string, Set<string>>()
  const activity = new Map<string, number>()
  for (const { sender, receiver } of edges) {
    for (const [account, other] of [[sender, receiver], [receiver, sender]]) {
      const links = neighbors.get(account) ?? new Set<string>()
      links.add(other)
      neighbors.set(account, links)
      activity.set(account, (activity.get(account) ?? 0) + 1)
    }
  }

  // Group the accounts by connectivity so nearby points share actual transfer evidence.
  const groups: string[][] = []
  const visited = new Set<string>()
  for (const account of neighbors.keys()) {
    if (visited.has(account)) continue
    const group = [account]
    visited.add(account)
    for (const member of group) {
      for (const neighbor of neighbors.get(member) ?? []) {
        if (visited.has(neighbor)) continue
        group.push(neighbor)
        visited.add(neighbor)
      }
    }
    groups.push(group.sort((a, b) => (activity.get(b) ?? 0) - (activity.get(a) ?? 0)))
  }
  groups.sort((a, b) => b.length - a.length)

  const points = new Map<string, Point>()
  if (!groups.length) return points

  const rows = Math.max(1, Math.round(Math.sqrt(groups.length / 1.7)))
  const rowHeight = (plotHeight - 48) / rows
  let offset = 0
  for (let row = 0; row < rows; row++) {
    const columns = Math.ceil((groups.length - offset) / (rows - row))
    const columnWidth = (width - 48) / columns
    for (let column = 0; column < columns; column++) {
      const group = groups[offset + column]
      const centerX = 24 + (column + 0.5) * columnWidth
      const centerY = 24 + (row + 0.5) * rowHeight + Math.min(38, rowHeight * 0.12) * (column % 2 ? 1 : -1)
      const spread = Math.min(1, Math.sqrt(group.length / 5))
      group.forEach((account, index) => {
        const angle = index * Math.PI * (3 - Math.sqrt(5)) + column * 0.8
        const radius = Math.sqrt(index / group.length)
        points.set(account, {
          x: centerX + Math.cos(angle) * radius * spread * columnWidth * 0.42,
          y: centerY + Math.sin(angle) * radius * spread * rowHeight * 0.35,
          activity: activity.get(account) ?? 0,
          hotspot: index === 0 || (group.length >= 10 && index === 2),
        })
      })
    }
    offset += columns
  }
  return points
}

function drawDensity(ctx: CanvasRenderingContext2D, points: Map<string, Point>) {
  const step = 5
  const columns = Math.ceil(width / step)
  const rows = Math.ceil(plotHeight / step)
  const density = new Float32Array(columns * rows)
  for (const point of points.values()) {
    const radius = Math.min(98, 49 + Math.sqrt(point.activity) * 12)
    for (let row = Math.max(0, Math.floor((point.y - radius) / step)); row < Math.min(rows, (point.y + radius) / step); row++) {
      for (let column = Math.max(0, Math.floor((point.x - radius) / step)); column < Math.min(columns, (point.x + radius) / step); column++) {
        const distance = Math.hypot((column * step - point.x) / radius, (row * step - point.y) / (radius * 0.72))
        if (distance < 1) density[row * columns + column] += (1 - distance) ** 2
      }
    }
  }

  for (let row = 0; row < rows; row++) {
    for (let column = 0; column < columns; column++) {
      const strength = density[row * columns + column]
      if (strength < 0.06) continue
      ctx.fillStyle = `rgba(32, 155, 220, ${Math.min(0.56, 0.08 + strength * 0.35)})`
      ctx.fillRect(column * step, row * step, strength > 0.6 ? 2.9 : 2, strength > 0.6 ? 2.9 : 2)
    }
  }
}

function renderNetwork(canvas: HTMLCanvasElement, nodes: NetworkData['nodes'], edges: Transfer[], points: Map<string, Point>) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  ctx.clearRect(0, 0, width, height)
  drawDensity(ctx, points)

  const seen = new Set<string>()
  for (const { sender, receiver, flagged } of edges) {
    const a = points.get(sender)
    const b = points.get(receiver)
    const route = JSON.stringify([sender, receiver, flagged])
    if (!a || !b || seen.has(route)) continue
    seen.add(route)
    ctx.beginPath()
    ctx.moveTo(a.x, a.y)
    if (sender === receiver) {
      ctx.bezierCurveTo(a.x - 18, a.y - 28, a.x + 18, a.y - 28, a.x, a.y)
    } else {
      ctx.quadraticCurveTo((a.x + b.x) / 2, (a.y + b.y) / 2 - 19, b.x, b.y)
    }
    ctx.strokeStyle = flagged ? '#ffc27168' : '#5ad9fc61'
    ctx.lineWidth = flagged ? 1.5 : 1.25
    ctx.stroke()
  }

  for (const { id, band } of nodes) {
    const point = points.get(id)
    if (!point) continue
    const { x, y, hotspot } = point
    const color = band === 'high' ? colors.high : band === 'medium' ? colors.medium : colors.low
    if (hotspot) {
      const radius = 31 + Math.min(20, point.activity * 1.5)
      const glow = ctx.createRadialGradient(x, y, 0, x, y, radius)
      glow.addColorStop(0, '#45fde8b0')
      glow.addColorStop(0.33, '#06d7e05a')
      glow.addColorStop(1, '#02bcd400')
      ctx.fillStyle = glow
      ctx.fillRect(x - radius, y - radius, radius * 2, radius * 2)
      for (const [ring, opacity] of [[10, 'cb'], [18, '77'], [27, '3e']] as const) {
        ctx.beginPath()
        ctx.arc(x, y, ring, 0, 2 * Math.PI)
        ctx.strokeStyle = '#53ffde' + opacity
        ctx.lineWidth = 1.4
        ctx.stroke()
      }
    }

    ctx.beginPath()
    ctx.arc(x, y, hotspot ? 4.3 : 3.3, 0, 2 * Math.PI)
    ctx.fillStyle = color
    ctx.fill()
  }
}

function tiltPreview(event: PointerEvent<HTMLDivElement>) {
  if (event.pointerType !== 'mouse') return
  const viewport = event.currentTarget
  const bounds = viewport.getBoundingClientRect()
  const x = (event.clientX - bounds.left) / bounds.width - 0.5
  const y = (event.clientY - bounds.top) / bounds.height - 0.5
  viewport.style.setProperty('--flow-tilt-x', `${-y * 20}deg`)
  viewport.style.setProperty('--flow-tilt-y', `${x * 24}deg`)
}

function resetTilt(event: PointerEvent<HTMLDivElement>) {
  event.currentTarget.style.removeProperty('--flow-tilt-x')
  event.currentTarget.style.removeProperty('--flow-tilt-y')
}

export default function MoneyFlowPreview({ datasetId, demo = false }: { datasetId?: string; demo?: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const [data, setData] = useState<NetworkData>()
  const [failed, setFailed] = useState(false)
  const [view, setView] = useState('all')
  const [zoom, setZoom] = useState(1)
  const [selectedMarker, setSelectedMarker] = useState<string>()
  const geographic = view === 'world'
  const flaggedOnly = view === 'flagged'
  const edges = useMemo(() => sampleTransfers((data?.edges ?? []).filter((edge) => !flaggedOnly || edge.flagged)), [data, flaggedOnly])
  const points = useMemo(() => positionAccounts(edges), [edges])
  const mapMarkers = useMemo(() => {
    if (!geographic || !demo || !data) return []
    const activity = new Map<string, number>()
    for (const { sender, receiver } of data.edges) {
      for (const account of new Set([sender, receiver])) {
        activity.set(account, (activity.get(account) ?? 0) + 1)
      }
    }
    return data.nodes
      .filter((node) => activity.has(node.id))
      .sort((a, b) => (b.score ?? -1) - (a.score ?? -1) || (activity.get(b.id) ?? 0) - (activity.get(a.id) ?? 0))
      .slice(0, demoMapPositions.length)
      .map((node, index) => ({
        ...node, ...demoMapPositions[index], transfers: activity.get(node.id) ?? 0,
        color: node.band === 'high' ? colors.high : node.band === 'medium' ? colors.medium : colors.low,
      }))
  }, [data, demo, geographic])
  const activeMarker = mapMarkers.find((marker) => marker.id === selectedMarker) ?? mapMarkers[0]

  useEffect(() => {
    if (!datasetId) return
    let active = true
    getNetwork(datasetId, {}).then((network) => {
      if (active) setData(network)
    }).catch(() => {
      if (active) setFailed(true)
    })
    return () => { active = false }
  }, [datasetId])

  useEffect(() => {
    if (canvas.current && data) renderNetwork(canvas.current, data.nodes, edges, points)
  }, [data, edges, points, geographic])

  return (
    <section className="data-panel flow-preview">
      <div className="command-panel-head">
        <h2><Network size={15} aria-hidden="true" /> Money flow overview</h2>
        <select aria-label="Transfer preview filter" value={view}
          onChange={(event) => { setView(event.target.value); setZoom(1) }}>
          <option value="all">All transfers</option>
          <option value="flagged" disabled={!data?.edges.length}>Flagged only</option>
          <option value="world">World map</option>
        </select>
      </div>
      <div className="flow-preview-canvas" style={{ '--flow-map-scale': zoom } as CSSProperties}
        onPointerMove={edges.length && !geographic ? tiltPreview : undefined}
        onPointerLeave={resetTilt} onPointerCancel={resetTilt}>
        {geographic ? <WorldRiskGlobe markers={mapMarkers} selected={activeMarker?.id} onSelect={setSelectedMarker} />
          : edges.length > 0 ? <>
          <div className="flow-preview-scene">
            <div className="flow-preview-grid" aria-hidden="true" />
            <canvas ref={canvas} width={width} height={height} role="img" aria-label="Preview of accounts linked by transfers" />
          </div>
          <ul className="flow-preview-legend" aria-label="Account risk levels">
            <li><i /> High</li>
            <li><i /> Medium</li>
            <li><i /> Low or unscored</li>
          </ul>
        </> : <p>{failed ? 'Network preview unavailable.' : !datasetId ? 'Run analysis to preview account connections.'
          : !data ? 'Loading network preview.' : flaggedOnly ? 'No flagged transfers in this preview.' : 'No account connections to display.'}</p>}
        {(geographic || edges.length > 0) && <div className="flow-preview-tools" aria-label="Preview zoom">
          <button type="button" aria-label="Zoom preview in" disabled={zoom >= 1.8}
            onClick={() => setZoom((value) => Math.min(1.8, value + 0.2))}><Plus size={14} /></button>
          <button type="button" aria-label="Zoom preview out" disabled={zoom <= 1}
            onClick={() => setZoom((value) => Math.max(1, value - 0.2))}><Minus size={14} /></button>
          <button type="button" aria-label="Reset preview zoom" onClick={() => setZoom(1)}><RotateCcw size={12} /></button>
        </div>}
        {geographic && <span className="flow-map-message">
          {mapMarkers.length ? 'Illustrative demo positions' : 'No transaction locations in this dataset'}
        </span>}
      </div>
      {activeMarker && <div className="flow-map-detail" role="status" aria-label="Selected map account">
        <strong>{activeMarker.id}</strong>
        <span className={`risk-pill risk-${activeMarker.band ?? 'low'}`}>
          {activeMarker.score == null ? 'Unscored' : `${activeMarker.band} risk · ${activeMarker.score}/100`}
        </span>
        <span>{activeMarker.transfers.toLocaleString()} linked {activeMarker.transfers === 1 ? 'transfer' : 'transfers'}</span>
        <Link to={'/network?account=' + encodeURIComponent(activeMarker.id)}>
          View transfers <ArrowUpRight size={12} aria-hidden="true" />
        </Link>
      </div>}
      <div className="flow-preview-footer">
        <small>{geographic ? 'Map data by Natural Earth' : edges.length > 0 && `${points.size} accounts · ${edges.length} ${flaggedOnly ? 'flagged ' : ''}transfers shown`}</small>
        <Link to="/network">Open network <ArrowUpRight size={13} aria-hidden="true" /></Link>
      </div>
    </section>
  )
}

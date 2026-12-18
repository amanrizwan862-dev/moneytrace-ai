import { LoadingSkeleton } from '../components/WorkspaceFeedback'
import { useEffect, useRef, useState, type FormEvent } from 'react'
import cytoscape, { type Core, type ElementDefinition } from 'cytoscape'
import { Expand, ImageDown, Minus, Plus } from 'lucide-react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAnalysis } from '../hooks/useAnalysis'
import { AnalysisPanel, detectionNames, TransactionEvidence } from '../components/AnalysisResults'
import { getNetwork, type NetworkData, type NetworkFilters } from '../services/workspace'

function graphElements(data: NetworkData): ElementDefinition[] {
  return [
    ...data.nodes.map((node) => ({
      data: { id: 'account:' + node.id, name: node.id }, classes: node.band ? 'node-' + node.band : '',
    })),
    ...data.edges.map((edge) => ({
      data: { id: 'transfer:' + edge.id, source: 'account:' + edge.sender, target: 'account:' + edge.receiver,
        label: edge.amount + (edge.currency ? ' ' + edge.currency : '') },
      classes: edge.flagged ? 'flagged-edge' : '',
    })),
  ]
}

export default function NetworkPage() {
  const state = useAnalysis()
  const [params] = useSearchParams()
  const initialAccount = params.get('account') ?? ''
  const [filters, setFilters] = useState<NetworkFilters>({ account: initialAccount })
  const [network, setNetwork] = useState<NetworkData | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)
  const [selected, setSelected] = useState('')
  const [pathIndex, setPathIndex] = useState('')
  const container = useRef<HTMLDivElement>(null)
  const graph = useRef<Core | null>(null)
  const id = state.selection?.id
  const runId = state.result?.run.id

  useEffect(() => {
    if (!id) return
    let active = true
    setLoading(true)
    setError('')
    setSelected('')
    setPathIndex('')
    getNetwork(id, filters).then((data) => {
      if (active) setNetwork(data)
    }).catch((cause: Error) => {
      if (active) { setNetwork(null); setError(cause.message) }
    }).finally(() => { if (active) setLoading(false) })
    return () => { active = false }
  }, [id, runId, filters])

  useEffect(() => {
    if (!container.current || !network?.edges.length) return
    const cy = cytoscape({
      container: container.current,
      elements: graphElements(network),
      minZoom: 0.12,
      maxZoom: 3,
      wheelSensitivity: 0.25,
      layout: network.nodes.length > 180 ? { name: 'grid', padding: 30 } : { name: 'cose', animate: false, padding: 30, numIter: 450 },
      style: [
        { selector: 'node', style: { label: 'data(name)', 'background-color': '#143447', 'border-width': 2, 'border-color': '#51e3dc',
          'underlay-color': '#4be3d6', 'underlay-opacity': 0.13, 'underlay-padding': 5, 'underlay-shape': 'ellipse',
          color: '#dfedf9', 'font-size': 11, 'text-valign': 'bottom', 'text-margin-y': 7, width: 23, height: 23,
          'text-outline-color': '#081420', 'text-outline-width': 2 } },
        { selector: '.node-medium', style: { 'background-color': '#51321a', 'border-color': '#ffc36f', 'underlay-color': '#ffc36f' } },
        { selector: '.node-high', style: { 'background-color': '#5b2632', 'border-color': '#ff96a3', 'underlay-color': '#ff96a3' } },
        { selector: 'edge', style: { width: 1.4, 'line-color': '#395b86', 'target-arrow-color': '#6ca8e5',
          'target-arrow-shape': 'triangle', 'curve-style': 'bezier', 'arrow-scale': 0.8 } },
        { selector: '.flagged-edge', style: { width: 2.7, 'line-color': '#e7a14a', 'target-arrow-color': '#ffba6b' } },
        { selector: '.path-edge', style: { width: 3, 'line-color': '#ffbb60', 'target-arrow-color': '#ffd69d',
          'underlay-color': '#fc9b3e', 'underlay-opacity': 0.22, 'underlay-padding': 8,
          label: 'data(label)', color: '#ffe5ba', 'font-size': 9, 'text-background-color': '#111c2c',
          'text-background-opacity': 1, 'text-background-padding': '2px' } },
        { selector: '.focused', style: { 'border-color': '#e4fffb', 'border-width': 4 } },
        { selector: '.muted', style: { opacity: 0.24 } },
      ],
    })
    cy.on('tap', 'node, edge', (event) => setSelected(event.target.id()))
    cy.on('tap', (event) => { if (event.target === cy) setSelected('') })
    const resize = new ResizeObserver(() => cy.resize())
    resize.observe(container.current)
    graph.current = cy
    return () => { resize.disconnect(); cy.destroy(); graph.current = null }
  }, [network])

  useEffect(() => {
    const cy = graph.current
    if (!cy || !network) return
    cy.elements().removeClass('focused muted path-edge')
    const selectedElement = cy.getElementById(selected)
    if (selectedElement.nonempty()) {
      const neighbors = selected.startsWith('account:') ? selectedElement.closedNeighborhood() : cy.edges().filter((item) => item.id() === selected).connectedNodes().union(selectedElement)
      cy.elements().not(neighbors).addClass('muted')
      selectedElement.addClass(selectedElement.isNode() ? 'focused' : 'path-edge')
    }
    const path = pathIndex !== '' ? network.paths[Number(pathIndex)] : undefined
    if (path) {
      const pathItems = cy.collection()
      for (const record of path.transaction_ids) {
        const edge = cy.getElementById('transfer:' + record)
        edge.removeClass('muted').addClass('path-edge')
        edge.connectedNodes().removeClass('muted')
        pathItems.merge(edge).merge(edge.connectedNodes())
      }
      if (pathItems.nonempty()) {
        cy.elements().not(pathItems).addClass('muted')
        cy.fit(pathItems, 72)
        if (cy.zoom() > 1.25) {
          cy.zoom({ level: 1.25, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
        }
      }
    }
  }, [network, selected, pathIndex])

  function apply(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const form = new FormData(event.currentTarget)
    setFilters({
      account: String(form.get('account') ?? '').trim(), from_date: String(form.get('from_date')),
      to_date: String(form.get('to_date')), min_amount: String(form.get('min_amount')),
      flagged_only: form.has('flagged_only') ? 'true' : '',
    })
  }

  function zoom(factor: number) {
    const cy = graph.current
    if (cy) cy.zoom({ level: cy.zoom() * factor, renderedPosition: { x: cy.width() / 2, y: cy.height() / 2 } })
  }

  function exportImage() {
    const cy = graph.current
    if (!cy) return
    const link = document.createElement('a')
    link.href = cy.png({ bg: '#081521', scale: 2 })
    link.download = 'moneytrace-network.png'
    link.click()
  }

  const node = network?.nodes.find((item) => selected === 'account:' + item.id)
  const edge = network?.edges.find((item) => selected === 'transfer:' + item.id)
  return (
    <>
      <div className="workspace-title"><div><h1>Money Flow Network</h1><p>Explore directed transfers and trace related risk evidence.</p></div></div>
      {state.selection?.is_demo && <p className="dataset-feedback"><span className="demo-tag">Synthetic demo</span> Fictional sample transactions</p>}
      {!id && <AnalysisPanel title="Dataset"><Link to="/datasets" className="workspace-action">Select an imported dataset</Link></AnalysisPanel>}
      {id && (
        <>
          <form className="workspace-filters" onSubmit={apply}>
            <label>Account<input name="account" defaultValue={initialAccount} maxLength={255} placeholder="Any account" /></label>
            <label>From date<input name="from_date" type="date" /></label>
            <label>To date<input name="to_date" type="date" /></label>
            <label>Minimum transfer<input name="min_amount" type="number" min="0" step="0.000001" placeholder="Any amount" /></label>
            <label className="checkbox"><input name="flagged_only" type="checkbox" /> Flagged only</label>
            <button className="workspace-action primary" type="submit" disabled={loading}>Apply filters</button>
          </form>
          {error && <p role="alert" className="dataset-feedback error">{error}</p>}
          {loading && <LoadingSkeleton label="Loading transfers" />}
          {network?.truncated && <p className="dataset-feedback">Showing 400 transfers ordered by risk. Apply a filter to narrow the network.</p>}
          <div className="network-layout">
            <section className="data-panel network-panel">
              <div className="network-panel-head">
                <div><h2>Transaction network</h2>
                  {!!network?.edges.length && <p className="network-count">{network.nodes.length} accounts · {network.edges.length} transfers</p>}
                </div>
                <div className="network-toolbar">
                <button className="workspace-action" aria-label="Zoom in" disabled={!network?.edges.length} onClick={() => zoom(1.25)}><Plus size={16} /></button>
                <button className="workspace-action" aria-label="Zoom out" disabled={!network?.edges.length} onClick={() => zoom(0.8)}><Minus size={16} /></button>
                <button className="workspace-action" disabled={!network?.edges.length} onClick={() => graph.current?.fit(undefined, 32)}><Expand size={15} />Fit network</button>
                <button className="workspace-action" disabled={!network?.edges.length} onClick={exportImage}><ImageDown size={15} />Save PNG</button>
                </div>
              </div>
              <div className="network-canvas" ref={container} aria-label="Interactive network" />
              {!loading && !!network && !network.edges.length && <p className="dataset-muted">No transfers match these filters.</p>}
              {network && network.edges.length > 0 && (
                <ul className="network-legend" aria-label="Network risk legend">
                  <li><span className="graph-low" /> Low or unscored account</li>
                  <li><span className="graph-medium" /> Medium risk</li>
                  <li><span className="graph-high" /> High risk</li>
                  <li><span className="graph-flagged" /> Flagged transfer</li>
                </ul>
              )}
            </section>
            <div className="network-details">
              <AnalysisPanel title="Network selection">
                <label className="workspace-field">Account or transfer
                  <select value={selected} onChange={(event) => setSelected(event.target.value)}>
                    <option value="">Choose an account or transfer</option>
                    <optgroup label="Accounts">{network?.nodes.map((item) => <option key={item.id} value={'account:' + item.id}>{item.id}</option>)}</optgroup>
                    <optgroup label="Transfers">{network?.edges.map((item) => <option key={item.id} value={'transfer:' + item.id}>
                      {item.transaction_id ?? `Row ${item.source_row}`} · {item.sender} → {item.receiver}
                    </option>)}</optgroup>
                  </select>
                </label>
                {node && <div className="network-selected">
                  <strong>{node.id}</strong><p>{node.score === null ? 'Risk assessment pending.' : `Risk ${node.score}/100 · ${node.band}`}</p>
                  {node.score !== null && <Link className="workspace-action" to={'/investigations?kind=account&target=' + encodeURIComponent(node.id)}>Investigate account</Link>}
                </div>}
                {edge && <div className="network-selected">
                  <strong>{edge.transaction_id ?? `Row ${edge.source_row}`}</strong>
                  <p>{edge.sender} → {edge.receiver}</p>
                  <p>{edge.amount} {edge.currency} · {new Date(edge.timestamp).toLocaleString()}</p>
                  {!!edge.evidence.length && <TransactionEvidence transaction={edge} />}
                </div>}
              </AnalysisPanel>
              <AnalysisPanel title="Suspicious paths">
                {!!network?.paths.length ? <label className="workspace-field">Evidence path
                  <select value={pathIndex} onChange={(event) => setPathIndex(event.target.value)}>
                    <option value="">Select a path to highlight</option>
                    {network.paths.map((path, index) => <option key={index} value={index}>
                      {detectionNames[path.code]} · {path.accounts.join(' → ')}
                    </option>)}
                  </select>
                </label> : <p className="dataset-muted">No complete evidence paths in this view.</p>}
                {pathIndex !== '' && network?.paths[Number(pathIndex)] && <ol className="network-path-steps" aria-label="Highlighted path transfers">
                  {network.paths[Number(pathIndex)].transaction_ids.map((id, index) => {
                    const transfer = network.edges.find((item) => item.id === id)
                    if (!transfer) return null
                    return <li key={id}>
                      <button type="button" onClick={() => setSelected('transfer:' + id)}
                        aria-pressed={selected === 'transfer:' + id}>
                        <span>{index + 1}</span><strong>{transfer.sender} → {transfer.receiver}</strong>
                        <small>{transfer.amount} {transfer.currency}</small>
                      </button>
                    </li>
                  })}
                </ol>}
              </AnalysisPanel>
            </div>
          </div>
        </>
      )}
    </>
  )
}

import { useEffect, useMemo, useRef, useState } from 'react'
import AccountDossierContent from './AccountDossierContent.jsx'
import CornerMarks from './CornerMarks.jsx'
import RiskBadge from './RiskBadge.jsx'

const RISK_FILL = {
  CRITICAL: '#9B1C1C',
  HIGH: '#C2410C',
  MEDIUM: '#B45309',
  LOW: '#5C5C5C',
}

const RISK_STROKE = {
  CRITICAL: '#E06C6C',
  HIGH: '#EA7A47',
  MEDIUM: '#E09F3E',
  LOW: '#9A9891',
}

function getNodeWidth(id) {
  return Math.max(122, String(id).length * 7.8 + 26)
}

const NODE_HEIGHT = 42

function extractGraphElements(graphAlerts, riskMap) {
  const nodesMap = new Map()
  const edgesMap = new Map()

  function addNode(id, role) {
    if (!id) return
    const risk = riskMap.get(id)
    const existing = nodesMap.get(id)
    if (!existing) {
      nodesMap.set(id, {
        id,
        role,
        riskLevel: risk ? String(risk.risk_level).toUpperCase() : 'LOW',
        riskScore: risk ? risk.risk_score : null,
        width: getNodeWidth(id),
        height: NODE_HEIGHT,
      })
    } else if (role === 'cycle' || role === 'intermediary') {
      existing.role = role
    }
  }

  function addEdge(tx, kind, alertId, currency) {
    if (!tx || !tx.sender_id || !tx.receiver_id) return
    const edgeKey = `${alertId}:${tx.transaction_id || ''}:${tx.sender_id}->${tx.receiver_id}`
    if (!edgesMap.has(edgeKey)) {
      edgesMap.set(edgeKey, {
        key: edgeKey,
        id: tx.transaction_id || '',
        from: tx.sender_id,
        to: tx.receiver_id,
        amount: tx.amount,
        currency: currency || '',
        type: tx.transaction_type || '',
        timestamp: tx.timestamp || '',
        kind,
        alertId,
      })
    }
  }

  for (const alert of graphAlerts) {
    const evidence = alert.evidence || {}
    const currency = evidence.currency || ''

    if (alert.rule_name === 'circular_flow') {
      const txs = Array.isArray(evidence.transactions) ? evidence.transactions : []
      for (const acc of alert.involved_accounts || []) {
        addNode(acc, 'cycle')
      }
      for (const tx of txs) {
        addNode(tx.sender_id, 'cycle')
        addNode(tx.receiver_id, 'cycle')
        addEdge(tx, 'cycle', alert.alert_id, currency)
      }
    } else if (alert.rule_name === 'pass_through') {
      const center = evidence.intermediary_account
      if (center) addNode(center, 'intermediary')
      const events = Array.isArray(evidence.events) ? evidence.events : []
      for (const ev of events) {
        if (ev.received) {
          addNode(ev.received.sender_id, 'source')
          addNode(
            ev.received.receiver_id,
            ev.received.receiver_id === center ? 'intermediary' : 'default',
          )
          addEdge(ev.received, 'incoming', alert.alert_id, currency)
        }
        for (const fw of ev.forwarded || []) {
          addNode(
            fw.sender_id,
            fw.sender_id === center ? 'intermediary' : 'default',
          )
          addNode(fw.receiver_id, 'destination')
          addEdge(fw, 'outgoing', alert.alert_id, currency)
        }
      }
    } else {
      for (const acc of alert.involved_accounts || []) {
        addNode(acc, 'default')
      }
      const txs = Array.isArray(evidence.transactions) ? evidence.transactions : []
      for (const tx of txs) {
        addNode(tx.sender_id, 'default')
        addNode(tx.receiver_id, 'default')
        addEdge(tx, 'default', alert.alert_id, currency)
      }
    }
  }

  return {
    nodes: Array.from(nodesMap.values()),
    edges: Array.from(edgesMap.values()),
  }
}

function layoutComponents(nodes, edges) {
  const adjacency = new Map()
  for (const n of nodes) adjacency.set(n.id, new Set())
  for (const e of edges) {
    adjacency.get(e.from)?.add(e.to)
    adjacency.get(e.to)?.add(e.from)
  }

  const visited = new Set()
  const components = []
  for (const n of nodes) {
    if (visited.has(n.id)) continue
    const comp = []
    const queue = [n.id]
    visited.add(n.id)
    while (queue.length) {
      const curr = queue.shift()
      comp.push(nodes.find((item) => item.id === curr))
      for (const nb of adjacency.get(curr) || []) {
        if (!visited.has(nb)) {
          visited.add(nb)
          queue.push(nb)
        }
      }
    }
    components.push(comp)
  }

  const positions = new Map()
  const colWidth = 600
  const height = 470
  const totalWidth = Math.max(1060, components.length * colWidth)
  const startOffset = (totalWidth - components.length * colWidth) / 2

  components.forEach((comp, cIdx) => {
    const cx = startOffset + cIdx * colWidth + colWidth / 2
    const cy = height / 2
    const hasIntermediary = comp.find((n) => n.role === 'intermediary')
    const isAllCycle = comp.every((n) => n.role === 'cycle')

    if (isAllCycle) {
      const rx = 180
      const ry = 148
      comp.forEach((n, i) => {
        const angle = -Math.PI / 2 + (2 * Math.PI * i) / comp.length
        positions.set(n.id, {
          x: cx + Math.cos(angle) * rx,
          y: cy + Math.sin(angle) * ry,
        })
      })
    } else if (hasIntermediary) {
      positions.set(hasIntermediary.id, { x: cx, y: cy })
      const compIds = new Set(comp.map((n) => n.id))
      const ins = []
      const outs = []
      for (const n of comp) {
        if (n.id === hasIntermediary.id) continue
        const isIn = edges.some(
          (e) => compIds.has(e.from) && e.from === n.id && e.to === hasIntermediary.id,
        )
        if (isIn) ins.push(n)
        else outs.push(n)
      }
      const leftX = cx - 210
      const rightX = cx + 210
      ins.forEach((n, i) => {
        const step = ins.length === 1 ? 0 : (i - (ins.length - 1) / 2) * 168
        positions.set(n.id, { x: leftX, y: cy + step })
      })
      outs.forEach((n, i) => {
        const step = outs.length === 1 ? 0 : (i - (outs.length - 1) / 2) * 168
        positions.set(n.id, { x: rightX, y: cy + step })
      })
    } else {
      const radius = Math.min(165, 70 + comp.length * 24)
      comp.forEach((n, i) => {
        const angle = -Math.PI / 2 + (2 * Math.PI * i) / comp.length
        positions.set(n.id, {
          x: cx + Math.cos(angle) * radius,
          y: cy + Math.sin(angle) * radius,
        })
      })
    }
  })

  return { positions, width: totalWidth, height }
}

function clipToRectEdge(from, to, rectW, rectH, padding = 4) {
  const dx = to.x - from.x
  const dy = to.y - from.y
  const hw = rectW / 2 + padding
  const hh = rectH / 2 + padding
  const scaleX = dx !== 0 ? hw / Math.abs(dx) : Infinity
  const scaleY = dy !== 0 ? hh / Math.abs(dy) : Infinity
  const t = Math.min(scaleX, scaleY)
  return {
    x: from.x + dx * t,
    y: from.y + dy * t,
  }
}

export default function NetworkSection({ data }) {
  const graphAlerts = data?.graph_alerts || []
  const accountRisks = data?.account_risks || []
  const [selectedAlertId, setSelectedAlertId] = useState(null)
  const [activeNodeId, setActiveNodeId] = useState(null)
  const [zoom, setZoom] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const [dragging, setDragging] = useState(false)
  const dragStartRef = useRef({ x: 0, y: 0, panX: 0, panY: 0 })

  useEffect(() => {
    setSelectedAlertId(null)
    setActiveNodeId(null)
    setZoom(1)
    setPan({ x: 0, y: 0 })
  }, [data])

  const alertMap = useMemo(() => {
    const map = new Map()
    for (const a of [...(data?.rule_alerts || []), ...(data?.graph_alerts || [])]) {
      map.set(a.alert_id, a)
    }
    return map
  }, [data])

  const riskMap = useMemo(() => {
    const map = new Map()
    for (const item of accountRisks) {
      map.set(item.account_id, item)
    }
    return map
  }, [accountRisks])

  const { nodes, edges } = useMemo(
    () => extractGraphElements(graphAlerts, riskMap),
    [graphAlerts, riskMap],
  )
  const { positions, width, height } = useMemo(
    () => layoutComponents(nodes, edges),
    [nodes, edges],
  )

  const highlightedAlert = useMemo(
    () => graphAlerts.find((a) => a.alert_id === selectedAlertId) || null,
    [graphAlerts, selectedAlertId],
  )

  const highlightedAccounts = useMemo(() => {
    if (!highlightedAlert) return null
    return new Set(highlightedAlert.involved_accounts || [])
  }, [highlightedAlert])

  function handleResetView() {
    setZoom(1)
    setPan({ x: 0, y: 0 })
  }

  function handleZoom(delta) {
    setZoom((prev) => Math.max(0.6, Math.min(2.2, Number((prev + delta).toFixed(2)))))
  }

  function handlePointerDown(event) {
    if (event.target.closest('.graph-node')) return
    setDragging(true)
    dragStartRef.current = {
      x: event.clientX,
      y: event.clientY,
      panX: pan.x,
      panY: pan.y,
    }
    event.currentTarget.setPointerCapture?.(event.pointerId)
  }

  function handlePointerMove(event) {
    if (!dragging) return
    const dx = event.clientX - dragStartRef.current.x
    const dy = event.clientY - dragStartRef.current.y
    setPan({
      x: dragStartRef.current.panX + dx,
      y: dragStartRef.current.panY + dy,
    })
  }

  function handlePointerUp() {
    setDragging(false)
  }

  const hasHighlight = Boolean(highlightedAlert)
  const activeNodeRisk = activeNodeId ? riskMap.get(activeNodeId) || null : null

  return (
    <section id="network" className="dark-section reveal reveal-visible">
      <div className="section-container">
        <div className="section-header section-header-dark">
          <span className="section-num section-num-dark">04.</span>
          <div>
            <p className="section-eyebrow section-eyebrow-dark">NETWORK</p>
            <h2 className="section-title section-title-dark">
              Flagged account flows
            </h2>
          </div>
        </div>

        {graphAlerts.length === 0 ? (
          <div className="dark-empty-state">No network patterns found</div>
        ) : (
          <div className="network-layout">
            <div className="network-canvas-panel">
              <CornerMarks dark />
              <div className="network-toolbar">
                <div className="network-controls">
                  <button
                    type="button"
                    className="dark-ctrl-btn"
                    onClick={() => handleZoom(-0.2)}
                    aria-label="Zoom out"
                  >
                    −
                  </button>
                  <span className="zoom-readout">{Math.round(zoom * 100)}%</span>
                  <button
                    type="button"
                    className="dark-ctrl-btn"
                    onClick={() => handleZoom(0.2)}
                    aria-label="Zoom in"
                  >
                    +
                  </button>
                  <button
                    type="button"
                    className="dark-tab"
                    onClick={handleResetView}
                  >
                    RESET VIEW
                  </button>
                  {hasHighlight && (
                    <button
                      type="button"
                      className="dark-tab"
                      onClick={() => setSelectedAlertId(null)}
                    >
                      SHOW ALL
                    </button>
                  )}
                </div>

                <span className="network-hint">
                  Drag to pan · Click node for dossier
                </span>
              </div>

              <div
                className={`network-viewport ${dragging ? 'network-viewport-dragging' : ''}`}
                onPointerDown={handlePointerDown}
                onPointerMove={handlePointerMove}
                onPointerUp={handlePointerUp}
                onPointerCancel={handlePointerUp}
              >
                <svg
                  className="network-svg"
                  viewBox={`0 0 ${width} ${height}`}
                  role="img"
                  aria-label="Transaction network drawn from graph alerts"
                >
                  <defs>
                    <marker
                      id="arrow-cycle"
                      markerWidth="10"
                      markerHeight="10"
                      refX="8"
                      refY="5"
                      orient="auto"
                    >
                      <path d="M0,1 L9,5 L0,9 Z" fill="#C2410C" />
                    </marker>
                    <marker
                      id="arrow-incoming"
                      markerWidth="10"
                      markerHeight="10"
                      refX="8"
                      refY="5"
                      orient="auto"
                    >
                      <path d="M0,1 L9,5 L0,9 Z" fill="#E8E6E1" />
                    </marker>
                    <marker
                      id="arrow-outgoing"
                      markerWidth="10"
                      markerHeight="10"
                      refX="8"
                      refY="5"
                      orient="auto"
                    >
                      <path d="M0,1 L9,5 L0,9 Z" fill="#00B386" />
                    </marker>
                    <marker
                      id="arrow-muted"
                      markerWidth="10"
                      markerHeight="10"
                      refX="8"
                      refY="5"
                      orient="auto"
                    >
                      <path d="M0,1 L9,5 L0,9 Z" fill="#3A3A3A" />
                    </marker>
                  </defs>

                  <g stroke="#212121" strokeWidth="1">
                    {Array.from({ length: Math.ceil(width / 48) + 1 }).map((_, i) => (
                      <line
                        key={`v-${i}`}
                        x1={i * 48}
                        y1={0}
                        x2={i * 48}
                        y2={height}
                      />
                    ))}
                    {Array.from({ length: Math.ceil(height / 48) + 1 }).map((_, i) => (
                      <line
                        key={`h-${i}`}
                        x1={0}
                        y1={i * 48}
                        x2={width}
                        y2={i * 48}
                      />
                    ))}
                  </g>

                  <g
                    transform={`translate(${width / 2 + pan.x}, ${height / 2 + pan.y}) scale(${zoom}) translate(${-width / 2}, ${-height / 2})`}
                  >
                    <g className="edge-lines-layer">
                      {edges.map((edge) => {
                        const fromNode = nodes.find((n) => n.id === edge.from)
                        const toNode = nodes.find((n) => n.id === edge.to)
                        const fromPos = positions.get(edge.from)
                        const toPos = positions.get(edge.to)
                        if (!fromNode || !toNode || !fromPos || !toPos) return null

                        const start = clipToRectEdge(
                          fromPos,
                          toPos,
                          fromNode.width,
                          fromNode.height,
                          2,
                        )
                        const end = clipToRectEdge(
                          toPos,
                          fromPos,
                          toNode.width,
                          toNode.height,
                          8,
                        )

                        const active = !hasHighlight || edge.alertId === selectedAlertId
                        const strokeColor = !active
                          ? '#333333'
                          : edge.kind === 'cycle'
                            ? '#C2410C'
                            : edge.kind === 'outgoing'
                              ? '#00B386'
                              : '#E8E6E1'
                        const markerId = !active
                          ? 'url(#arrow-muted)'
                          : edge.kind === 'cycle'
                            ? 'url(#arrow-cycle)'
                            : edge.kind === 'outgoing'
                              ? 'url(#arrow-outgoing)'
                              : 'url(#arrow-incoming)'

                        return (
                          <line
                            key={edge.key}
                            x1={start.x}
                            y1={start.y}
                            x2={end.x}
                            y2={end.y}
                            stroke={strokeColor}
                            strokeWidth={active && edge.kind === 'cycle' ? '2.6' : '2'}
                            markerEnd={markerId}
                          />
                        )
                      })}
                    </g>

                    <g className="edge-labels-layer">
                      {edges.map((edge) => {
                        const fromPos = positions.get(edge.from)
                        const toPos = positions.get(edge.to)
                        if (!fromPos || !toPos) return null
                        const mx = (fromPos.x + toPos.x) / 2
                        const my = (fromPos.y + toPos.y) / 2
                        const dx = toPos.x - fromPos.x
                        const dy = toPos.y - fromPos.y
                        const dist = Math.hypot(dx, dy) || 1
                        const nx = -dy / dist
                        const ny = dx / dist
                        const offset = edge.kind === 'cycle' ? 26 : 0
                        const lx = mx + nx * offset
                        const ly = my + ny * offset

                        const amountText =
                          typeof edge.amount === 'number'
                            ? `${edge.currency ? `${edge.currency} ` : ''}${edge.amount.toLocaleString()}`
                            : edge.id
                        const boxW = Math.max(92, amountText.length * 6.9 + 16)
                        const active = !hasHighlight || edge.alertId === selectedAlertId

                        return (
                          <g key={`lbl-${edge.key}`}>
                            <rect
                              x={lx - boxW / 2}
                              y={ly - 12}
                              width={boxW}
                              height={24}
                              fill={active ? '#141414' : '#181818'}
                              stroke={active ? '#454545' : '#262626'}
                              strokeWidth="1"
                            />
                            <text
                              x={lx}
                              y={ly + 4}
                              textAnchor="middle"
                              fill={active ? '#E8E6E1' : '#5E5C56'}
                              fontSize="10"
                              fontFamily="Space Mono, monospace"
                            >
                              {amountText}
                            </text>
                          </g>
                        )
                      })}
                    </g>

                    <g className="nodes-layer">
                      {nodes.map((node) => {
                        const pos = positions.get(node.id)
                        if (!pos) return null
                        const active =
                          !hasHighlight || highlightedAccounts?.has(node.id)
                        const fill = active
                          ? RISK_FILL[node.riskLevel] || RISK_FILL.LOW
                          : '#1D1D1D'
                        const stroke = active
                          ? RISK_STROKE[node.riskLevel] || RISK_STROKE.LOW
                          : '#333333'
                        const textFill = active ? '#FFFFFF' : '#666666'
                        const subFill = active ? '#E8E6E1' : '#4E4E4E'

                        return (
                          <g
                            key={node.id}
                            className="graph-node"
                            onClick={() => setActiveNodeId(node.id)}
                          >
                            <rect
                              x={pos.x - node.width / 2}
                              y={pos.y - node.height / 2}
                              width={node.width}
                              height={node.height}
                              fill={fill}
                              stroke={node.id === activeNodeId ? '#00B386' : stroke}
                              strokeWidth={
                                node.id === activeNodeId
                                  ? '3'
                                  : active
                                    ? '1.8'
                                    : '1'
                              }
                            />
                            <text
                              x={pos.x}
                              y={pos.y - 3}
                              textAnchor="middle"
                              fill={textFill}
                              fontSize="10.5"
                              fontWeight="700"
                              fontFamily="Space Mono, monospace"
                            >
                              {node.id}
                            </text>
                            <text
                              x={pos.x}
                              y={pos.y + 12}
                              textAnchor="middle"
                              fill={subFill}
                              fontSize="8.5"
                              fontFamily="Space Mono, monospace"
                            >
                              {node.riskLevel}
                              {node.riskScore != null ? ` · ${node.riskScore}` : ''}
                            </text>
                          </g>
                        )
                      })}
                    </g>
                  </g>
                </svg>
              </div>

              <div className="network-legend-bar">
                <div className="legend-group">
                  <span className="legend-title">NODES (RISK):</span>
                  <span className="legend-item">
                    <span className="legend-box swatch-critical" />
                    CRITICAL
                  </span>
                  <span className="legend-item">
                    <span className="legend-box swatch-high" />
                    HIGH
                  </span>
                  <span className="legend-item">
                    <span className="legend-box swatch-medium" />
                    MEDIUM
                  </span>
                  <span className="legend-item">
                    <span className="legend-box swatch-low" />
                    LOW
                  </span>
                </div>
                <div className="legend-group">
                  <span className="legend-title">EDGES:</span>
                  <span className="legend-item">
                    <span className="legend-swatch swatch-cycle" />
                    CYCLE
                  </span>
                  <span className="legend-item">
                    <span className="legend-swatch swatch-in" />
                    INCOMING
                  </span>
                  <span className="legend-item">
                    <span className="legend-swatch swatch-out" />
                    FORWARDED
                  </span>
                </div>
              </div>
            </div>

            <div className="network-sidebar">
              {activeNodeRisk ? (
                <div className="network-dossier-panel">
                  <div className="network-dossier-header">
                    <div>
                      <p className="mono-label">SELECTED NODE</p>
                      <h3 className="drawer-title">{activeNodeRisk.account_id}</h3>
                    </div>
                    <button
                      type="button"
                      className="close-btn"
                      onClick={() => setActiveNodeId(null)}
                      aria-label="Back to detected patterns"
                    >
                      ×
                    </button>
                  </div>
                  <button
                    type="button"
                    className="back-to-patterns-btn"
                    onClick={() => setActiveNodeId(null)}
                  >
                    ← Back to detected patterns
                  </button>
                  <AccountDossierContent
                    selected={activeNodeRisk}
                    alertMap={alertMap}
                    compact
                  />
                </div>
              ) : (
                <>
                  <div className="sidebar-heading-row">
                    <span className="mono-id-dark">
                      DETECTED PATTERNS ({graphAlerts.length})
                    </span>
                    {hasHighlight && (
                      <button
                        type="button"
                        className="dark-link-btn"
                        onClick={() => setSelectedAlertId(null)}
                      >
                        Clear
                      </button>
                    )}
                  </div>

                  {graphAlerts.map((alert) => {
                    const isSelected = alert.alert_id === selectedAlertId
                    return (
                      <div
                        key={alert.alert_id}
                        className={`dark-alert-card ${
                          isSelected ? 'dark-alert-card-active' : ''
                        }`}
                      >
                        <CornerMarks dark />
                        <button
                          type="button"
                          className="dark-card-trigger"
                          aria-pressed={isSelected}
                          onClick={() =>
                            setSelectedAlertId((prev) =>
                              prev === alert.alert_id ? null : alert.alert_id,
                            )
                          }
                        >
                          <div className="dark-card-top">
                            <span className="mono-id-dark">{alert.alert_id}</span>
                            <RiskBadge level={alert.severity} />
                          </div>
                          <h3 className="dark-card-title">
                            {String(alert.rule_name).replace(/_/g, ' ')}
                          </h3>
                          <p className="dark-card-reason">{alert.reason}</p>
                          <p className="dark-card-meta">
                            {alert.evidence?.currency
                              ? `CURRENCY: ${alert.evidence.currency} · `
                              : ''}
                            {alert.transaction_ids.length} TRANSFERS
                            {alert.evidence?.fastest_loop_hours != null
                              ? ` · LOOP: ${alert.evidence.fastest_loop_hours}h`
                              : ''}
                          </p>
                          <span className="dark-highlight-hint">
                            {isSelected
                              ? 'HIGHLIGHTED — CLICK TO SHOW ALL'
                              : 'CLICK TO HIGHLIGHT PATTERN →'}
                          </span>
                        </button>

                        <div className="dark-account-links">
                          {alert.involved_accounts.map((acc) => (
                            <button
                              key={acc}
                              type="button"
                              className="dark-chip-btn"
                              onClick={() => setActiveNodeId(acc)}
                            >
                              {acc} →
                            </button>
                          ))}
                        </div>
                      </div>
                    )
                  })}
                </>
              )}
            </div>
          </div>
        )}
      </div>
    </section>
  )
}

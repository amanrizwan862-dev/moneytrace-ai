import { useId, useState } from 'react'
import {
  Area, AreaChart, Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer,
  Tooltip, XAxis, YAxis,
} from 'recharts'
import type { AnalyticsData } from '../services/workspace'
import { AnalysisPanel, detectionNames } from './AnalysisResults'

const colors = { teal: '#2ee4cb', blue: '#67b7fc', amber: '#ffb766', red: '#ff7a82', muted: '#9fb3cb' }
const tooltipStyle = { background: '#111d32', border: '1px solid #2b405d', color: '#edf5ff', borderRadius: 8 }
const number = new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 })

function Trend({ data, label, color }: {
  data: { period: string; value: number }[]
  label: string
  color: string
}) {
  const gradient = useId()
  return (
    <div className="chart-frame" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data} margin={{ left: 0, right: 8, top: 8, bottom: 0 }}>
          <defs><linearGradient id={gradient} x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity={0.42} />
            <stop offset="100%" stopColor={color} stopOpacity={0.02} />
          </linearGradient></defs>
          <CartesianGrid stroke="#25364b" strokeDasharray="3 4" vertical={false} />
          <XAxis dataKey="period" tickLine={false} axisLine={false} tick={{ fill: colors.muted, fontSize: 10 }} minTickGap={20} height={23} />
          <YAxis tickLine={false} axisLine={false} width={43} tick={{ fill: colors.muted, fontSize: 10 }}
            tickFormatter={(value) => Intl.NumberFormat(undefined, { notation: 'compact' }).format(value)} />
          <Tooltip contentStyle={tooltipStyle} formatter={(value) => number.format(Number(value))} />
          <Area type="monotone" dataKey="value" name={label} stroke={color} strokeWidth={1.8} fill={`url(#${gradient})`} fillOpacity={1}
            dot={data.length === 1} isAnimationActive={false} />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  )
}

function Columns({ data, label, color }: {
  data: { name: string; value: number }[]
  label: string
  color: string
}) {
  const gradient = useId()
  const short = data.slice(0, 8)
  return (
    <div className="chart-frame" role="img" aria-label={label}>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={short} layout="vertical" margin={{ left: 6, right: 15, top: 8, bottom: 0 }}>
          <defs><linearGradient id={gradient} x1="0" x2="1" y1="0" y2="0">
            <stop offset="0%" stopColor={color} stopOpacity={0.42} />
            <stop offset="100%" stopColor={color} />
          </linearGradient></defs>
          <CartesianGrid stroke="#27384d" strokeDasharray="3 4" horizontal={false} />
          <XAxis type="number" allowDecimals={false} tickLine={false} axisLine={false} tick={{ fill: colors.muted, fontSize: 10 }} />
          <YAxis type="category" dataKey="name" interval={0} tickLine={false} axisLine={false}
            width={82} tick={{ fill: colors.muted, fontSize: 10 }} />
          <Tooltip contentStyle={tooltipStyle} cursor={{ fill: '#26364e66' }} />
          <Bar dataKey="value" name={label} fill={`url(#${gradient})`} radius={[0, 4, 4, 0]} maxBarSize={28} isAnimationActive={false} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}

function RiskPie({ data, label }: { data: Record<string, number>; label: string }) {
  const fills: Record<string, string> = { low: colors.teal, medium: colors.amber, high: colors.red }
  const values = Object.entries(data).map(([name, value]) => ({ name, value }))
  const total = values.reduce((sum, item) => sum + item.value, 0)
  return (
    <div className="risk-chart">
      <div className="chart-frame risk-ring" role="img" aria-label={label}>
        <span className="risk-ring-total" aria-hidden="true"><strong>{total.toLocaleString()}</strong><small>Total</small></span>
        <ResponsiveContainer width="100%" height="100%">
          <PieChart>
            <Tooltip contentStyle={tooltipStyle} />
            <Pie data={values} dataKey="value" nameKey="name" innerRadius="60%" outerRadius="79%" paddingAngle={2}
              stroke="#0a1527" isAnimationActive={false}>
              {values.map((item) => <Cell key={item.name} fill={fills[item.name]} />)}
            </Pie>
          </PieChart>
        </ResponsiveContainer>
      </div>
      <dl className="chart-risk-legend">
        {values.map((item) => <div key={item.name}>
          <dt><span style={{ background: fills[item.name] }} />{item.name}</dt><dd>{item.value.toLocaleString()}</dd>
        </div>)}
      </dl>
    </div>
  )
}

export function RiskChart({ label, values }: { label: string; values: Record<string, number> }) {
  return <AnalysisPanel title={label}><RiskPie data={values} label={label} /></AnalysisPanel>
}

export function VolumeChart({ data }: { data: AnalyticsData }) {
  const [requestedCurrency, setCurrency] = useState('')
  const currencies = Object.keys(data.volumes)
  const currency = currencies.includes(requestedCurrency) ? requestedCurrency : currencies[0]
  return (
    <section className="data-panel">
        <div className="chart-tool"><h2>Transaction volume over time</h2>
          <label className="workspace-field">Volume currency
            <select value={currency} onChange={(event) => setCurrency(event.target.value)}>
              {currencies.map((item) => <option key={item}>{item}</option>)}
            </select>
          </label>
        </div>
        <Trend data={data.timeline.map((point) => ({ period: point.period, value: Number(point.volumes[currency] ?? 0) }))}
          label={`Transaction volume (${currency})`} color={colors.teal} />
    </section>
  )
}

export function FlaggedTrend({ data }: { data: AnalyticsData }) {
  return <AnalysisPanel title="Suspicious transaction trend">
    <Trend data={data.timeline.map((point) => ({ period: point.period, value: point.flagged }))}
      label="Flagged transactions over time" color={colors.red} />
  </AnalysisPanel>
}

export function DashboardCharts({ data, includeRisk = false }: { data: AnalyticsData; includeRisk?: boolean }) {
  if (!data.count) return <AnalysisPanel title="Chart results"><p className="dataset-muted">No transfers match the selected date range.</p></AnalysisPanel>
  const mapping = (values: Record<string, number>) => Object.entries(values).map(([key, value]) => ({
    name: detectionNames[key] ?? key, value,
  }))
  return (
    <div className="analytics-panels analytics-core">
      <VolumeChart data={data} />
      <FlaggedTrend data={data} />
      <AnalysisPanel title="Transaction types"><Columns data={mapping(data.types)} label="Transactions by type" color={colors.blue} /></AnalysisPanel>
      <AnalysisPanel title="Detection method comparison"><Columns data={mapping(data.methods)} label="Flags by method" color={colors.teal} /></AnalysisPanel>
      <AnalysisPanel title="Top account risk scores">
        <Columns data={data.top_accounts.map((row) => ({ name: row.account, value: row.score }))}
          label="Top account risk scores" color={colors.amber} />
      </AnalysisPanel>
      {includeRisk && <RiskChart label="Risk distribution" values={data.risk} />}
    </div>
  )
}

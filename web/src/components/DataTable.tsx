import { DataGrid, type GridColDef } from '@mui/x-data-grid'
import { useMemo } from 'react'
import type { Row } from '../api/plan'
import { formatQuantity, formatRatio } from '../lib/format'
import { isRatio, useLabels } from '../lib/labels'

// Columns that describe provenance or versions (ui_shell.TECHNICAL_COLUMNS); hidden by default.
export const TECHNICAL_COLUMNS = new Set(['Aggregation_Level', 'Capacity_Version', 'Provenance_Type', 'Factor_Version',
  'Workload_Unit', 'Schema_Version', 'Run_ID', 'Quantity_Unit', 'Coverage_Basis', 'Eligibility_Version',
  'Backlog_Policy', 'Assumption_Version', 'Data_Mode', 'Source_SHA256'])

interface Props {
  rows: Row[]
  columns?: string[]
  /** Custom cell text per column; otherwise ratios as %, numbers grouped, others as text. */
  render?: Record<string, (value: Row[string], row: Row) => string>
  showTechnical?: boolean
  height?: number
  label: string
  /** Column header text; defaults to the metric/field label. */
  header?: (column: string) => string
  /** Minimum widths (px) for columns with long text; others use the default. */
  widths?: Record<string, number>
}

// Long text columns shared by several pages.
const WIDE: Record<string, number> = { Risk_Reason: 420, Product_Name: 170, 'Product Name': 170, Material_Name: 200,
  Affected_Products: 240, Shortage_Weeks: 210, Line_Name: 190, Material: 190, Supplier: 170 }

/** Read-only table with the app's labels and number formats (display copies only). */
export default function DataTable({ rows, columns, render = {}, showTechnical = false, height, label, header, widths }: Props) {
  const { metric, localize } = useLabels()
  const names = useMemo(() => (columns ?? Object.keys(rows[0] ?? {}))
    .filter((c) => showTechnical || !TECHNICAL_COLUMNS.has(c)), [columns, rows, showTechnical])
  const cols: GridColDef[] = useMemo(() => names.map((name) => {
    const numeric = rows.some((r) => typeof r[name] === 'number')
    return {
      field: name, headerName: header ? header(name) : metric(name), minWidth: widths?.[name] ?? WIDE[name] ?? 120, flex: 1,
      type: 'string', align: numeric ? 'right' : 'left', headerAlign: numeric ? 'right' : 'left', sortable: true,
      valueGetter: (_v: unknown, row: Row) => row[name],
      valueFormatter: (value: Row[string], row: Row) => {
        if (render[name]) return render[name](value, row)
        if (value === null || value === undefined) return 'N/A'
        if (typeof value === 'number') return isRatio(name) ? formatRatio(value) : formatQuantity(value)
        if (typeof value === 'boolean') return String(value)
        return localize(value)
      },
      sortComparator: (a: unknown, b: unknown) => (typeof a === 'number' && typeof b === 'number' ? a - b : String(a ?? '').localeCompare(String(b ?? ''))),
    } as GridColDef
  }), [names, rows, render, metric, localize, header, widths])
  const data = useMemo(() => rows.map((r, i) => ({ __id: i, ...r })), [rows])
  return (
    <div style={{ height: height ?? Math.min(56 + 36 * Math.max(rows.length, 1) + 4, 480), width: '100%' }}>
      <DataGrid rows={data} columns={cols} getRowId={(r) => r.__id as number} density="compact" hideFooter={rows.length <= 100}
        disableRowSelectionOnClick aria-label={label} />
    </div>
  )
}

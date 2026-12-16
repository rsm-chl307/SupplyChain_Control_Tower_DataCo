import {
  Box, Chip, Stack, Table, TableBody, TableCell, TableContainer, TableHead, TableRow, ToggleButton, ToggleButtonGroup, Typography,
} from '@mui/material'
import type { MaterialsRange, ScheduleRow, SupplierRow, SupplierStatus } from '../../api/pages'
import { formatQuantity, shortWeek } from '../../lib/format'
import { useLabels } from '../../lib/labels'

const STATUS_COLOR: Record<SupplierStatus, 'error' | 'warning' | 'info' | 'default'> = {
  URGENT: 'error', EXPEDITE: 'warning', ORDER: 'info', NONE: 'default',
}

/** Quantities per material unit, e.g. "4,500 kg · 300 pc" (buyer_views._quantity_text). */
function quantityText(quantities: Record<string, number>): string {
  return Object.entries(quantities).map(([unit, value]) => `${formatQuantity(value)} ${unit}`.trim()).join(' · ') || '—'
}

export function RangeSwitch({ range, onChange }: { range: MaterialsRange; onChange: (span: number) => void }) {
  const { t } = useLabels()
  return (
    <Box>
      <Typography variant="body2" color="text.secondary" id="buy-range">{t('buy.range')}</Typography>
      <ToggleButtonGroup exclusive size="small" value={range.span} aria-labelledby="buy-range"
        onChange={(_e, value) => { if (value !== null) onChange(Number(value)) }}>
        {range.spans.map((span) => <ToggleButton key={span} value={span}>{t(`buy.range.${span}`)}</ToggleButton>)}
      </ToggleButtonGroup>
    </Box>
  )
}

const COLUMNS = ['Status', 'Supplier', 'Materials', 'Lead_Time_Weeks', 'Shortage_By_Plant', 'First_Shortage_Week', 'PO_Count', 'PO_Qty',
  'Next_Release_Week', 'Pull_In_Count', 'Emergency_Count', 'Expedite_Qty', 'Past_Due_Count'] as const
const NUMERIC = new Set(['Lead_Time_Weeks', 'PO_Count', 'Pull_In_Count', 'Emergency_Count', 'Past_Due_Count', 'PO_Qty', 'Expedite_Qty'])

/** Supplier overview (buyer_views.supplier_overview): one row per supplier for the chosen range, most urgent first. */
export function SupplierOverview({ rows }: { rows: SupplierRow[] }) {
  const { t } = useLabels()
  const cell = (row: SupplierRow, column: (typeof COLUMNS)[number]) => {
    switch (column) {
      case 'Status': return <Chip size="small" color={STATUS_COLOR[row.Status]} variant={row.Status === 'NONE' ? 'outlined' : 'filled'}
        label={t(`buy.status.${row.Status}`)} />
      case 'Materials': return row.Materials.join(', ')
      case 'Shortage_By_Plant': {
        const plants = Object.entries(row.Shortage_By_Plant)
        return plants.length === 0 ? '—' : (
          <Stack direction="row" spacing={0.5} useFlexGap sx={{ flexWrap: 'wrap' }}>
            {plants.map(([plant, n]) => <Chip key={plant} size="small" variant="outlined" label={t('buy.plant_weeks', { plant, n })} />)}
          </Stack>)
      }
      case 'PO_Qty': return quantityText(row.PO_Qty)
      case 'Expedite_Qty': return quantityText(row.Expedite_Qty)
      case 'First_Shortage_Week': return row.First_Shortage_Week ?? '—'
      case 'Next_Release_Week': return row.Next_Release_Week ?? '—'
      default: return String(row[column])
    }
  }
  return (
    <>
      <TableContainer>
        <Table size="small" aria-label={t('buy.summary_title')}>
          <TableHead>
            <TableRow>{COLUMNS.map((c) => <TableCell key={c} align={NUMERIC.has(c) ? 'right' : 'left'}
              sx={{ whiteSpace: 'nowrap', fontWeight: 600 }}>{t(`buy.col.${c}`)}</TableCell>)}</TableRow>
          </TableHead>
          <TableBody>
            {rows.map((row) => (
              <TableRow key={row.Supplier} data-testid={`supplier-${row.Supplier}`}>
                {COLUMNS.map((c) => <TableCell key={c} align={NUMERIC.has(c) ? 'right' : 'left'}
                  sx={{ whiteSpace: c === 'Shortage_By_Plant' ? 'normal' : 'nowrap', minWidth: c === 'Shortage_By_Plant' ? 150 : undefined }}>
                  {cell(row, c)}</TableCell>)}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      <Typography variant="body2" color="text.secondary" sx={{ mt: 1 }}>{t('buy.status_help')}</Typography>
    </>
  )
}

/** Supplier · material rows by release week (buyer_views.schedule_table); blank = nothing to release. */
export function OrderSchedule({ rows, weeks }: { rows: ScheduleRow[]; weeks: string[] }) {
  const { t } = useLabels()
  const lines = new Map<string, { supplier: string; material: string; qty: Record<string, number> }>()
  for (const r of rows) {
    const key = `${r.Supplier}|${r.Material_ID}`
    const line = lines.get(key) ?? { supplier: r.Supplier, material: `${r.Material_Name}${r.Unit ? ` (${r.Unit})` : ''}`, qty: {} }
    line.qty[r.Release_Week] = r.Qty
    lines.set(key, line)
  }
  if (lines.size === 0) return <Typography color="text.secondary">{t('buy.schedule_none')}</Typography>
  return (
    <TableContainer>
      <Table size="small" aria-label={t('buy.schedule_title')}>
        <TableHead>
          <TableRow>
            <TableCell sx={{ fontWeight: 600 }}>{t('buy.col.Supplier')}</TableCell>
            <TableCell sx={{ fontWeight: 600 }}>{t('buy.col.Material')}</TableCell>
            {weeks.map((w) => <TableCell key={w} align="right" sx={{ fontWeight: 600 }}>{shortWeek(w)}</TableCell>)}
          </TableRow>
        </TableHead>
        <TableBody>
          {[...lines.entries()].map(([key, line]) => (
            <TableRow key={key}>
              <TableCell sx={{ whiteSpace: 'nowrap' }}>{line.supplier}</TableCell>
              <TableCell sx={{ whiteSpace: 'nowrap' }}>{line.material}</TableCell>
              {weeks.map((w) => <TableCell key={w} align="right">{line.qty[w] === undefined ? '' : formatQuantity(Math.round(line.qty[w]))}</TableCell>)}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </TableContainer>
  )
}

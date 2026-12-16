import type { TFunction } from 'i18next'
import type { ActionGroup } from '../api/pages'
import { causeText } from './riskText'

export const columnsOf = (group: ActionGroup) => Object.keys(group.rows[0] ?? {}).filter((c) => c !== 'Item_ID' && c !== 'Done')

/** One CSV for all groups, UTF-8 with BOM so that Excel opens Chinese text (action_views.export_csv). */
export function exportCsv(groups: ActionGroup[], t: TFunction): string {
  const columns: string[] = ['Group']
  for (const group of groups) for (const c of columnsOf(group)) if (!columns.includes(c)) columns.push(c)
  columns.push('Done')
  const escape = (text: string) => (/[",\n]/.test(text) ? `"${text.replaceAll('"', '""')}"` : text)
  const lines = [columns.map((c) => escape(t(`act.col.${c}`))).join(',')]
  for (const group of groups) {
    for (const row of group.rows) {
      lines.push(columns.map((c) => {
        if (c === 'Group') return escape(t(`act.group.${group.group}`))
        if (c === 'Done') return row.Done ? 'True' : 'False'
        if (!(c in row)) return ''
        return escape(c === 'Cause' ? causeText(row.Cause, t) : String(row[c] ?? ''))
      }).join(','))
    }
  }
  return '﻿' + lines.join('\n') + '\n'
}

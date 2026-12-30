import type { SvgIconComponent } from '@mui/icons-material'
import ChecklistIcon from '@mui/icons-material/Checklist'
import CompareArrowsIcon from '@mui/icons-material/CompareArrows'
import Inventory2Icon from '@mui/icons-material/Inventory2'
import ReportIcon from '@mui/icons-material/Report'
import SpaceDashboardIcon from '@mui/icons-material/SpaceDashboard'
import StorageIcon from '@mui/icons-material/Storage'

// Same page ids and order as dashboard/ui_shell.py PAGES (the Copilot is a panel beside every plan page).
export interface PageDef { id: string; icon: SvgIconComponent; phase: string; subtitleKey: string }

export const PAGES: readonly PageDef[] = [
  { id: 'overview', icon: SpaceDashboardIcon, phase: 'W1', subtitleKey: 'web.overview.subtitle' },
  { id: 'thisweek', icon: ChecklistIcon, phase: 'W2', subtitleKey: 'shell.thisweek.subtitle' },
  { id: 'scenarios', icon: CompareArrowsIcon, phase: 'W1', subtitleKey: 'shell.scenarios.subtitle' },
  { id: 'risks', icon: ReportIcon, phase: 'W2', subtitleKey: 'shell.risks.subtitle' },
  { id: 'materials', icon: Inventory2Icon, phase: 'W2', subtitleKey: 'shell.materials.subtitle' },
  { id: 'data', icon: StorageIcon, phase: 'W3', subtitleKey: 'web.data.subtitle' },
]

export const navKey = (id: string) => `shell.nav.${id}`
export const titleKey = (id: string) => (id === 'overview' ? 'shell.overview.title' : `shell.${id}.title`)

import { ToggleButton, ToggleButtonGroup, Typography } from '@mui/material'
import { useLabels } from '../lib/labels'

export default function ScenarioSwitch({ scenarios, value, onChange }: { scenarios: string[]; value: string; onChange: (v: string) => void }) {
  const { t, scenario } = useLabels()
  return (
    <div>
      <Typography variant="body2" color="text.secondary" id="scenario-switch-label" sx={{ mb: 0.5 }}>{t('shell.scenario.label')}</Typography>
      <ToggleButtonGroup exclusive size="small" value={value} aria-labelledby="scenario-switch-label"
        onChange={(_, v: string | null) => v && onChange(v)} sx={{ flexWrap: 'wrap' }}>
        {scenarios.map((s) => <ToggleButton key={s} value={s} sx={{ px: 2 }}>{scenario(s)}</ToggleButton>)}
      </ToggleButtonGroup>
    </div>
  )
}

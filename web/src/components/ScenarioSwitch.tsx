import { FormControl, InputLabel, MenuItem, Select } from '@mui/material'
import { useLabels } from '../lib/labels'

export default function ScenarioSwitch({ scenarios, value, onChange }: { scenarios: string[]; value: string; onChange: (v: string) => void }) {
  const { t, scenario } = useLabels()
  return (
    <FormControl size="small" sx={{ minWidth: { xs: 220, sm: 230 } }}>
      <InputLabel id="scenario-switch-label">{t('shell.scenario.label')}</InputLabel>
      <Select labelId="scenario-switch-label" label={t('shell.scenario.label')} value={value}
        onChange={(event) => onChange(String(event.target.value))}>
        {scenarios.map((item) => <MenuItem key={item} value={item}>{scenario(item)}</MenuItem>)}
      </Select>
    </FormControl>
  )
}

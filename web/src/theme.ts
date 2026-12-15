import { createTheme, type PaletteMode } from '@mui/material/styles'

// "Graphite" tokens, kept identical to .streamlit/config.toml (SCOPE §9 Q11: keep the brand).
export const TOKENS = {
  light: {
    primary: '#2f5bd3', background: '#f7f8fa', paper: '#ffffff', surface: '#eef0f3',
    text: '#111418', border: '#e3e6eb', red: '#c2362b', green: '#1a7f4b', orange: '#9a5b00',
  },
  dark: {
    primary: '#7f9cf5', background: '#0f1115', paper: '#13161c', surface: '#1b1f27',
    text: '#e8eaee', border: '#2a2f38', red: '#ff7b70', green: '#4fd18b', orange: '#f2b04a',
  },
} as const

export const CHART_COLORS = ['#2f5bd3', '#8a94a6', '#d08a1c', '#c2362b', '#1a7f4b', '#6b5bd2']

export function buildTheme(mode: PaletteMode) {
  const t = TOKENS[mode]
  return createTheme({
    palette: {
      mode,
      primary: { main: t.primary, contrastText: mode === 'dark' ? '#0f1115' : '#ffffff' },
      background: { default: t.background, paper: t.paper },
      text: { primary: t.text },
      divider: t.border,
      error: { main: t.red },
      success: { main: t.green },
      warning: { main: t.orange },
    },
    shape: { borderRadius: 6 },
    typography: {
      fontFamily: "Inter, 'Noto Sans TC', system-ui, sans-serif",
      fontSize: 14,
      h1: { fontSize: '1.85rem', fontWeight: 700 },
      h2: { fontSize: '1.5rem', fontWeight: 600 },
      h3: { fontSize: '1.2rem', fontWeight: 600 },
      h4: { fontSize: '1.05rem', fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 600 },
    },
    components: {
      MuiAppBar: { defaultProps: { elevation: 0, color: 'inherit' } },
      MuiPaper: { defaultProps: { variant: 'outlined' } },
      MuiTab: { styleOverrides: { root: { minHeight: 56 } } },
    },
  })
}

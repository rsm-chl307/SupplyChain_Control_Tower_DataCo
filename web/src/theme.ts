import { createTheme, type PaletteMode } from '@mui/material/styles'

// Shared application tokens. The landing page has its own scoped presentation styles.
export const TOKENS = {
  light: {
    primary: '#4055a9', background: '#f3f5f8', sidebar: '#e9edf3', paper: '#ffffff', surface: '#f8f9fc',
    text: '#202a3b', secondary: '#546176', border: '#d5dce6', red: '#b93832', green: '#17724f', orange: '#965900',
  },
  dark: {
    primary: '#a5b4fc', background: '#0b0d10', sidebar: '#101318', paper: '#171b22', surface: '#1d232c',
    text: '#f1f5f9', secondary: '#a5b2c3', border: '#2b333f', red: '#f87171', green: '#34d399', orange: '#fbbf24',
  },
} as const

export function buildTheme(mode: PaletteMode) {
  const t = TOKENS[mode]
  return createTheme({
    palette: {
      mode,
      primary: { main: t.primary, contrastText: mode === 'dark' ? '#111523' : '#ffffff' },
      background: { default: t.background, paper: t.paper },
      text: { primary: t.text, secondary: t.secondary },
      divider: t.border,
      error: { main: t.red },
      success: { main: t.green },
      warning: { main: t.orange },
    },
    shape: { borderRadius: 8 },
    typography: {
      fontFamily: "Inter, 'Noto Sans TC', system-ui, sans-serif",
      fontSize: 14,
      h1: { fontSize: '1.65rem', fontWeight: 700 },
      h2: { fontSize: '1.18rem', fontWeight: 600 },
      h3: { fontSize: '1.2rem', fontWeight: 600 },
      h4: { fontSize: '1rem', fontWeight: 600 },
      button: { textTransform: 'none', fontWeight: 600 },
    },
    components: {
      MuiAppBar: { defaultProps: { elevation: 0, color: 'inherit' } },
      MuiPaper: { defaultProps: { variant: 'outlined' }, styleOverrides: { root: { backgroundImage: 'none' } } },
      MuiButton: { styleOverrides: { contained: { boxShadow: 'none', '&:hover': { boxShadow: 'none' } } } },
      MuiTab: { styleOverrides: { root: { minHeight: 44 } } },
    },
  })
}

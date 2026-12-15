import { Alert, AlertTitle, Button } from '@mui/material'
import { Component, type ReactNode } from 'react'
import { withTranslation, type WithTranslation } from 'react-i18next'

interface State { failed: boolean }

/** Shows a short message instead of a blank page; details go to the console only. */
class ErrorBoundaryBase extends Component<WithTranslation & { children: ReactNode }, State> {
  state: State = { failed: false }
  static getDerivedStateFromError(): State { return { failed: true } }
  componentDidCatch(error: unknown) { console.error(error) }
  render() {
    const { t, children } = this.props
    if (!this.state.failed) return children
    return (
      <Alert severity="error" action={<Button color="inherit" onClick={() => window.location.reload()}>{t('web.error.reload')}</Button>}>
        <AlertTitle>{t('web.error.title')}</AlertTitle>
        {t('web.error.body')}
      </Alert>
    )
  }
}

export const ErrorBoundary = withTranslation()(ErrorBoundaryBase)

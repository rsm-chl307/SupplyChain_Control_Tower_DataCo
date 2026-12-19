import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded'
import CloseRoundedIcon from '@mui/icons-material/CloseRounded'
import CompareArrowsRoundedIcon from '@mui/icons-material/CompareArrowsRounded'
import HubOutlinedIcon from '@mui/icons-material/HubOutlined'
import InsightsOutlinedIcon from '@mui/icons-material/InsightsOutlined'
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined'
import MenuRoundedIcon from '@mui/icons-material/MenuRounded'
import QueryStatsOutlinedIcon from '@mui/icons-material/QueryStatsOutlined'
import SearchRoundedIcon from '@mui/icons-material/SearchRounded'
import { useEffect, useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { demoSnapshot } from '../components/portal/demoSnapshot'
import { setLocale } from '../i18n'
import './landing.css'

const capabilities = [
  { id: 'capacity', icon: HubOutlinedIcon },
  { id: 'inventory', icon: Inventory2OutlinedIcon },
  { id: 'service', icon: QueryStatsOutlinedIcon },
  { id: 'scenarios', icon: CompareArrowsRoundedIcon },
  { id: 'rootcause', icon: SearchRoundedIcon },
  { id: 'insights', icon: InsightsOutlinedIcon },
] as const

const steps = ['connect', 'identify', 'evaluate', 'decide'] as const
const tech = ['Python', 'FastAPI', 'React', 'TypeScript', 'Vite', 'Docker', 'Cloud Run', 'Cloudflare Pages']

function Brand() {
  return <span className="landing-brand"><span className="landing-brand-mark" aria-hidden="true"><span /></span><span>Supply Chain <strong>Control Tower</strong></span></span>
}

/** Product introduction only. The preview uses verified synthetic fixture values, without calling an API. */
export default function PortalPage() {
  const { t, i18n } = useTranslation()
  const [menuOpen, setMenuOpen] = useState(false)
  useEffect(() => {
    if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
    const sections = document.querySelectorAll<HTMLElement>('.landing-reveal')
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) if (entry.isIntersecting) {
        entry.target.classList.remove('is-pending')
        observer.unobserve(entry.target)
      }
    }, { threshold: 0.08 })
    sections.forEach((section) => { section.classList.add('is-pending'); observer.observe(section) })
    return () => { observer.disconnect(); sections.forEach((section) => section.classList.remove('is-pending')) }
  }, [])
  const closeMenu = () => setMenuOpen(false)
  const nav = [
    { id: 'overview', label: t('web.landing.nav.overview') },
    { id: 'capabilities', label: t('web.landing.nav.capabilities') },
    { id: 'architecture', label: t('web.landing.nav.architecture') },
    { id: 'about', label: t('web.landing.nav.about') },
  ]
  const fulfillment = `${(demoSnapshot.baseline.fulfillment * 100).toFixed(1)}%`

  return <div className="landing">
    <a className="landing-skip" href="#landing-content">{t('web.landing.skip')}</a>
    <header className="landing-header">
      <div className="landing-header-inner">
        <a href="#overview" className="landing-brand-link" onClick={closeMenu} aria-label="Supply Chain Control Tower"><Brand /></a>
        <nav id="landing-nav" className={`landing-nav${menuOpen ? ' is-open' : ''}`} aria-label={t('web.landing.nav.label')}>
          {nav.map((item) => <a key={item.id} href={`#${item.id}`} onClick={closeMenu}>{item.label}</a>)}
          <Link className="landing-mobile-cta" to="/overview" onClick={closeMenu}>{t('web.landing.launch')} <ArrowForwardRoundedIcon fontSize="small" /></Link>
        </nav>
        <div className="landing-header-actions">
          <button className="landing-language" type="button" onClick={() => setLocale(i18n.language === 'en' ? 'zh-TW' : 'en')}
            aria-label={t('web.landing.language')} title={t('web.landing.language')}>
            {i18n.language === 'en' ? '繁中' : 'EN'}
          </button>
          <Link className="landing-button landing-button-small landing-desktop-cta" to="/overview">
            {t('web.landing.launch')} <ArrowForwardRoundedIcon fontSize="small" />
          </Link>
          <button className="landing-menu-button" type="button" aria-label={menuOpen ? t('web.landing.menu.close') : t('web.landing.menu.open')}
            aria-controls="landing-nav" aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
            {menuOpen ? <CloseRoundedIcon /> : <MenuRoundedIcon />}
          </button>
        </div>
      </div>
    </header>

    <div id="landing-content">
      <section className="landing-hero landing-container" id="overview" aria-labelledby="landing-title">
        <div className="landing-hero-copy">
          <span className="landing-eyebrow"><span className="landing-eyebrow-line" /> {t('web.landing.eyebrow')}</span>
          <h1 id="landing-title">{t('web.landing.headline')}</h1>
          <p>{t('web.landing.intro')}</p>
          <div className="landing-actions">
            <Link className="landing-button landing-button-primary" to="/overview">{t('web.landing.explore')} <ArrowForwardRoundedIcon fontSize="small" /></Link>
            <a className="landing-button landing-button-secondary" href="#capabilities">{t('web.landing.explore_capabilities')}</a>
          </div>
        </div>
        <div className="landing-hero-meta" aria-hidden="true"><span>01 / 04</span><span>DEMAND · CAPACITY · INVENTORY · SERVICE</span></div>
      </section>

      <section className="landing-preview-section" aria-labelledby="landing-preview-title">
        <div className="landing-container">
          <div className="landing-section-heading landing-preview-heading">
            <div><span className="landing-kicker">01 / {t('web.landing.preview.kicker')}</span><h2 id="landing-preview-title">{t('web.landing.preview.title')}</h2></div>
            <p>{t('web.landing.preview.description')}</p>
          </div>
          <div className="landing-preview" role="img" aria-label={t('web.landing.preview.a11y', { risk: demoSnapshot.baseline.atRisk, fulfillment })}>
            <div className="landing-preview-toolbar"><div className="landing-preview-dots" aria-hidden="true"><i /><i /><i /></div><span>CONTROL TOWER / {t('web.landing.preview.overview')}</span><span className="landing-preview-synthetic">{t('web.landing.synthetic')}</span></div>
            <div className="landing-preview-body">
              <div className="landing-preview-rail" aria-hidden="true"><span className="is-current" /><span /><span /><span /></div>
              <div className="landing-preview-content">
                <div className="landing-preview-topline"><div><small>{t('web.landing.preview.baseline')}</small><h3>{t('web.landing.preview.overview')}</h3></div><span className="landing-preview-status"><i />{t('web.landing.preview.attention')}</span></div>
                <div className="landing-preview-metrics">
                  <div><small>{t('web.landing.preview.at_risk')}</small><strong>{demoSnapshot.baseline.atRisk.toString().padStart(2, '0')}</strong><span>{t('web.landing.preview.products')}</span></div>
                  <div><small>{t('web.landing.preview.fulfillment')}</small><strong>{fulfillment}</strong><span>{t('web.landing.preview.baseline')}</span></div>
                  <div><small>{t('web.landing.preview.capacity')}</small><strong>{demoSnapshot.baseline.bottleneckWeeks}<em>/{demoSnapshot.baseline.horizonWeeks}</em></strong><span>{t('web.landing.preview.weeks')}</span></div>
                </div>
                <div className="landing-preview-lower">
                  <div className="landing-preview-chart"><div className="landing-preview-panel-heading"><span>{t('web.landing.preview.capacity_by_week')}</span><span>P1 / 16 {t('web.landing.preview.weeks')}</span></div><div className="landing-preview-bars" aria-hidden="true">{demoSnapshot.constraint.weeklyUtilization.map((height, index) => <i key={index} style={{ height: `${height}%` }} />)}</div><div className="landing-preview-axis"><span>W01</span><span>W08</span><span>W16</span></div></div>
                  <div className="landing-preview-insight"><span className="landing-preview-panel-heading">{t('web.landing.preview.signal')}</span><div className="landing-preview-insight-line"><span className="landing-preview-insight-dot" /><div><strong>{t('web.landing.preview.constraint')}</strong><small>{demoSnapshot.constraint.plant} · {t('web.landing.preview.capacity')}</small></div></div><div className="landing-preview-insight-line"><span className="landing-preview-insight-dot is-violet" /><div><strong>{t('web.landing.preview.compare')}</strong><small>{t('web.landing.preview.baseline')} → {t('web.landing.preview.changed')}</small></div></div></div>
                </div>
              </div>
            </div>
          </div>
          <div className="landing-preview-caption"><span>{t('web.landing.synthetic_note')}</span><Link to="/overview">{t('web.landing.preview.open_actual')} <ArrowForwardRoundedIcon fontSize="small" /></Link></div>
        </div>
      </section>

      <section className="landing-section landing-container landing-reveal" id="capabilities" aria-labelledby="landing-capabilities-title">
        <div className="landing-section-heading"><div><span className="landing-kicker">02 / {t('web.landing.nav.capabilities')}</span><h2 id="landing-capabilities-title">{t('web.landing.capabilities.title')}</h2></div><p>{t('web.landing.capabilities.intro')}</p></div>
        <div className="landing-capabilities">{capabilities.map(({ id, icon: Icon }, index) => <div className="landing-capability" key={id}><div className="landing-capability-top"><span>{String(index + 1).padStart(2, '0')}</span><Icon fontSize="small" aria-hidden="true" /></div><h3>{t(`web.landing.capability.${id}.title`)}</h3><p>{t(`web.landing.capability.${id}.description`)}</p></div>)}</div>
      </section>

      <section className="landing-section landing-workflow landing-reveal" aria-labelledby="landing-workflow-title"><div className="landing-container"><div className="landing-section-heading"><div><span className="landing-kicker">03 / {t('web.landing.workflow.kicker')}</span><h2 id="landing-workflow-title">{t('web.landing.workflow.title')}</h2></div><p>{t('web.landing.workflow.intro')}</p></div><div className="landing-steps">{steps.map((id, index) => <div className="landing-step" key={id}><span>{String(index + 1).padStart(2, '0')}</span><h3>{t(`web.landing.step.${id}.title`)}</h3><p>{t(`web.landing.step.${id}.description`)}</p></div>)}</div></div></section>

      <section className="landing-section landing-container landing-reveal" id="architecture" aria-labelledby="landing-architecture-title"><div className="landing-section-heading"><div><span className="landing-kicker">04 / {t('web.landing.nav.architecture')}</span><h2 id="landing-architecture-title">{t('web.landing.architecture.title')}</h2></div><p>{t('web.landing.architecture.intro')}</p></div><div className="landing-architecture"><div className="landing-architecture-flow"><span>{t('web.landing.architecture.inputs')}</span><i aria-hidden="true" /><span>{t('web.landing.architecture.engine')}</span><i aria-hidden="true" /><span>{t('web.landing.architecture.api')}</span><i aria-hidden="true" /><span>{t('web.landing.architecture.interface')}</span></div><div className="landing-tech">{tech.map((item) => <span key={item}>{item}</span>)}</div></div></section>

      <section className="landing-about landing-reveal" id="about" aria-labelledby="landing-about-title"><div className="landing-container landing-about-inner"><div><span className="landing-kicker">{t('web.landing.nav.about')}</span><h2 id="landing-about-title">{t('web.landing.about.title')}</h2></div><p>{t('web.landing.about.description')}</p></div></section>

      <section className="landing-final landing-container landing-reveal" aria-labelledby="landing-final-title"><span className="landing-kicker">{t('web.landing.final.kicker')}</span><h2 id="landing-final-title">{t('web.landing.final.title')}</h2><p>{t('web.landing.final.description')}</p><Link className="landing-button landing-button-primary" to="/overview">{t('web.landing.launch')} <ArrowForwardRoundedIcon fontSize="small" /></Link></section>
    </div>

    <footer className="landing-footer"><div className="landing-container landing-footer-inner"><div><Brand /><p>{t('web.landing.footer.description')}</p></div><nav aria-label={t('web.landing.footer.nav')}>{nav.map((item) => <a key={item.id} href={`#${item.id}`}>{item.label}</a>)}</nav></div></footer>
  </div>
}

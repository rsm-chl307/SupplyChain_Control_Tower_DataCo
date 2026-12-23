import ArrowForwardRoundedIcon from '@mui/icons-material/ArrowForwardRounded'
import CloseRoundedIcon from '@mui/icons-material/CloseRounded'
import FactCheckOutlinedIcon from '@mui/icons-material/FactCheckOutlined'
import Inventory2OutlinedIcon from '@mui/icons-material/Inventory2Outlined'
import MenuRoundedIcon from '@mui/icons-material/MenuRounded'
import SpaceDashboardOutlinedIcon from '@mui/icons-material/SpaceDashboardOutlined'
import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { setLocale } from '../i18n'
import './landing.css'

const copyrightYear = new Date().getFullYear()

const products = [
  { id: 'tower', number: '01', icon: SpaceDashboardOutlinedIcon, to: '/overview', capabilities: 7 },
  { id: 'specguard', number: '02', icon: FactCheckOutlinedIcon, to: '/specguard', capabilities: 6 },
  { id: 'materials', number: '03', icon: Inventory2OutlinedIcon, to: null, capabilities: 7 },
] as const

const focus = [
  { id: 'tower', number: '01' },
  { id: 'specguard', number: '02' },
  { id: 'materials', number: '03' },
] as const

function Brand() {
  return <span className="portal-brand">
    <span className="portal-brand-mark" aria-hidden="true"><span /></span>
    <span>Operations <strong>Intelligence</strong></span>
  </span>
}

/** Product portfolio only. The Control Tower keeps its existing route and API workflow. */
export default function PortalPage() {
  const { t, i18n } = useTranslation()
  const [menuOpen, setMenuOpen] = useState(false)
  const closeMenu = () => setMenuOpen(false)
  const navigation = [
    { id: 'products', label: t('web.portal.nav.products') },
    { id: 'capabilities', label: t('web.portal.nav.capabilities') },
    { id: 'about', label: t('web.portal.nav.about') },
  ]

  return <div className="portal">
    <a className="portal-skip" href="#portal-content">{t('web.landing.skip')}</a>
    <header className="portal-header">
      <div className="portal-container portal-header-inner">
        <a className="portal-brand-link" href="#top" onClick={closeMenu} aria-label="Operations Intelligence"><Brand /></a>
        <nav id="portal-navigation" className={`portal-nav${menuOpen ? ' is-open' : ''}`}
          aria-label={t('web.portal.nav.label')}>
          {navigation.map((item) => <a key={item.id} href={`#${item.id}`} onClick={closeMenu}>{item.label}</a>)}
        </nav>
        <div className="portal-header-actions">
          <button className="portal-language" type="button" onClick={() => setLocale(i18n.language === 'en' ? 'zh-TW' : 'en')}
            aria-label={t('web.landing.language')} title={t('web.landing.language')}>
            {i18n.language === 'en' ? '繁中' : 'EN'}
          </button>
          <button className="portal-menu-button" type="button"
            aria-label={t(menuOpen ? 'web.landing.menu.close' : 'web.landing.menu.open')}
            aria-controls="portal-navigation" aria-expanded={menuOpen} onClick={() => setMenuOpen((open) => !open)}>
            {menuOpen ? <CloseRoundedIcon /> : <MenuRoundedIcon />}
          </button>
        </div>
      </div>
    </header>

    <div id="portal-content">
      <section id="top" className="portal-hero portal-container" aria-labelledby="portal-title">
        <div className="portal-eyebrow">{t('web.portal.eyebrow')}</div>
        <h1 id="portal-title">Operations Intelligence</h1>
        <p className="portal-subtitle">Supply Chain Decision Intelligence Platform</p>
        <p className="portal-intro">{t('web.portal.platform_intro')}</p>
        <div className="portal-value-list" aria-label={t('web.portal.value.label')}>
          <span>{t('web.portal.value.visibility')}</span>
          <span>{t('web.portal.value.compliance')}</span>
          <span>{t('web.portal.value.risk')}</span>
        </div>
        <a className="portal-button portal-button-primary" href="#products">{t('web.portal.view_products')} <ArrowForwardRoundedIcon fontSize="small" /></a>
      </section>

      <section id="products" className="portal-section portal-container" aria-labelledby="portal-products-title">
        <div className="portal-section-heading">
          <div><span className="portal-kicker">01 / {t('web.portal.nav.products')}</span><h2 id="portal-products-title">{t('web.portal.products.title')}</h2></div>
          <p>{t('web.portal.products.intro')}</p>
        </div>
        <div className="portal-products">
          {products.map(({ id, number, icon: Icon, to, capabilities }) => {
            const available = to !== null
            const content = <>
              <div className="portal-card-top">
                <span className="portal-card-number">{number} / 03</span>
                <Icon className="portal-card-icon" aria-hidden="true" />
              </div>
              <span className={`portal-status${available ? ' is-available' : ''}`}>
                <span className="portal-status-dot" aria-hidden="true" />
                {t(available ? 'web.portal.status.product_available' : 'web.portal.status.development')}
              </span>
              <h3>{t(`web.portal.product.${id}.name`)}</h3>
              <p className="portal-card-zh">{t(`web.portal.product.${id}.zh`)}</p>
              <p className="portal-card-description">{t(`web.portal.product.${id}.description`)}</p>
              <div className="portal-card-capabilities">
                <h4>{t(available ? 'web.portal.capabilities.current' : 'web.portal.capabilities.planned')}</h4>
                <ul>{Array.from({ length: capabilities }, (_, index) =>
                  <li key={index}>{t(`web.portal.product.${id}.capability.${index + 1}`)}</li>)}</ul>
              </div>
              {available
                ? <span className="portal-card-action portal-card-action-primary">{t('web.portal.action.enter')} <ArrowForwardRoundedIcon fontSize="small" /></span>
                : <button className="portal-card-action portal-card-action-disabled" type="button" disabled>{t('web.portal.action.development')}</button>}
            </>
            return to
              ? <Link key={id} className="portal-card portal-card-available" to={to} aria-label={`${t(`web.portal.product.${id}.name`)} — ${t('web.portal.action.enter')}`}>{content}</Link>
              : <article key={id} className="portal-card portal-card-development">{content}</article>
          })}
        </div>
      </section>

      <section id="capabilities" className="portal-section portal-section-muted" aria-labelledby="portal-capabilities-title">
        <div className="portal-container">
          <div className="portal-section-heading">
            <div><span className="portal-kicker">02 / {t('web.portal.nav.capabilities')}</span><h2 id="portal-capabilities-title">{t('web.portal.capabilities.title')}</h2></div>
            <p>{t('web.portal.capabilities.intro')}</p>
          </div>
          <div className="portal-focus-table" role="table" aria-label={t('web.portal.capabilities.title')}>
            <div className="portal-focus-header" role="row">
              <span role="columnheader">{t('web.portal.table.product')}</span>
              <span role="columnheader">{t('web.portal.table.focus')}</span>
              <span role="columnheader">{t('web.portal.table.capability')}</span>
            </div>
            {focus.map(({ id, number }) => <div className="portal-focus-row" role="row" key={id}>
              <span role="cell"><span className="portal-focus-number">{number}</span> {t(`web.portal.product.${id}.name`)}</span>
              <span role="cell">{t(`web.portal.product.${id}.focus`)}</span>
              <span role="cell">{t(`web.portal.product.${id}.key`)}</span>
            </div>)}
          </div>
        </div>
      </section>

      <section id="about" className="portal-about portal-container" aria-labelledby="portal-about-title">
        <span className="portal-kicker">03 / {t('web.portal.nav.about')}</span>
        <h2 id="portal-about-title">{t('web.portal.about.title')}</h2>
        <p>{t('web.portal.about.description')}</p>
      </section>
    </div>

    <footer className="portal-footer"><div className="portal-container portal-footer-inner">
      <div><Brand /><p>Supply Chain Decision Intelligence Platform</p></div>
      <div className="portal-footer-details"><span>{t('web.portal.footer.portfolio')}</span><span>{t('web.portal.footer.status')}</span><span>© {copyrightYear} Operations Intelligence</span></div>
    </div></footer>
  </div>
}

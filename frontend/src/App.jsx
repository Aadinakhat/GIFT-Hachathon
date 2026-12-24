import { useEffect, useState } from 'react'
import Header from './components/Header.jsx'
import Hero from './components/Hero.jsx'
import UploadSection from './components/UploadSection.jsx'
import OverviewSection from './components/OverviewSection.jsx'
import RiskAccountsSection from './components/RiskAccountsSection.jsx'
import NetworkSection from './components/NetworkSection.jsx'
import DataQualitySection from './components/DataQualitySection.jsx'

export default function App() {
  const [apiStatus, setApiStatus] = useState('checking')
  const [data, setData] = useState(null)
  const [fileName, setFileName] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [selectedAccountId, setSelectedAccountId] = useState(null)

  useEffect(() => {
    // Prevent browsers from restoring scroll or jumping to stale #network hashes on load/refresh.
    if ('scrollRestoration' in window.history) {
      window.history.scrollRestoration = 'manual'
    }
    if (window.location.hash) {
      window.history.replaceState(
        null,
        '',
        window.location.pathname + window.location.search,
      )
    }
    window.scrollTo({ top: 0, left: 0, behavior: 'auto' })
  }, [])

  useEffect(() => {
    let active = true
    fetch('/api/')
      .then((res) => {
        if (active) setApiStatus(res.ok ? 'online' : 'offline')
      })
      .catch(() => {
        if (active) setApiStatus('offline')
      })
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    const elements = document.querySelectorAll('.reveal')
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      elements.forEach((el) => el.classList.add('reveal-visible'))
      return
    }
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add('reveal-visible')
            observer.unobserve(entry.target)
          }
        })
      },
      { threshold: 0.02, rootMargin: '0px 0px 80px 0px' },
    )
    elements.forEach((el) => observer.observe(el))
    return () => observer.disconnect()
  }, [data])

  function scrollToSection(id) {
    if (id === 'hero') {
      window.scrollTo({ top: 0, behavior: 'smooth' })
      return
    }
    document.getElementById(id)?.scrollIntoView({ behavior: 'smooth' })
  }

  async function analyzeFile(file) {
    // Always clear previous results when starting a new upload.
    setData(null)
    setFileName('')
    setSelectedAccountId(null)
    setError('')
    setLoading(true)

    try {
      const formData = new FormData()
      formData.append('file', file)
      const response = await fetch('/api/analyze', {
        method: 'POST',
        body: formData,
      })
      const payload = await response.json().catch(() => ({}))
      if (!response.ok) {
        const message =
          typeof payload.detail === 'string'
            ? payload.detail
            : 'Analysis failed. Make sure the FastAPI backend is running.'
        throw new Error(message)
      }
      setData(payload)
      setFileName(file.name)
      setApiStatus('online')
      setTimeout(() => {
        document.getElementById('overview')?.scrollIntoView({ behavior: 'smooth' })
      }, 120)
    } catch (err) {
      setData(null)
      setFileName('')
      setSelectedAccountId(null)
      setError(
        err instanceof Error
          ? err.message
          : 'Could not reach the backend API.',
      )
    } finally {
      setLoading(false)
    }
  }

  async function handleTrySample() {
    setData(null)
    setFileName('')
    setSelectedAccountId(null)
    setError('')
    setLoading(true)
    try {
      const res = await fetch('/sample_transactions.csv')
      if (!res.ok) {
        throw new Error('Could not load sample_transactions.csv from frontend/public.')
      }
      const blob = await res.blob()
      const sampleFile = new File([blob], 'sample_transactions.csv', {
        type: 'text/csv',
      })
      await analyzeFile(sampleFile)
    } catch (err) {
      setLoading(false)
      setError(err instanceof Error ? err.message : 'Sample data load failed.')
    }
  }

  function handleClear() {
    setData(null)
    setFileName('')
    setError('')
    setSelectedAccountId(null)
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  function handleInspectAlert(alert) {
    const firstAccount = alert?.involved_accounts?.[0]
    if (firstAccount) {
      setSelectedAccountId(firstAccount)
    }
  }

  const hasData = Boolean(data)

  return (
    <div className="app-shell">
      <Header
        apiStatus={apiStatus}
        hasData={hasData}
        onNavigate={scrollToSection}
      />
      <main>
        <Hero
          hasData={hasData}
          onStart={() => scrollToSection('upload')}
          onInspectNetwork={() => scrollToSection('network')}
        />
        <UploadSection
          loading={loading}
          error={error}
          fileName={fileName}
          hasResult={hasData}
          onFileSelected={analyzeFile}
          onTrySample={handleTrySample}
          onClear={handleClear}
        />

        {hasData && (
          <>
            <OverviewSection data={data} onInspectAlert={handleInspectAlert} />
            <RiskAccountsSection
              data={data}
              selectedAccountId={selectedAccountId}
              onSelectAccount={setSelectedAccountId}
            />
            <NetworkSection data={data} />
            <DataQualitySection data={data} />
          </>
        )}
      </main>
      <footer className="site-footer">
        <div className="footer-inner">
          <span className="footer-brand">AML SENTINEL</span>
          <p className="footer-note">
            Prototype using synthetic data. Alerts require human review.
          </p>
        </div>
      </footer>
    </div>
  )
}

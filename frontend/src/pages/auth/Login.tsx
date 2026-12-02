import { useState, type FormEvent } from 'react'
import { useTranslation } from 'react-i18next'
import { Link, useNavigate } from 'react-router-dom'
import { LanguageSwitch, Logo } from '../../components/Layout'
import { Alert, Button, Field, Input } from '../../components/ui'
import { homeFor, useAuth } from '../../lib/auth'

const DEMO = [
  ['Consumer', 'consumer1@demo.harvestcircle.in'],
  ['Farmer', 'farmer1@demo.harvestcircle.in'],
  ['Farmer 2', 'farmer2@demo.harvestcircle.in'],
  ['Delivery agent', 'agent1@demo.harvestcircle.in'],
  ['Admin', 'admin@demo.harvestcircle.in'],
]

export default function Login() {
  const { t } = useTranslation()
  const { login } = useAuth()
  const nav = useNavigate()
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [err, setErr] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setErr(null)
    try {
      const u = await login(identifier.trim(), password)
      nav(homeFor(u.role))
    } catch (e) {
      setErr((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <AuthShell>
      <h1 className="text-2xl font-bold">{t('login')}</h1>
      <form onSubmit={submit} className="mt-6 space-y-4">
        <Field label={t('identifier')}><Input autoComplete="username" required value={identifier} onChange={(e) => setIdentifier(e.target.value)} /></Field>
        <Field label={t('password')}><Input type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} /></Field>
        {err && <Alert tone="error">{err}</Alert>}
        <Button className="w-full" size="lg" loading={busy}>{t('login')}</Button>
      </form>
      <p className="mt-4 text-sm text-gray-600">
        {t('noAccount')}{' '}
        <Link className="font-semibold text-leaf-700" to="/register/consumer">{t('consumer')}</Link> ·{' '}
        <Link className="font-semibold text-leaf-700" to="/register/farmer">{t('farmer')}</Link> ·{' '}
        <Link className="font-semibold text-leaf-700" to="/register/agent">{t('agent')}</Link>
      </p>
      <div className="mt-6 rounded-xl bg-turmeric-50 p-3 text-xs text-turmeric-700">
        <div className="mb-2 font-semibold">{t('demoAccounts')}</div>
        <div className="flex flex-wrap gap-2">
          {DEMO.map(([label, email]) => (
            <button key={email} type="button" onClick={() => { setIdentifier(email); setPassword('Demo@1234') }}
              className="rounded-lg bg-white px-2 py-1 font-medium ring-1 ring-turmeric-100 hover:bg-turmeric-100">{label}</button>
          ))}
        </div>
      </div>
    </AuthShell>
  )
}

export function AuthShell({ children, wide }: { children: React.ReactNode; wide?: boolean }) {
  return (
    <div className="min-h-screen bg-gradient-to-b from-leaf-50 to-soil-50 px-4 py-6">
      <div className="mx-auto flex max-w-5xl items-center justify-between"><Logo /><LanguageSwitch /></div>
      <div className={`mx-auto mt-8 rounded-3xl bg-white p-6 shadow-xl ring-1 ring-black/5 sm:p-8 ${wide ? 'max-w-2xl' : 'max-w-md'}`}>{children}</div>
    </div>
  )
}

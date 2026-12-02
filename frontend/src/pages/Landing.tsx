import { ArrowRight, Bike, ClipboardList, LineChart, QrCode, ShieldCheck, ShoppingBasket, Sprout, UsersRound } from 'lucide-react'
import { useTranslation } from 'react-i18next'
import { Link } from 'react-router-dom'
import { LanguageSwitch, Logo } from '../components/Layout'
import { LinkButton } from '../components/ui'

export default function Landing() {
  const { t } = useTranslation()
  const roles = [
    { role: 'consumer', title: t('forBuyers'), text: t('buyerPitch'), icon: ShoppingBasket, cta: t('consumer') },
    { role: 'farmer', title: t('forFarmers'), text: t('farmerPitch'), icon: Sprout, cta: t('farmer') },
    { role: 'agent', title: t('forAgents'), text: t('agentPitch'), icon: Bike, cta: t('agent') },
  ]
  const steps = [t('step1'), t('step2'), t('step3'), t('step4'), t('step5')]
  return (
    <div className="min-h-screen bg-gradient-to-b from-leaf-50 via-soil-50 to-soil-50">
      <header className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
        <Logo />
        <div className="flex items-center gap-3">
          <LanguageSwitch />
          <LinkButton to="/login" variant="secondary">{t('login')}</LinkButton>
        </div>
      </header>

      <section className="mx-auto grid max-w-6xl items-center gap-10 px-4 pb-12 pt-6 sm:px-6 lg:grid-cols-2 lg:pt-14">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full bg-turmeric-100 px-3 py-1 text-xs font-semibold text-turmeric-700">
            <Sprout className="h-3.5 w-3.5" /> Demand-first farm marketplace · Tamil Nadu pilot
          </span>
          <h1 className="mt-4 text-4xl font-extrabold leading-tight tracking-tight text-leaf-900 sm:text-5xl">{t('heroTitle')}</h1>
          <p className="mt-4 text-lg text-gray-700">{t('heroText')}</p>
          <div className="mt-7 flex flex-wrap gap-3">
            <LinkButton to="/register/consumer" variant="primary" className="px-6 py-3 text-base">{t('newRequest')} <ArrowRight className="h-4 w-4" /></LinkButton>
            <LinkButton to="/register/farmer" variant="accent" className="px-6 py-3 text-base">{t('forFarmers')}</LinkButton>
          </div>
        </div>
        <div className="relative">
          <div className="rounded-3xl bg-white p-5 shadow-xl ring-1 ring-black/5">
            <div className="text-xs font-semibold uppercase tracking-wide text-gray-500">Example request</div>
            <div className="mt-1 text-lg font-bold">5 kg tomatoes · tomorrow before 6 PM</div>
            <div className="mt-4 space-y-3">
              {[['Farmer A · 4.2 km', '₹28/kg', '5 kg', 'Today 5 PM'], ['Farmer B · 7.9 km', '₹25/kg', '3 kg', 'Tomorrow 10 AM']].map(([f, p, q, w], i) => (
                <div key={f} className="flex items-center justify-between rounded-xl bg-soil-50 p-3 text-sm">
                  <div><div className="font-semibold">{f}</div><div className="text-gray-500">{q} · ready {w}</div></div>
                  <div className="text-right"><div className="font-bold text-leaf-700">{p}</div><div className="text-xs text-gray-500">rank #{i + 1}</div></div>
                </div>
              ))}
            </div>
            <p className="mt-3 text-xs text-gray-500">Illustration only. Real offers come from registered farmers near you.</p>
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 pb-12 sm:px-6">
        <h2 className="mb-4 text-xl font-bold text-gray-900">{t('startAs')}</h2>
        <div className="grid gap-4 md:grid-cols-3">
          {roles.map((r) => (
            <div key={r.role} className="flex flex-col rounded-2xl bg-white p-5 shadow-sm ring-1 ring-black/5">
              <r.icon className="h-8 w-8 text-leaf-600" />
              <h3 className="mt-3 text-lg font-semibold">{r.title}</h3>
              <p className="mt-1 flex-1 text-sm text-gray-600">{r.text}</p>
              <div className="mt-4 flex gap-2">
                <LinkButton to={`/register/${r.role}`}>{t('register')}</LinkButton>
                <LinkButton to="/login" variant="ghost">{t('login')}</LinkButton>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="bg-white py-12">
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <h2 className="mb-6 text-xl font-bold">{t('howItWorks')}</h2>
          <ol className="grid gap-4 sm:grid-cols-5">
            {steps.map((s, i) => (
              <li key={s} className="rounded-2xl bg-leaf-50 p-4">
                <div className="flex h-8 w-8 items-center justify-center rounded-full bg-leaf-600 text-sm font-bold text-white">{i + 1}</div>
                <p className="mt-2 text-sm font-medium text-leaf-900">{s}</p>
              </li>
            ))}
          </ol>
          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { icon: ClipboardList, h: 'Demand first', p: 'Buyers post needs; farmers answer with real stock. No invented availability.' },
              { icon: UsersRound, h: 'Neighbourhood group buys', p: 'Households pool demand so small farmers can sell bigger lots — with each buyer’s own price limit.' },
              { icon: LineChart, h: 'Market price insight', p: 'A GRU deep-learning model trained on AGMARKNET mandi prices gives farmers a reference — they still set their own price.' },
              { icon: QrCode, h: 'Verified hand-offs', p: 'QR at farm pickup, OTP at your door, live tracking only during delivery.' },
            ].map((f) => (
              <div key={f.h} className="rounded-2xl p-4 ring-1 ring-gray-100">
                <f.icon className="h-6 w-6 text-turmeric-500" />
                <h3 className="mt-2 font-semibold">{f.h}</h3>
                <p className="mt-1 text-sm text-gray-600">{f.p}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-8 text-xs text-gray-500 sm:px-6">
        <span>HarvestCircle · academic prototype. Market price data: AGMARKNET / data.gov.in (Open Government Data, GODL-India).</span>
        <span className="flex items-center gap-1"><ShieldCheck className="h-3.5 w-3.5" /> Admin? <Link className="underline" to="/login">Log in</Link></span>
      </footer>
    </div>
  )
}

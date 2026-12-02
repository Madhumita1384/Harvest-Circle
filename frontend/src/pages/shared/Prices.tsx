import PriceExplorer from '../../components/PriceExplorer'
import { Alert, PageHeader } from '../../components/ui'

export default function Prices() {
  return (
    <div className="space-y-4">
      <PageHeader title="Market prices" subtitle="Wholesale (mandi) prices from AGMARKNET for Tamil Nadu farmer markets, with a 7-day GRU forecast." />
      <Alert>These are wholesale reference prices in ₹ per quintal (100 kg). Prices on HarvestCircle are set by each farmer and include their own costs; they are not expected to equal mandi prices.</Alert>
      <PriceExplorer />
    </div>
  )
}

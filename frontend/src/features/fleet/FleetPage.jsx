// Logistics & Payments hub - Mehedi Hasan Somoy (MVC: View)
// One page for fleet and shipments, supplier invoices & payments, and returns to suppliers.
import { useState } from 'react';
import { Chips, PageHeader } from '../../shared/components/ui';
import FleetOperations from './FleetOperations';
import InvoicesPanel from './InvoicesPanel';
import SupplierReturnsPanel from './SupplierReturnsPanel';

const SECTIONS = [
  { value: 'fleet', label: 'Fleet & shipments' },
  { value: 'invoices', label: 'Supplier invoices & payments' },
  { value: 'returns', label: 'Returns to supplier' },
];

export default function FleetPage() {
  const [section, setSection] = useState('fleet');

  return (
    <>
      <PageHeader title="Logistics & Payments" />
      <Chips value={section} onChange={setSection} options={SECTIONS} />
      {section === 'fleet' && <FleetOperations />}
      {section === 'invoices' && <InvoicesPanel />}
      {section === 'returns' && <SupplierReturnsPanel />}
    </>
  );
}

// Cross-location inventory and stock transfers (MVC: View).
import { useCallback, useEffect, useState } from 'react';
import { Button, Chips, PageHeader, useFeedback } from '../../shared/components/ui';
import { api } from '../../services/client';
import { useAuth } from '../auth/AuthProvider';
import { canTransferStock } from '../../shared/permissions';
import StockByLocation from './StockByLocation';
import TransfersPanel from './TransfersPanel';
import NewTransferModal from './NewTransferModal';
import TransferDetailModal from './TransferDetailModal';
import './inventory.css';

export default function InventoryPage({ params }) {
  const { user } = useAuth();
  const { setError } = useFeedback();
  const canOperate = canTransferStock(user);
  const [tab, setTab] = useState(params?.tab === 'transfers' ? 'transfers' : 'stock');
  const [locations, setLocations] = useState([]);
  const [summary, setSummary] = useState(null);
  const [refreshKey, setRefreshKey] = useState(0);
  const [newTransfer, setNewTransfer] = useState(null); // preset object while the modal is open
  const [detail, setDetail] = useState(null);

  useEffect(() => {
    let active = true;
    api
      .get('/stock/locations')
      .then((rows) => active && setLocations(rows))
      .catch((err) => active && setError(err.message));
    return () => {
      active = false;
    };
  }, [setError]);

  const changed = useCallback(() => setRefreshKey((key) => key + 1), []);
  const openCount = summary?.open_transfers;

  return (
    <>
      <PageHeader
        title="Inventory"
        actions={canOperate && <Button onClick={() => setNewTransfer({})}>+ New transfer</Button>}
      />

      <div className="inv-tabs">
        <Chips
          value={tab}
          onChange={setTab}
          options={[
            { value: 'stock', label: 'Stock by location' },
            { value: 'transfers', label: 'Transfers', count: openCount || undefined },
          ]}
        />
      </div>

      {tab === 'stock' ? (
        <StockByLocation
          canTransfer={canOperate}
          refreshKey={refreshKey}
          onSummary={setSummary}
          onTransfer={(preset) => setNewTransfer(preset)}
        />
      ) : (
        <TransfersPanel
          canOperate={canOperate}
          refreshKey={refreshKey}
          onOpen={setDetail}
          onReceive={setDetail}
        />
      )}

      {newTransfer && locations.length > 0 && (
        <NewTransferModal
          locations={locations}
          preset={newTransfer}
          onClose={() => setNewTransfer(null)}
          onSent={() => {
            setNewTransfer(null);
            setTab('transfers');
            changed();
          }}
        />
      )}

      {detail && (
        <TransferDetailModal
          key={`${detail.id}:${detail.status}:${detail.total_received}`}
          transfer={detail}
          canOperate={canOperate}
          onClose={() => setDetail(null)}
          onChanged={() => {
            setDetail(null);
            changed();
          }}
        />
      )}
    </>
  );
}

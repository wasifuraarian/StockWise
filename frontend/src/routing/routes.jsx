import OverviewPage from '../features/overview/OverviewPage.jsx';
import RestockOrdersPage from '../features/restock/RestockOrdersPage.jsx';
import PurchaseOrdersPage from '../features/purchase/PurchaseOrdersPage.jsx';
import CatalogPage from '../features/catalog/CatalogPage.jsx';
import ProductCataloguePage from '../features/products/ProductCataloguePage.jsx';
import StockCountPage from '../features/stock/StockCountPage.jsx';
import InventoryPage from '../features/inventory/InventoryPage.jsx';
import FleetPage from '../features/fleet/FleetPage.jsx';
import PortalPage from '../features/portal/PortalPage.jsx';
import AlertsPage from '../features/alerts/AlertsPage.jsx';
import PosBillingPage from '../features/pos/PosBillingPage.jsx';
import DemandForecastPage from '../features/forecast/DemandForecastPage.jsx';
import SalesHistoryPage from '../features/history/SalesHistoryPage.jsx';
import StaffPage from '../features/staff/StaffPage.jsx';

export const FEATURES = [
  { key: 'overview', title: 'Dashboard', component: OverviewPage, icon: 'M3 3h7v7H3zM14 3h7v7h-7zM14 14h7v7h-7zM3 14h7v7H3z' },
  { key: 'pos', title: 'POS Billing', component: PosBillingPage, icon: 'M2 5h20v14H2zM2 10h20M6 15h4' },
  { key: 'history', title: 'Sales History', component: SalesHistoryPage, icon: 'M3 3v5h5M3.05 13A9 9 0 1 0 6 5.3L3 8M12 7v5l4 2' },
  { key: 'products', title: 'Products', component: ProductCataloguePage, icon: 'M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8' },
  { key: 'stock', title: 'Stock Count', component: StockCountPage, icon: 'M9 4h6v3H9zM7 5H5v16h14V5h-2M9 14l2 2 4-4' },
  { key: 'inventory', title: 'Inventory', component: InventoryPage, icon: 'M7 7h13M16 3l4 4-4 4M17 17H4M8 13l-4 4 4 4' },
  { key: 'restock', title: 'Restock Orders', component: RestockOrdersPage, icon: 'M4 6h16M4 12h16M4 18h10' },
  { key: 'purchase', title: 'Purchase Orders', component: PurchaseOrdersPage, icon: 'M6 2L3 6v14h18V6l-3-4zM3 6h18M16 10a4 4 0 01-8 0' },
  { key: 'forecast', title: 'Demand Forecast', component: DemandForecastPage, icon: 'M3 17l6-6 4 4 8-8M15 7h6v6' },
  { key: 'catalog', title: 'Catalog', component: CatalogPage, icon: 'M20 12l-8 8-9-9V3h8zM7.5 7.5h.01' },
  { key: 'fleet', title: 'Fleet', component: FleetPage, icon: 'M1 6h13v10H1zM14 10h5l3 3v3h-8zM6 19a2 2 0 100-4 2 2 0 000 4zM18 19a2 2 0 100-4 2 2 0 000 4z' },
  { key: 'portal', title: 'My portal', component: PortalPage, icon: 'M12 12a4 4 0 100-8 4 4 0 000 8zM4 21a8 8 0 0116 0' },
  { key: 'alerts', title: 'Alerts', component: AlertsPage, icon: 'M18 8a6 6 0 00-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10 21h4' },
  { key: 'staff', title: 'Shops & Staff', component: StaffPage, icon: 'M3 9l1-5h16l1 5M4 9v11h16V9M9 20v-6h6v6M3 9a3 3 0 006 0 3 3 0 006 0 3 3 0 006 0' },

];

export const DEFAULT_ROUTE = 'overview';

/** Read the active route from the URL hash, falling back to the first page this person may see. */
export function readRoute(features = FEATURES) {
  const key = window.location.hash.replace('#', '');
  if (features.some((feature) => feature.key === key)) return key;
  return (features.find((feature) => feature.key === DEFAULT_ROUTE) || features[0]).key;
}

export function routeFor(key, features = FEATURES) {
  return features.find((feature) => feature.key === key) || features[0];
}

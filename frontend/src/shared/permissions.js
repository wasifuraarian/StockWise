// Role checks used by the Product Catalogue and Stock Count pages.
// The server is the real gatekeeper (it answers 403); these helpers only hide
// buttons a person is not allowed to use. Keep in sync with backend/app/core/permissions.py.
export const ROLE_LABELS = {
  OWNER: 'Owner',
  WAREHOUSE_MANAGER: 'Warehouse manager',
  SHOP_MANAGER: 'Shop manager',
  CASHIER: 'Cashier',
  SUPPLIER: 'Supplier',
  DRIVER: 'Delivery driver',
};

const roleOf = (user) => (user?.role || 'CASHIER').toUpperCase();

export const canEditCatalogue = (user) => ['OWNER', 'WAREHOUSE_MANAGER'].includes(roleOf(user));
export const canRecordCount = (user) => ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(roleOf(user));
export const canApproveCount = (user) => roleOf(user) === 'OWNER';
// Low Stock & Expiry Alerts: who sees the thresholds/batches tabs and who may change them.
export const canViewAlertSetup = (user) => ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(roleOf(user));
export const canEditThresholds = (user) => ['OWNER', 'WAREHOUSE_MANAGER'].includes(roleOf(user));
export const canEditBatches = canViewAlertSetup;

// Which sidebar pages each role sees. Suppliers and drivers are outside people:
// they only get their own portal page, never the shop's stock and prices.
const PAGES_BY_ROLE = {
  OWNER: null, // everything
  WAREHOUSE_MANAGER: null,
  SHOP_MANAGER: ['overview', 'pos', 'history', 'products', 'stock', 'inventory', 'restock', 'forecast', 'alerts'],
  CASHIER: ['overview', 'pos', 'history', 'products', 'alerts'],
  SUPPLIER: ['portal'],
  DRIVER: ['portal'],
};

export const canViewPage = (user, key) => {
  // Shop & Staff Management belongs to the owner alone.
  if (key === 'staff') return roleOf(user) === 'OWNER';
  const pages = PAGES_BY_ROLE[roleOf(user)];
  if (pages === undefined) return key !== 'portal'; // unknown role: treat like staff
  return pages ? pages.includes(key) : key !== 'portal';
};

// Supply Chain Dashboard (stock value, delivery times, sellers, supplier performance).
export const canViewSupplyChain = (user) => ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(roleOf(user));

// Cross-location inventory and stock transfers (viewing and sending/receiving).
export const canTransferStock = (user) => ['OWNER', 'WAREHOUSE_MANAGER', 'SHOP_MANAGER'].includes(roleOf(user));

// Sales History & Customer Returns: who may process a customer return.
export const canProcessReturn = (user) => ['OWNER', 'SHOP_MANAGER', 'CASHIER'].includes(roleOf(user));

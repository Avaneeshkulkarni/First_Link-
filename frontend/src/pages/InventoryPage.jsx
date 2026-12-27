import { useEffect, useState } from "react";
import { inventoryApi, warehousesApi } from "../api/operations";

export default function InventoryPage() {
  const [inventory, setInventory] = useState([]);
  const [warehouses, setWarehouses] = useState([]);
  const [commodities, setCommodities] = useState([]);
  const [error, setError] = useState(null);
  const [txForm, setTxForm] = useState({
    warehouse_id: "",
    commodity_id: "",
    tx_type: "inbound",
    quantity: 100,
    notes: "",
  });

  const loadAll = async () => {
    try {
      const [inv, wh, com] = await Promise.all([
        inventoryApi.list(),
        warehousesApi.list({ page: 1, page_size: 50 }),
        inventoryApi.listCommodities(),
      ]);
      setInventory(inv);
      setWarehouses(wh.items || []);
      setCommodities(com);
      if (wh.items?.length && !txForm.warehouse_id) {
        setTxForm((f) => ({ ...f, warehouse_id: wh.items[0].id }));
      }
      if (com.length && !txForm.commodity_id) {
        setTxForm((f) => ({ ...f, commodity_id: com[0].id }));
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleTransaction = async (e) => {
    e.preventDefault();
    setError(null);
    try {
      await inventoryApi.createTransaction({
        ...txForm,
        quantity: Number(txForm.quantity),
      });
      loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold">Resource Inventory</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400">
          Row-locked stock ledger with strict negative-inventory prevention.
        </p>
      </div>

      {error && (
        <div className="p-3 rounded-md bg-red-50 dark:bg-red-950/50 border border-red-200 dark:border-red-800 text-sm text-red-700 dark:text-red-300">
          {error}
        </div>
      )}

      <form
        onSubmit={handleTransaction}
        className="p-4 rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 grid grid-cols-1 md:grid-cols-5 gap-3 items-end"
      >
        <div>
          <label className="block text-xs font-medium mb-1">Warehouse</label>
          <select
            required
            value={txForm.warehouse_id}
            onChange={(e) => setTxForm({ ...txForm, warehouse_id: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          >
            <option value="">Select warehouse</option>
            {warehouses.map((w) => (
              <option key={w.id} value={w.id}>
                {w.name}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Commodity</label>
          <select
            required
            value={txForm.commodity_id}
            onChange={(e) => setTxForm({ ...txForm, commodity_id: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          >
            <option value="">Select commodity</option>
            {commodities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} ({c.unit})
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Transaction</label>
          <select
            value={txForm.tx_type}
            onChange={(e) => setTxForm({ ...txForm, tx_type: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          >
            <option value="inbound">Inbound (+)</option>
            <option value="outbound">Outbound (-)</option>
            <option value="reserve">Reserve</option>
            <option value="release">Release</option>
          </select>
        </div>
        <div>
          <label className="block text-xs font-medium mb-1">Quantity</label>
          <input
            type="number"
            min="1"
            required
            value={txForm.quantity}
            onChange={(e) => setTxForm({ ...txForm, quantity: e.target.value })}
            className="w-full px-3 py-2 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 text-sm"
          />
        </div>
        <button
          type="submit"
          className="px-4 py-2 rounded-md bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium"
        >
          Record Movement
        </button>
      </form>

      <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 dark:bg-slate-800/60 text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Warehouse</th>
              <th className="px-4 py-3">Commodity</th>
              <th className="px-4 py-3">Available</th>
              <th className="px-4 py-3">Reserved</th>
              <th className="px-4 py-3">Reorder Threshold</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {inventory.map((item) => (
              <tr key={item.id}>
                <td className="px-4 py-3 font-medium">{item.warehouse?.name}</td>
                <td className="px-4 py-3">{item.commodity?.name}</td>
                <td className="px-4 py-3 font-semibold">{item.quantity_available}</td>
                <td className="px-4 py-3 text-slate-500">{item.quantity_reserved}</td>
                <td className="px-4 py-3 text-slate-500">{item.reorder_threshold}</td>
              </tr>
            ))}
            {inventory.length === 0 && (
              <tr>
                <td colSpan={5} className="px-4 py-6 text-center text-slate-500">
                  No inventory records yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

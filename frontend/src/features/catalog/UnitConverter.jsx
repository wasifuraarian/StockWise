import { useState } from 'react';
import { Card, Field, Input, Select } from '../../shared/components/ui';

/*
 * Unit conversion (Feature 15).
 * Every unit has a family and a factor to that family's base unit.
 *   count  : base = piece  -> 1 carton = 24 pieces (or 24 packs), 1 pack = 1 piece
 *   weight : base = gram   -> kg, g, mg, lb
 *   volume : base = ml     -> L, ml
 * Units from different families can never be converted into each other
 * (e.g. kg -> L is not possible).
 */
const FAMILIES = {
  count: 'Count',
  weight: 'Weight',
  volume: 'Volume',
};

const UNITS = [
  { key: 'carton', label: 'Carton', family: 'count', factor: 24 },
  { key: 'pack', label: 'Pack', family: 'count', factor: 1 },
  { key: 'piece', label: 'Piece', family: 'count', factor: 1 },
  { key: 'kg', label: 'Kilogram (kg)', family: 'weight', factor: 1000 },
  { key: 'g', label: 'Gram (g)', family: 'weight', factor: 1 },
  { key: 'mg', label: 'Milligram (mg)', family: 'weight', factor: 0.001 },
  { key: 'lb', label: 'Pound (lb)', family: 'weight', factor: 453.59237 },
  { key: 'L', label: 'Litre (L)', family: 'volume', factor: 1000 },
  { key: 'ml', label: 'Millilitre (ml)', family: 'volume', factor: 1 },
];

const unitOf = (key) => UNITS.find((u) => u.key === key);

const formatNumber = (value) => {
  if (!Number.isFinite(value)) return '—';
  if (value === 0) return '0';
  const abs = Math.abs(value);
  if (abs < 1e-8 || abs >= 1e12) return value.toExponential(4);
  return String(Number(value.toFixed(8)));
};

export default function UnitConverter() {
  const [amount, setAmount] = useState('1');
  const [fromKey, setFromKey] = useState('carton');
  const [toKey, setToKey] = useState('piece');

  const from = unitOf(fromKey);
  const to = unitOf(toKey);
  const targets = UNITS.filter((u) => u.family === from.family);

  const onFromChange = (event) => {
    const next = unitOf(event.target.value);
    setFromKey(next.key);
    // Keep "to" inside the same family; otherwise pick another unit of that family.
    if (unitOf(toKey).family !== next.family || toKey === next.key) {
      const fallback = UNITS.find((u) => u.family === next.family && u.key !== next.key);
      setToKey(fallback.key);
    }
  };

  const number = amount === '' ? NaN : Number(amount);
  const result = Number.isNaN(number) ? null : (number * from.factor) / to.factor;

  return (
    <Card title="Unit conversion">
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
          gap: 14,
          alignItems: 'end',
        }}
      >
        <Field label="Value">
          <Input
            type="number"
            min="0"
            step="any"
            value={amount}
            placeholder="Enter a number"
            onChange={(event) => setAmount(event.target.value)}
          />
        </Field>

        <Field label="Convert from">
          <Select value={fromKey} onChange={onFromChange}>
            {Object.entries(FAMILIES).map(([family, title]) => (
              <optgroup key={family} label={title}>
                {UNITS.filter((u) => u.family === family).map((u) => (
                  <option key={u.key} value={u.key}>
                    {u.label}
                  </option>
                ))}
              </optgroup>
            ))}
          </Select>
        </Field>

        <Field label="Convert to">
          <Select value={toKey} onChange={(event) => setToKey(event.target.value)}>
            {targets.map((u) => (
              <option key={u.key} value={u.key}>
                {u.label}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <div
        style={{
          marginTop: 16,
          padding: '12px 14px',
          border: '1px solid var(--line)',
          borderRadius: 8,
          background: 'var(--surface-tint)',
        }}
      >
        {result === null ? (
          <span className="muted">Enter a number to see the result.</span>
        ) : (
          <strong className="mono" style={{ fontSize: 15 }}>
            {formatNumber(number)} {from.key} = {formatNumber(result)} {to.key}
          </strong>
        )}
      </div>

      <p className="muted" style={{ marginTop: 10, fontSize: 12 }}>
        Rules: 1 carton = 24 pieces (or 24 packs); weight units (kg, g, mg, lb) and volume units
        (L, ml) convert only within their own group, so weight can never be converted to litre.
      </p>
    </Card>
  );
}

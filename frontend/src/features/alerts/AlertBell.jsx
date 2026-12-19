import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '../../services/client';
import { Button, useFeedback } from '../../shared/components/ui';
import './alerts.css';

const POLL_MS = 30000; // how often the bell asks the server for new alerts
const BELL_PATH = 'M18 8a6 6 0 00-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M10.3 21a1.9 1.9 0 003.4 0';

// A re-opened alert gets a new created_at, so it is announced again.
const keyOf = (alert) => `${alert.id}:${alert.created_at}`;

/**
 * Notification bell for the top bar: an unread counter, a dropdown with the latest
 * alerts, and a pop-up message when a new alert arrives while the app is open.
 */
export default function AlertBell({ onNavigate }) {
  const { setNotice, setError } = useFeedback();
  const [summary, setSummary] = useState(null);
  const [items, setItems] = useState([]);
  const [open, setOpen] = useState(false);
  const [ringing, setRinging] = useState(false);
  const wrapRef = useRef(null);
  const openRef = useRef(false);
  const announced = useRef(null); // keys already shown to the person; null until the first load
  const navigateRef = useRef(onNavigate); // App.jsx re-creates onNavigate on every render

  openRef.current = open;
  navigateRef.current = onNavigate;

  const poll = useCallback(async () => {
    try {
      const counts = await api.get('/alerts/summary'); // also refreshes the alerts on the server
      setSummary(counts);
      if (counts.unread === 0 && !openRef.current) {
        if (announced.current === null) announced.current = new Set();
        setItems([]);
        return;
      }
      const list = await api.get('/alerts');
      setItems(list);
      const unread = list.filter((alert) => !alert.is_read);
      if (announced.current === null) {
        announced.current = new Set(unread.map(keyOf));
        if (unread.length) {
          setNotice(`You have ${unread.length} unread stock alert${unread.length > 1 ? 's' : ''}.`, {
            label: 'View',
            onClick: () => navigateRef.current('alerts'),
          });
        }
        return;
      }
      const fresh = unread.filter((alert) => !announced.current.has(keyOf(alert)));
      if (fresh.length) {
        fresh.forEach((alert) => announced.current.add(keyOf(alert)));
        const first = fresh[0];
        const text =
          fresh.length === 1
            ? `${first.title}: ${first.product_name} at ${first.location_name}`
            : `${fresh.length} new stock alerts, starting with ${first.product_name}`;
        setNotice(text, { label: 'View', onClick: () => navigateRef.current('alerts') });
        setRinging(true);
        window.setTimeout(() => setRinging(false), 1000);
      }
    } catch {
      /* the bell stays quiet when the API is briefly unavailable */
    }
  }, [setNotice]);

  useEffect(() => {
    poll();
    const timer = window.setInterval(poll, POLL_MS);
    const onVisible = () => document.visibilityState === 'visible' && poll();
    window.addEventListener('focus', poll);
    document.addEventListener('visibilitychange', onVisible);
    return () => {
      window.clearInterval(timer);
      window.removeEventListener('focus', poll);
      document.removeEventListener('visibilitychange', onVisible);
    };
  }, [poll]);

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (event) => wrapRef.current && !wrapRef.current.contains(event.target) && setOpen(false);
    const onKey = (event) => event.key === 'Escape' && setOpen(false);
    document.addEventListener('mousedown', onDown);
    window.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      window.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const toggle = () => {
    setOpen((value) => !value);
    if (!open) poll();
  };

  const openAlert = async (alert) => {
    setOpen(false);
    if (!alert.is_read) {
      try {
        await api.patch(`/alerts/${alert.id}/read`, {});
      } catch (error) {
        setError(error.message);
      }
    }
    navigateRef.current('alerts');
    poll();
  };

  const markAll = async () => {
    try {
      await api.patch('/alerts/read-all', {});
      await poll();
    } catch (error) {
      setError(error.message);
    }
  };

  const unread = summary?.unread ?? 0;
  const shown = items.slice(0, 8);

  return (
    <div className="alert-bell-wrap" ref={wrapRef}>
      <button
        type="button"
        className={`alert-bell ${unread ? 'has-unread' : ''} ${ringing ? 'is-ringing' : ''}`}
        onClick={toggle}
        aria-haspopup="true"
        aria-expanded={open}
        aria-label={unread ? `Stock alerts, ${unread} unread` : 'Stock alerts, none unread'}
        title="Low stock & expiry alerts"
      >
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d={BELL_PATH} />
        </svg>
        {unread > 0 && <span className="alert-bell-count">{unread > 99 ? '99+' : unread}</span>}
      </button>

      {open && (
        <div className="alert-pop" role="dialog" aria-label="Stock alerts">
          <div className="alert-pop-head">
            <strong>Stock alerts</strong>
            <span>{summary ? `${summary.total} active · ${unread} unread` : ''}</span>
          </div>
          <div className="alert-pop-list">
            {shown.length === 0 ? (
              <div className="alert-pop-empty">Nothing needs attention right now.</div>
            ) : (
              shown.map((alert) => (
                <button
                  type="button"
                  key={alert.id}
                  className={`alert-pop-item ${alert.is_read ? 'is-read' : ''}`}
                  onClick={() => openAlert(alert)}
                >
                  <span className={`alert-dot ${alert.severity === 'CRITICAL' ? 'is-critical' : ''}`} />
                  <span>
                    <strong>{alert.title}</strong>
                    <p>{alert.message}</p>
                    <small>{alert.location_name}</small>
                  </span>
                </button>
              ))
            )}
          </div>
          <div className="alert-pop-foot">
            <Button variant="ghost" disabled={!unread} onClick={markAll}>
              Mark all read
            </Button>
            <Button
              variant="secondary"
              onClick={() => {
                setOpen(false);
                navigateRef.current('alerts');
              }}
            >
              Open alerts
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

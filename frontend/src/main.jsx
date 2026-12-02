import React, { useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

class ApiError extends Error {
  constructor(message, uncertain) {
    super(message);
    this.uncertain = uncertain;
  }
}

async function request(path, options) {
  let response;
  let body;
  try {
    response = await fetch(path, options);
    body = await response.json();
  } catch {
    throw new ApiError('Could not confirm the result. Submit again to retry.', true);
  }
  if (!response.ok) {
    const detail = Array.isArray(body.detail) ? body.detail[0]?.msg : body.detail;
    throw new ApiError(detail || 'Request failed. Try again.', response.status >= 500);
  }
  return body;
}

function amountPaise(value) {
  const amount = Number(value);
  if (!/^[0-9]+$/.test(value) || !Number.isSafeInteger(amount) || amount <= 0) {
    throw new Error('Enter a positive whole number of paise.');
  }
  return amount;
}

function WalletAction({ title, button, success, onResult, prepare, children }) {
  const pendingKeys = useRef(new Map());
  const inFlight = useRef(false);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null);

  async function submit(event) {
    event.preventDefault();
    if (inFlight.current) return;
    const data = new FormData(event.currentTarget);
    inFlight.current = true;
    setBusy(true);
    setFeedback(null);
    let fingerprint;
    try {
      const { path, body, post = true } = prepare(data);
      let options;
      if (post) {
        fingerprint = JSON.stringify([path, body]);
        const key = pendingKeys.current.get(fingerprint) ?? crypto.randomUUID();
        pendingKeys.current.set(fingerprint, key);
        options = { method: 'POST', headers: { 'Idempotency-Key': key } };
        if (body !== undefined) {
          options.headers['Content-Type'] = 'application/json';
          options.body = JSON.stringify(body);
        }
      }
      const result = await request(path, options);
      pendingKeys.current.delete(fingerprint);
      onResult(result);
      setFeedback({ message: success });
    } catch (error) {
      if (!error.uncertain) pendingKeys.current.delete(fingerprint);
      setFeedback({ message: error.message, error: true });
    } finally {
      inFlight.current = false;
      setBusy(false);
    }
  }

  return (
    <section className="action">
      <h2>{title}</h2>
      <form onSubmit={submit}>
        <fieldset disabled={busy}>
          {children}
          <button type="submit">{busy ? 'Working…' : button}</button>
        </fieldset>
      </form>
      {feedback && (
        <p className={feedback.error ? 'error' : 'success'} role={feedback.error ? 'alert' : 'status'}>
          {feedback.message}
        </p>
      )}
    </section>
  );
}

function AccountField({ label = 'Account ID', name = 'account' }) {
  return (
    <label>{label}
      <input name={name} list="account-ids" required autoComplete="off" spellCheck="false" />
    </label>
  );
}

function AmountField() {
  return (
    <label>Amount (paise)
      <input name="amount" inputMode="numeric" required autoComplete="off" />
    </label>
  );
}

const accountId = (data, field = 'account') => data.get(field).trim().toLowerCase();
const accountPath = (data) => '/api/accounts/' + encodeURIComponent(accountId(data));
const formatPaise = new Intl.NumberFormat('en-IN');

function App() {
  const [accounts, setAccounts] = useState({});
  function showAccounts(...updated) {
    setAccounts((current) => ({
      ...current,
      ...Object.fromEntries(updated.map((account) => [account.id, account])),
    }));
  }

  return (
    <>
      <header>
        <div className="shell">
          <h1>Smart Wallet</h1>
          <p>Demo balances in paise</p>
        </div>
      </header>
      <main className="shell">
        <section className="balances" aria-labelledby="balances-title">
          <h2 id="balances-title">Balances</h2>
          <div aria-live="polite">
            {Object.keys(accounts).length ? (
              <ul>
                {Object.values(accounts).map(({ id, balance_paise }) => (
                  <li key={id}><code>{id}</code><strong>{formatPaise.format(balance_paise)} paise</strong></li>
                ))}
              </ul>
            ) : <p>Create an account or look up an existing account ID.</p>}
          </div>
        </section>

        <datalist id="account-ids">
          {Object.keys(accounts).map((id) => <option key={id} value={id} />)}
        </datalist>

        <div className="actions">
          <WalletAction title="Create account" button="Create account" success="Account created."
            prepare={() => ({ path: '/api/accounts' })} onResult={showAccounts} />
          <WalletAction title="Read balance" button="Read balance" success="Balance updated."
            prepare={(data) => ({ path: accountPath(data), post: false })} onResult={showAccounts}>
            <AccountField />
          </WalletAction>
          <WalletAction title="Deposit" button="Deposit" success="Deposit complete."
            prepare={(data) => ({
              path: accountPath(data) + '/deposits',
              body: { amount_paise: amountPaise(data.get('amount')) },
            })} onResult={showAccounts}>
            <AccountField />
            <AmountField />
          </WalletAction>
          <WalletAction title="Transfer" button="Transfer" success="Transfer complete."
            prepare={(data) => ({
              path: '/api/transfers',
              body: {
                from_account_id: accountId(data, 'from'),
                to_account_id: accountId(data, 'to'),
                amount_paise: amountPaise(data.get('amount')),
              },
            })} onResult={({ from_account, to_account }) => showAccounts(from_account, to_account)}>
            <AccountField label="From account ID" name="from" />
            <AccountField label="To account ID" name="to" />
            <AmountField />
          </WalletAction>
        </div>
      </main>
    </>
  );
}

createRoot(document.getElementById('root')).render(<App />);

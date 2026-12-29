import React, { useLayoutEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';

function ContactForm({ copy, send }) {
  const input = useRef(null);
  const [state, setState] = useState('empty');
  const busy = state === 'loading';
  const invalid = state === 'error';
  const message = invalid ? copy.error : state === 'rejected' && copy.rejected;

  useLayoutEffect(() => {
    if (message || state === 'success') input.current.focus();
  }, [message, state]);

  async function submit(event) {
    event.preventDefault();
    if (busy) return;
    if (!input.current.value.trim()) {
      if (invalid) input.current.focus();
      setState('error');
      return;
    }
    setState('loading');
    try {
      await send();
      setState('success');
    } catch {
      setState('rejected');
    }
  }

  return <>
    <form aria-busy={busy} onSubmit={submit}>
      <label htmlFor="name">{copy.name}</label>
      <input id="name" ref={input} disabled={busy} aria-invalid={invalid}
        aria-describedby={message ? 'error' : undefined} />
      <div role="alert" id="error">{message}</div>
      <button disabled={busy}>{copy.submit}</button>
    </form>
    <div role="status">{busy ? copy.loading : state === 'success' && copy.success}</div>
  </>;
}

createRoot(document.querySelector('main')).render(
  <ContactForm copy={window.copy} send={window.send} />
);

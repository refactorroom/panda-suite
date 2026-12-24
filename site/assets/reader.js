(() => {
  const search = document.querySelector('.search');
  const input = search.querySelector('input');
  const list = document.querySelector('.list');
  const reader = document.querySelector('.reader');
  const empty = document.querySelector('#empty');
  const count = document.querySelector('#count');
  const items = [...list.querySelectorAll('a')].map(link => {
    const panel = document.getElementById(link.hash.slice(1));
    return { link, panel, text: [...panel.querySelectorAll('.mark + span, h2, p, code')]
      .map(node => node.textContent).join(' ').toLowerCase() };
  });
  const byHash = hash => items.find(item => item.link.hash === hash);
  const initial = byHash('#panda-plan') || items[0];
  let selected = byHash(location.hash) || initial;

  function update() {
    const terms = input.value.trim().toLowerCase().split(/\s+/);
    const matches = items.filter(item => {
      item.link.hidden = !terms.every(term => item.text.includes(term));
      return !item.link.hidden;
    });
    for (const section of list.children) {
      section.hidden = !section.querySelector('a:not([hidden])');
    }
    count.textContent = matches.length + (matches.length === 1 ? ' skill' : ' skills');
    empty.hidden = matches.length > 0;
    const active = matches.includes(selected) ? selected : matches[0];
    for (const item of items) {
      item.panel.hidden = item !== active;
      if (item === active) item.link.setAttribute('aria-current', 'true');
      else item.link.removeAttribute('aria-current');
    }
    reader.scrollTop = 0;
    active?.link.scrollIntoView({ block: 'nearest', inline: 'start', behavior: 'instant' });
  }

  function restore() {
    selected = byHash(location.hash) || initial;
    input.value = '';
    update();
  }

  list.addEventListener('click', event => {
    const link = event.target.closest('a');
    if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey || event.button) return;
    event.preventDefault();
    selected = byHash(link.hash);
    if (location.hash !== link.hash) history.pushState(null, '', link.hash);
    update();
    if (event.detail === 0) selected.panel.focus({ preventScroll: true });
  });
  window.addEventListener('hashchange', restore);
  input.addEventListener('input', update);
  empty.querySelector('button').addEventListener('click', () => {
    input.value = '';
    update();
    input.focus();
  });
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !event.ctrlKey && !event.altKey && !event.metaKey && event.target !== input) {
      event.preventDefault();
      input.focus();
    }
  });

  reader.addEventListener('click', async event => {
    const button = event.target.closest('.copy');
    if (!button) return;
    const code = button.closest('.prompt').querySelector('code');
    const label = button.querySelector('span');
    try {
      await navigator.clipboard.writeText(code.textContent);
      label.textContent = 'Copied';
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      label.textContent = 'Text selected';
    }
    setTimeout(() => { label.textContent = 'Copy'; }, 2000);
  });

  search.hidden = false;
  reader.querySelectorAll('.copy').forEach(button => { button.hidden = false; });
  document.body.classList.add('enhanced');
  update();
})();

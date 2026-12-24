const sidebar = document.querySelector('#sidebar');
const input = document.querySelector('#search');
const nav = sidebar?.querySelector('nav');
const outline = document.querySelector('.outline');

if (sidebar) {
  // Scroll only the list, leaving deep links in the article undisturbed.
  const current = nav.querySelector('[aria-current]');
  if (current) {
    const offset = current.getBoundingClientRect();
    const bounds = nav.getBoundingClientRect();
    nav.scrollLeft += offset.left - bounds.left;
    if (offset.bottom > bounds.bottom) nav.scrollTop += offset.top - bounds.top - 44;
  }
  document.addEventListener('keydown', event => {
    if (event.key === '/' && !event.ctrlKey && !event.metaKey && !event.altKey && event.target !== input) {
      event.preventDefault();
      input.focus();
    }
    if (event.key === 'Escape' && outline?.open) {
      outline.open = false;
      outline.querySelector('summary').focus();
    }
  });
  document.addEventListener('click', event => {
    if (outline?.open && (!outline.contains(event.target) || event.target.closest('a'))) {
      outline.open = false;
    }
  });
}

function addCodeToolbar(pre, code, button) {
  const prompt = document.createElement('div');
  prompt.className = 'prompt';
  const toolbar = document.createElement('div');
  toolbar.className = 'heading';
  const language = code.className.replace('language-', '');
  const label = document.createElement('span');
  label.textContent = { sh: 'Shell', python: 'Python', text: 'Text' }[language] || language || 'Code';
  const icon = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  icon.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(icon.namespaceURI, 'use');
  use.setAttribute('href', '#icon-copy');
  icon.append(use);
  button.prepend(icon);
  toolbar.append(label, button);
  pre.before(prompt);
  prompt.append(toolbar, pre);
}

document.querySelectorAll('pre').forEach(pre => {
  const code = pre.querySelector('code');
  if (!code) return;
  const button = document.createElement('button');
  button.className = 'copy';
  const caption = document.createElement('span');
  caption.setAttribute('aria-live', 'polite');
  caption.textContent = 'Copy';
  button.append(caption);
  button.setAttribute('aria-label', pre.dataset.copyLabel || 'Copy code example');
  button.addEventListener('click', async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      caption.textContent = 'Copied';
    } catch {
      caption.textContent = 'Select to copy';
      const range = document.createRange();
      range.selectNodeContents(code);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
    }
    setTimeout(() => { caption.textContent = 'Copy'; }, 2200);
  });
  if (sidebar) addCodeToolbar(pre, code, button);
  else pre.prepend(button);
});
const results = document.querySelector('#search-results');
const status = document.querySelector('#search-status');
let indexPromise;
let sequence = 0;
document.querySelector('#search-form').addEventListener('submit', event => event.preventDefault());
input.addEventListener('input', async () => {
  const request = ++sequence;
  const query = input.value.trim().toLowerCase();
  results.replaceChildren();
  results.hidden = !query;
  if (nav) nav.hidden = Boolean(query);
  if (!query) { status.textContent = ''; return; }
  try {
    indexPromise ||= fetch('search.json').then(response => {
      if (!response.ok) throw new Error('Search unavailable');
      return response.json();
    }).catch(error => { indexPromise = undefined; throw error; });
    const index = await indexPromise;
    if (request !== sequence) return;
    const terms = query.split(/\s+/);
    const matches = index.filter(page => terms.every(term => (page.title + ' ' + page.text).toLowerCase().includes(term)))
      .sort((a, b) => Number(b.url === query + '.html') - Number(a.url === query + '.html') || Number(b.title.toLowerCase().includes(query)) - Number(a.title.toLowerCase().includes(query))).slice(0, 12);
    status.textContent = `${matches.length} results`;
    if (!matches.length) { results.textContent = 'No results. Try a skill name or a task such as “review”.'; return; }
    matches.forEach(page => {
      const link = document.createElement('a');
      link.href = page.url;
      link.textContent = page.title;
      const excerpt = document.createElement('small');
      const position = Math.max(0, page.text.toLowerCase().indexOf(terms[0]) - 35);
      excerpt.textContent = page.text.slice(position, position + 120) + '…';
      link.append(excerpt);
      results.append(link);
    });
  } catch {
    if (request !== sequence) return;
    status.textContent = 'Search could not load';
    results.textContent = 'Search could not load. Clear the search to browse the guides.';
  }
});

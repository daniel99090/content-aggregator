'use strict';

const byId = id => document.getElementById(id);
let view = 'unread';
let page = 1;
let hasMore = false;
let busy = false;

function notify(text, error = false) {
  byId('message').textContent = text;
  byId('message').classList.toggle('error', error);
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: { ...(options.body !== undefined ? { 'Content-Type': 'application/json' } : {}), ...options.headers }
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.detail || 'Request failed.');
  return data;
}

function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function button(label, callback) {
  const node = element('button', label, 'secondary');
  node.type = 'button';
  node.addEventListener('click', callback);
  return node;
}

function date(value) {
  return value ? new Date(value).toLocaleString() : 'Not checked yet';
}

async function perform(work, success) {
  if (busy) return;
  busy = true;
  document.querySelectorAll('button').forEach(node => { node.disabled = true; });
  try {
    await work();
    await load();
    notify(success);
  } catch (error) {
    notify(error.message, true);
  } finally {
    busy = false;
    document.querySelectorAll('button').forEach(node => { node.disabled = false; });
    pagination();
  }
}

async function load() {
  const selectedFeed = byId('feed-filter').value;
  const query = new URLSearchParams({ view, page, size: 20, q: byId('search').value.trim() });
  if (selectedFeed) query.set('feed_id', selectedFeed);
  const [summary, feeds, articles] = await Promise.all([
    api('/api/summary'), api('/api/feeds'), api(`/api/articles?${query}`)
  ]);
  for (const [id, key] of [['unread-count', 'unread'], ['article-count', 'articles'], ['saved-count', 'saved'], ['feed-count', 'feeds']]) byId(id).textContent = summary[key];
  renderFeeds(feeds.items, selectedFeed);
  renderArticles(articles.items);
  hasMore = articles.has_more;
  byId('view-title').textContent = { unread: 'Unread articles', all: 'All articles', saved: 'Saved for later' }[view];
  byId('page-label').textContent = `Page ${page}`;
  pagination();
}

function renderFeeds(feeds, selectedFeed) {
  const list = byId('sources');
  const select = byId('feed-filter');
  list.replaceChildren();
  select.replaceChildren(element('option', 'All sources'));
  select.firstChild.value = '';
  for (const feed of feeds) {
    const option = element('option', feed.name);
    option.value = feed.id;
    select.append(option);
    const card = element('article', undefined, 'source');
    card.append(element('h3', feed.name));
    card.append(element('p', `${feed.category} · ${feed.is_demo ? 'Bundled demo' : feed.enabled ? 'Active' : 'Paused'}`));
    card.append(element('p', `Checked: ${date(feed.last_checked_at)}`));
    if (feed.last_error) card.append(element('p', feed.last_error, 'error-note'));
    const actions = element('div', undefined, 'source-actions');
    actions.append(button(feed.enabled ? 'Pause' : 'Resume', () => perform(() => api(`/api/feeds/${feed.id}`, {
      method: 'PATCH', body: JSON.stringify({ enabled: !feed.enabled })
    }), `Source ${feed.enabled ? 'paused' : 'resumed'}.`)));
    actions.append(button('History', () => showHistory(feed)));
    card.append(actions);
    list.append(card);
  }
  if (feeds.some(feed => String(feed.id) === selectedFeed)) select.value = selectedFeed;
  if (!feeds.length) list.append(element('p', 'Add a source to start your library.', 'muted small'));
}

function renderArticles(articles) {
  const list = byId('articles');
  list.replaceChildren();
  for (const article of articles) {
    const card = element('article', undefined, `article${article.is_read ? ' read' : ''}`);
    card.append(element('p', `${article.feed_name} · ${date(article.published_at)}${article.author ? ' · ' + article.author : ''}`, 'article-meta'));
    const heading = element('h3');
    const title = element('a', article.title);
    title.href = article.url;
    title.target = '_blank';
    title.rel = 'noopener noreferrer';
    heading.append(title);
    card.append(heading, element('p', article.summary || 'No summary provided by this source.', 'article-summary'));
    const controls = element('div', undefined, 'article-actions');
    controls.append(button(article.is_read ? 'Mark unread' : 'Mark read', () => updateArticle(article.id, { is_read: !article.is_read })));
    controls.append(button(article.is_saved ? 'Remove saved' : 'Save for later', () => updateArticle(article.id, { is_saved: !article.is_saved })));
    const original = element('a', 'Open original ↗', 'original-link');
    original.href = article.url;
    original.target = '_blank';
    original.rel = 'noopener noreferrer';
    controls.append(original);
    card.append(controls);
    list.append(card);
  }
  if (!articles.length) list.append(element('div', 'No articles match this view. Try another filter, add a source, or refresh a selected source.', 'empty'));
}

function updateArticle(id, changes) {
  perform(() => api(`/api/articles/${id}`, { method: 'PATCH', body: JSON.stringify(changes) }), 'Reading state updated.');
}

function pagination() {
  byId('previous').disabled = page === 1 || busy;
  byId('next').disabled = !hasMore || busy;
}

async function showHistory(feed) {
  try {
    const result = await api(`/api/feeds/${feed.id}/runs`);
    const body = byId('history');
    body.replaceChildren();
    for (const run of result.items) {
      const row = element('tr');
      for (const value of [date(run.finished_at), run.status, `${run.added} / ${run.updated} / ${run.skipped}`, run.detail || '—']) row.append(element('td', value));
      body.append(row);
    }
    if (!result.items.length) {
      const row = element('tr');
      const cell = element('td', 'No refreshes recorded yet.');
      cell.colSpan = 4;
      row.append(cell);
      body.append(row);
    }
    byId('history-title').textContent = `${feed.name} · Refresh history`;
    byId('history-panel').hidden = false;
    byId('history-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
  } catch (error) { notify(error.message, true); }
}

document.querySelectorAll('[data-view]').forEach(node => node.addEventListener('click', () => {
  view = node.dataset.view;
  page = 1;
  document.querySelectorAll('[data-view]').forEach(item => {
    item.classList.toggle('active', item.dataset.view === view);
    item.setAttribute('aria-pressed', String(item.dataset.view === view));
  });
  perform(async () => {}, 'Library view updated.');
}));

byId('source-form').addEventListener('submit', event => {
  event.preventDefault();
  const form = event.currentTarget;
  const data = new FormData(form);
  perform(async () => {
    await api('/api/feeds', { method: 'POST', body: JSON.stringify({ name: data.get('name'), url: data.get('url'), category: data.get('category') || 'General' }) });
    form.reset();
  }, 'Source added. Select it and choose Refresh source to collect articles.');
});
byId('refresh-source').addEventListener('click', () => {
  const id = byId('feed-filter').value;
  if (!id) { notify('Choose one source before refreshing.', true); return; }
  notify('Refreshing the selected source…');
  perform(() => api(`/api/feeds/${id}/refresh`, { method: 'POST', body: '{}' }), 'Source refreshed.');
});
byId('search-form').addEventListener('submit', event => { event.preventDefault(); page = 1; perform(async () => {}, 'Search updated.'); });
byId('feed-filter').addEventListener('change', () => { page = 1; perform(async () => {}, 'Source filter updated.'); });
byId('reload').addEventListener('click', () => perform(async () => {}, 'Library reloaded.'));
byId('previous').addEventListener('click', () => { page--; perform(async () => {}, 'Previous page loaded.'); });
byId('next').addEventListener('click', () => { page++; perform(async () => {}, 'Next page loaded.'); });
byId('history-close').addEventListener('click', () => { byId('history-panel').hidden = true; });
load().then(() => notify('Ready. The bundled sample feed works without network access.')).catch(error => notify(error.message, true));

const $ = selector => document.querySelector(selector);
const filters = $('#filters'), card = $('#card'), modal = $('dialog');
const states = ['План', 'В работе', 'Готово'];
const base = '/api/tasks';
let categories, editing, revision = 0;

async function api(url, method = 'GET', data) {
  const response = await fetch(url, {
    method, headers: {'Content-Type': 'application/json'}, body: JSON.stringify(data)
  });
  if (!response.ok) {
    const {detail} = await response.json();
    throw Error(typeof detail === 'string' ? detail : 'Проверьте поля формы');
  }
  if (response.status !== 204) return response.json();
}

function options(select, items) {
  for (const item of items) select.add(new Option(item.name ?? item, item.id ?? item));
}

function openCard(task = {}) {
  editing = task.id;
  card.reset();
  card.querySelector('p').textContent = '';
  $('h2').textContent = editing ? 'Изменить задачу' : 'Новая задача';
  for (const field of card.elements) {
    if (field.name) field.value = task[field.name] ?? (field.name === 'priority'
      ? 'Средний' : field.options?.[0].value ?? '');
  }
  modal.showModal();
}

// В шаблон входят только постоянные элементы. Название выводится как текст.
function row(task) {
  const el = document.createElement('article');
  el.innerHTML = `<div><strong></strong><small></small></div><span></span>
    <select aria-label="Изменить статус"></select><nav>
    <button title="Изменить"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 21l5-1L21 7l-4-4L4 16zM14 6l4 4"/></svg></button>
    <button title="Удалить"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg></button></nav>`;
  const find = s => el.querySelector(s);
  find('strong').textContent = task.title;
  const date = task.due ? 'до ' + task.due.split('-').reverse().join('.') : 'Без срока';
  find('small').textContent = categories.find(c => c.id === task.category_id).name + '  ·  ' + date;
  find('span').dataset.level = task.priority;
  find('span').textContent = '● ' + task.priority;
  const select = find('select'), url = base + '/' + task.id;
  options(select, states);
  select.dataset.state = select.value = task.status;
  select.onchange = async () => {
    select.disabled = true;
    try { await api(url, 'PATCH', {status: select.value}); await refresh(); }
    catch (e) { select.value = task.status; showError(e); }
    finally { select.disabled = false; }
  };
  find('button').onclick = () => openCard(task);
  find('button:last-child').onclick = async () => {
    if (confirm('Удалить задачу «' + task.title + '»?')) {
      try { await api(url, 'DELETE'); await refresh(); } catch (e) { showError(e); }
    }
  };
  return el;
}

function showError(e) { $('#error').textContent = e.message; }

// При быстром вводе запоздалый ответ не должен заменить актуальную выборку.
async function refresh() {
  const current = ++revision;
  const params = new URLSearchParams([...new FormData(filters)].filter(([, v]) => v));
  const tasks = await api(base + '?' + params);
  if (current !== revision) return;
  $('#error').textContent = '';
  $('#list').replaceChildren(...tasks.map(row));
  if (!tasks.length) $('#list').innerHTML = '<p>Задач не найдено</p>';
}

card.onsubmit = async event => {
  event.preventDefault();
  const data = Object.fromEntries(new FormData(card));
  data.category_id = Number(data.category_id);
  data.due ||= null;
  const save = card.querySelector('button:last-child');
  save.disabled = true;
  try {
    await api(editing ? base + '/' + editing : base, editing ? 'PUT' : 'POST', data);
    modal.close();
    filters.reset();
  } catch (e) { card.querySelector('p').textContent = e.message; }
  finally { save.disabled = false; }
};

async function start() {
  categories = await api('/api/categories');
  for (const form of [filters, card]) {
    options(form.elements.category_id, categories);
    options(form.elements.priority, ['Низкий', 'Средний', 'Высокий']);
    options(form.elements.status, states);
  }
  $('#add').onclick = () => openCard();
  $('#cancel').onclick = () => modal.close();
  filters.onsubmit = e => e.preventDefault();
  filters.oninput = () => refresh().catch(showError);
  filters.onreset = () => setTimeout(filters.oninput, 0);
  await refresh();
}
start().catch(showError);

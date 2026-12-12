import { api } from './api.js';

const status = document.querySelector('#account-status');
const records = document.querySelector('#account-records');
const signOut = document.querySelector('#sign-out');
const money = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const date = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'medium', timeZone: 'UTC' });
const states = { pending: 'Pendente', active: 'Ativa', expired: 'Vencida', cancelled: 'Cancelada' };
let staff = new URLSearchParams(window.location.search).get('perfil') === 'equipe';

function loginUrl() {
  return staff ? 'login.html?perfil=equipe' : 'login.html';
}

function recordElement(record) {
  const item = document.createElement('li');
  const label = document.createElement('strong');
  label.textContent = staff ? record.student : record.plan;
  const details = document.createElement('span');
  const descriptors = [staff ? record.plan : record.unit ?? 'Unidade não informada', states[record.status], money.format(record.total / 100)];
  if (record.ends) descriptors.push(`Até ${date.format(new Date(`${record.ends}T12:00:00Z`))}`);
  if (record.demo) descriptors.push('Pagamento de teste');
  details.textContent = descriptors.join(' · ');
  item.append(label, details);
  return item;
}

signOut.addEventListener('click', async () => {
  signOut.disabled = true;
  try {
    await api('sair', {});
    window.location.replace(loginUrl());
  } catch (error) {
    status.textContent = error.message;
    signOut.disabled = false;
  }
});

try {
  const account = await api('painel');
  staff = account.role === 'equipe';
  document.querySelector('#account-title').textContent = staff ? 'Painel da equipe' : 'Área do aluno';
  document.querySelector('#account-description').textContent = staff ? `${account.name} · ${account.unit}` : account.name;
  document.querySelector('#student-actions').hidden = staff;
  signOut.hidden = false;
  status.textContent = account.enrollments.length ? '' : 'Nenhuma matrícula para exibir.';
  document.querySelector('#account-enrollments').hidden = !account.enrollments.length;
  records.append(...account.enrollments.map(recordElement));
} catch (error) {
  if (error.status === 401) window.location.replace(loginUrl());
  else status.textContent = error.message;
}

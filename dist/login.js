import { api } from './api.js';

const form = document.querySelector('#access-form');
const password = document.querySelector('#access-password');
const toggle = document.querySelector('#access-toggle');
const status = document.querySelector('#access-status');
const submit = form.querySelector('[type="submit"]');
const staffLogin = new URLSearchParams(window.location.search).get('perfil') === 'equipe';

if (staffLogin) {
  document.title = 'Acesso da equipe | HIGH Academia';
  document.querySelector('#access-title').textContent = 'Acesso da equipe';
  document.querySelector('#access-description').textContent = 'Entre com a conta fornecida pela sua unidade.';
  document.querySelector('#access-email-label').textContent = 'E-mail da equipe';
  document.querySelector('#student-profile').removeAttribute('aria-current');
  document.querySelector('#staff-profile').setAttribute('aria-current', 'page');
  document.querySelector('#student-help').hidden = true;
  document.querySelector('#forgot-password').href = 'recuperar-senha.html?perfil=equipe';
}

toggle.addEventListener('click', () => {
  const reveal = password.type === 'password';
  password.type = reveal ? 'text' : 'password';
  toggle.textContent = reveal ? 'Ocultar senha' : 'Mostrar senha';
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (submit.disabled) return;
  submit.disabled = true;
  status.textContent = '';
  try {
    await api('sessao', {
      email: document.querySelector('#access-email').value,
      password: password.value,
      role: staffLogin ? 'equipe' : 'aluno',
    });
    window.location.assign(staffLogin ? 'conta.html?perfil=equipe' : 'conta.html');
  } catch (error) {
    status.textContent = error.message;
  } finally {
    password.value = '';
    password.type = 'password';
    toggle.textContent = 'Mostrar senha';
    submit.disabled = false;
  }
});

document.querySelector('#access-fields').disabled = false;

import { api } from './api.js';

const requestForm = document.querySelector('#recovery-request');
const resetForm = document.querySelector('#recovery-reset');
const title = document.querySelector('#recovery-title');
const intro = document.querySelector('#recovery-intro');
const status = document.querySelector('#recovery-status');
const password = document.querySelector('#new-password');
const confirmation = document.querySelector('#new-password-confirmation');
const back = document.querySelector('#recovery-back');
const next = document.querySelector('#recovery-next');
const help = document.querySelector('#recovery-help');
const staff = new URLSearchParams(window.location.search).get('perfil') === 'equipe';
const profileQuery = staff ? '?perfil=equipe' : '';
let token = null;

function announce(message, tone) {
  status.textContent = message;
  status.dataset.tone = tone;
  status.focus();
}

back.href = `login.html${profileQuery}`;
next.href = `recuperar-senha.html${profileQuery}`;
if (staff) document.querySelector('#recovery-email-label').textContent = 'E-mail da equipe';

function openResetLink() {
  const linkToken = new URLSearchParams(window.location.hash.slice(1)).get('token');
  if (linkToken === null) return;
  window.history.replaceState(null, '', `${window.location.pathname}${window.location.search}`);
  resetForm.reset();
  confirmation.setCustomValidity('');
  if (/^[A-Za-z0-9_-]{43}$/.test(linkToken)) {
    token = linkToken;
    title.textContent = 'Crie uma nova senha';
    intro.textContent = 'Escolha uma nova senha para voltar a acessar sua conta.';
    requestForm.hidden = true;
    resetForm.hidden = false;
    help.hidden = false;
    next.href = `recuperar-senha.html${profileQuery}`;
    next.textContent = 'Solicitar outro link';
    status.textContent = '';
    password.focus();
  } else {
    token = null;
    title.textContent = 'Recuperar senha';
    intro.textContent = 'Informe o e-mail do seu cadastro para solicitar um link.';
    requestForm.hidden = false;
    resetForm.hidden = true;
    help.hidden = true;
    announce('O link está incompleto. Solicite um novo e-mail de recuperação.', 'error');
  }
}

requestForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = requestForm.querySelector('[type="submit"]');
  if (button.disabled) return;
  button.disabled = true;
  try {
    await api('senha/solicitar', {
      email: document.querySelector('#recovery-email').value,
      role: staff ? 'equipe' : 'aluno',
    });
    announce('Se houver uma conta para esse e-mail, você receberá um link de recuperação.', 'success');
  } catch (error) {
    announce(error.message, 'error');
  } finally {
    button.disabled = false;
  }
});

for (const input of [password, confirmation]) {
  input.addEventListener('input', () => confirmation.setCustomValidity(''));
}

resetForm.addEventListener('submit', async (event) => {
  event.preventDefault();
  const button = resetForm.querySelector('[type="submit"]');
  if (button.disabled) return;
  confirmation.setCustomValidity(password.value === confirmation.value ? '' : 'Digite a mesma senha nos dois campos.');
  if (!confirmation.reportValidity()) return;
  button.disabled = true;
  try {
    const { role } = await api('senha/redefinir', { token, password: password.value, passwordConfirmation: confirmation.value });
    resetForm.reset();
    resetForm.hidden = true;
    title.textContent = 'Senha redefinida';
    intro.textContent = 'Entre novamente usando a nova senha.';
    const url = role === 'equipe' ? 'login.html?perfil=equipe' : 'login.html';
    back.href = url;
    next.href = url;
    next.textContent = 'Entrar com a nova senha';
    announce('Sua senha foi alterada.', 'success');
  } catch (error) {
    announce(error.message, 'error');
  } finally {
    button.disabled = false;
  }
});

for (const form of [requestForm, resetForm]) form.querySelector('fieldset').disabled = false;
window.addEventListener('hashchange', openResetLink);
openResetLink();

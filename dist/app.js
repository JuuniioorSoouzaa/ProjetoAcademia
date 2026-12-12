import * as previewCatalog from './catalog.js';
import { api } from './api.js';

const byId = (id) => document.getElementById(id);
const currency = new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' });
const dateFormat = new Intl.DateTimeFormat('pt-BR', { dateStyle: 'long', timeZone: 'UTC' });
const localDay = new Intl.DateTimeFormat('en-CA', { timeZone: 'America/Sao_Paulo', year: 'numeric', month: '2-digit', day: '2-digit' });
const money = (cents) => currency.format(cents / 100);
const couponDiscount = (price) => Math.round(price * coupon.percent / 100);
const storageKey = 'high-enrollment-demo-v1';
const form = byId('enrollment-form');
const planField = byId('plan');
const unitField = byId('unit');
const couponField = byId('coupon');
const couponMessage = byId('coupon-message');
const phone = byId('phone');
const paymentPanel = byId('payment');
const paymentTitle = byId('payment-title');
const demoMessage = byId('demo-message');
const formFields = byId('form-fields');
const enrollmentSubmit = form.querySelector('[type="submit"]');
const passwordField = byId('enrollment-password');
const emailField = byId('email');
const emailConfirmation = byId('email-confirmation');
const codeField = byId('email-code');
const cpfField = byId('student-cpf');
const sendCode = byId('send-email-code');
const confirmCode = byId('confirm-email-code');
const emailStatus = byId('email-verification-status');
const orderKey = 'high-api-enrollment-id';
let codeSentTo = '';
let verifiedEmail = '';
let catalog = previewCatalog;
let connected = false;
let previewMode = false;
let account = null;
let initialSession = null;
let savedOrder = null;
try {
  catalog = await api('catalogo');
  connected = true;
  initialSession = await api('sessao');
  account = initialSession.account;
  if (account?.role === 'aluno') {
    const storedId = loadOrderId();
    const getPendingOrder = () => api('matriculas/pendente');
    const response = storedId
      ? await api(`matriculas/${storedId}`).catch((error) => {
        if (error.status !== 404) throw error;
        storeOrderId();
        return getPendingOrder();
      })
      : await getPendingOrder();
    savedOrder = response.order;
  }
} catch (error) {
  previewMode = !connected && error.status === 404;
  if (!previewMode) demoMessage.textContent = 'O serviço de matrículas está indisponível. Atualize a página para tentar novamente.';
}
const { plans, units } = catalog;
const coupon = catalog.coupon ?? { code: '', percent: 0, eligiblePlanIds: [] };
const apiReady = connected && initialSession !== null;
let appliedCoupon = false;
let state = previewMode ? readState() : {
  hasEnrollment: Boolean(initialSession?.hasEnrollment),
  redeemed: false,
  order: savedOrder,
};

function loadOrderId() {
  try {
    const savedId = sessionStorage.getItem(orderKey);
    return /^\d+$/.test(savedId) ? savedId : null;
  } catch {
    return null;
  }
}

function storeOrderId(id) {
  try {
    if (id) sessionStorage.setItem(orderKey, id);
    else sessionStorage.removeItem(orderKey);
  } catch {
    // Matrículas pendentes também são recuperadas diretamente da API.
  }
}

function renderEnrollmentAccount() {
  const studentFields = byId('student-fields');
  const accountNote = byId('enrollment-account');
  studentFields.hidden = Boolean(account);
  studentFields.disabled = Boolean(account);
  byId('enrollment-password-field').hidden = !connected;
  byId('email-verification-fields').hidden = !connected;
  emailConfirmation.required = connected && !account;
  cpfField.required = connected && !account;
  enrollmentSubmit.textContent = connected && !account ? 'Concluir cadastro' : 'Simular pagamento';
  passwordField.required = connected && !account;
  byId('fill-sample').hidden = !previewMode;
  byId('reset-demo').hidden = !previewMode;
  accountNote.hidden = !account;
  if (account?.role === 'aluno') {
    accountNote.textContent = `Matrícula para ${account.name}. `;
    const link = document.createElement('a');
    link.href = 'conta.html';
    link.textContent = 'Minha conta';
    accountNote.append(link);
  } else if (account?.role === 'equipe') {
    demoMessage.textContent = 'Você está na conta da equipe. Saia pelo painel para cadastrar uma conta de aluno.';
    const link = document.createElement('a');
    link.href = 'conta.html?perfil=equipe';
    link.textContent = 'Abrir painel da equipe';
    accountNote.append(link);
  }
  formFields.disabled = !plans.length || (!apiReady && !previewMode) || account?.role === 'equipe'
    || (connected && !catalog.testPayments);
  if (apiReady && !catalog.testPayments) demoMessage.textContent = 'As matrículas de teste estão temporariamente desativadas.';
  if (apiReady && !plans.length) demoMessage.textContent = 'Nenhum plano está disponível no momento.';
}

function showEmailStatus(message = '', tone = '') {
  emailStatus.textContent = message;
  emailStatus.dataset.tone = tone;
}

function emailAddress() {
  return emailField.value.trim().toLowerCase();
}

function confirmedAddress() {
  return emailConfirmation.value.trim().toLowerCase();
}

function verificationData() {
  emailConfirmation.setCustomValidity(emailAddress() === confirmedAddress() ? '' : 'Confirme o mesmo endereço de e-mail.');
  if (!emailField.reportValidity() || !emailConfirmation.reportValidity()) return null;
  return { email: emailAddress(), emailConfirmation: confirmedAddress() };
}

function clearVerification() {
  codeSentTo = '';
  verifiedEmail = '';
  emailConfirmation.setCustomValidity('');
  codeField.value = '';
  byId('email-code-field').hidden = true;
  showEmailStatus();
}

for (const input of [emailField, emailConfirmation]) input.addEventListener('input', clearVerification);

sendCode.addEventListener('click', async () => {
  const data = verificationData();
  if (!data || sendCode.disabled || confirmCode.disabled) return;
  sendCode.disabled = true;
  sendCode.setAttribute('aria-busy', 'true');
  try {
    await api('verificacao-email', data);
    if (emailAddress() !== data.email || confirmedAddress() !== data.emailConfirmation) return;
    codeSentTo = data.email;
    verifiedEmail = '';
    codeField.value = '';
    byId('email-code-field').hidden = false;
    showEmailStatus('Código enviado. Confira seu e-mail e digite os 6 números.', 'success');
    codeField.focus();
  } catch (error) {
    showEmailStatus(error.message, 'error');
  } finally {
    sendCode.disabled = false;
    sendCode.removeAttribute('aria-busy');
  }
});

async function confirmEmailCode() {
  const data = verificationData();
  if (!data || codeSentTo !== data.email || confirmCode.disabled || sendCode.disabled) return;
  if (!/^[0-9]{6}$/.test(codeField.value)) {
    showEmailStatus('Digite os 6 dígitos do código.', 'error');
    codeField.focus();
    return;
  }
  confirmCode.disabled = true;
  try {
    await api('verificacao-email/confirmar', { ...data, code: codeField.value });
    if (emailAddress() !== data.email || confirmedAddress() !== data.emailConfirmation) return;
    verifiedEmail = data.email;
    codeField.value = '';
    byId('email-code-field').hidden = true;
    showEmailStatus('E-mail confirmado. Você já pode concluir o cadastro.', 'success');
    cpfField.focus();
  } catch (error) {
    showEmailStatus(error.message, 'error');
  } finally {
    confirmCode.disabled = false;
  }
}

confirmCode.addEventListener('click', confirmEmailCode);
codeField.addEventListener('keydown', (event) => {
  if (event.key === 'Enter') {
    event.preventDefault();
    confirmEmailCode();
  }
});

function readState() {
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (saved && typeof saved.hasEnrollment === 'boolean') return saved;
  } catch {
    // A simulação também funciona quando o navegador bloqueia o armazenamento.
  }
  return { hasEnrollment: false, redeemed: false, order: null };
}

function saveState(nextState) {
  state = nextState;
  if (!previewMode) return;
  try {
    localStorage.setItem(storageKey, JSON.stringify(state));
  } catch {
    // O estado permanece disponível nesta aba.
  }
}

function selectedPlan() {
  return plans.find(({ id }) => id === planField.value);
}

function createPlanCard(plan) {
  const featuredOffer = plan.id === coupon.featuredPlanId && coupon.eligiblePlanIds.includes(plan.id);
  const card = document.createElement('article');
  card.className = 'plan-card';
  const heading = document.createElement('h3');
  heading.textContent = plan.name;
  const pricing = document.createElement('div');
  pricing.className = 'plan-pricing';
  const price = document.createElement('p');
  price.className = 'plan-price';
  price.textContent = money(plan.price);
  pricing.append(price);
  if (featuredOffer) {
    pricing.classList.add('plan-pricing-offer');
    price.classList.add('plan-price-discounted');
    price.textContent = money(plan.price - couponDiscount(plan.price));
    const originalPrice = document.createElement('p');
    originalPrice.className = 'plan-price-original';
    const originalLabel = document.createElement('span');
    originalLabel.className = 'sr-only';
    originalLabel.textContent = 'Preço original ';
    const originalAmount = document.createElement('del');
    originalAmount.textContent = money(plan.price);
    originalPrice.append(originalLabel, originalAmount);
    const terms = document.createElement('p');
    terms.className = 'plan-price-terms';
    terms.textContent = coupon.firstEnrollmentOnly ? `Na primeira matrícula com ${coupon.code}` : `Com o cupom ${coupon.code}`;
    pricing.append(originalPrice, terms);
  }
  const description = document.createElement('p');
  description.className = 'muted';
  description.textContent = `${plan.days} dias de acesso · Pagamento avulso`;
  const action = document.createElement('a');
  action.className = 'button button-outline';
  action.href = '#matricula';
  action.textContent = 'Escolher plano';
  action.setAttribute('aria-label', `Escolher plano ${plan.name}`);
  action.addEventListener('click', (event) => {
    if (!state.order) {
      planField.value = plan.id;
      updatePlan();
      if (featuredOffer && (!coupon.firstEnrollmentOnly || (!state.hasEnrollment && !state.redeemed))) {
        couponField.value = coupon.code;
        applyCoupon();
      }
    } else {
      event.preventDefault();
    }
    updateEnrollmentFocus();
  });
  card.append(heading, pricing, description, action);
  return card;
}

function updateEnrollmentFocus() {
  const heading = state.order ? paymentTitle : byId('enrollment-title');
  heading.focus({ preventScroll: true });
  if (state.order) paymentPanel.scrollIntoView({ block: 'center' });
}

function showCouponMessage(message = '', tone = '') {
  couponMessage.textContent = message;
  couponMessage.dataset.tone = tone;
}

function updatePlan() {
  if (appliedCoupon && !coupon.eligiblePlanIds.includes(planField.value)) {
    appliedCoupon = false;
    showCouponMessage('Este cupom não vale para o plano selecionado.', 'error');
  }
  renderSummary();
}

function applyCoupon() {
  if (state.order) return;
  const enteredCode = couponField.value.trim().toUpperCase();
  appliedCoupon = false;
  if (!enteredCode) {
    showCouponMessage('Digite o código do cupom.', 'error');
  } else if (enteredCode !== coupon.code.toUpperCase()) {
    showCouponMessage('Cupom inválido. Confira o código e tente novamente.', 'error');
  } else if (coupon.firstEnrollmentOnly && (state.hasEnrollment || state.redeemed)) {
    showCouponMessage('Este cupom é exclusivo para a primeira matrícula.', 'error');
  } else if (!coupon.eligiblePlanIds.includes(planField.value)) {
    showCouponMessage('Este cupom não vale para o plano selecionado.', 'error');
  } else {
    appliedCoupon = true;
    couponField.value = coupon.code;
    showCouponMessage(`Cupom aplicado. Você recebeu ${coupon.percent}% de desconto.`, 'success');
  }
  renderSummary();
}

function renderSummary() {
  const plan = state.order ?? selectedPlan();
  if (!plan) return;
  const unitId = state.order ? state.order.unitId : unitField.value;
  const unit = units.find(({ id }) => id === unitId);
  const discount = state.order?.discount ?? (appliedCoupon ? couponDiscount(plan.price) : 0);
  byId('summary-plan').textContent = plan.name;
  byId('summary-duration').textContent = `${plan.days} dias de acesso · Pagamento avulso`;
  byId('summary-unit').textContent = state.order?.unitName ?? unit?.name ?? (state.order ? 'Não informada' : 'Escolha a unidade');
  byId('summary-price').textContent = money(plan.price);
  byId('summary-discount').textContent = discount ? `− ${money(discount)}` : money(0);
  byId('summary-total').textContent = money(plan.price - discount);
}

function renderPayment() {
  const order = state.order;
  form.hidden = Boolean(order);
  paymentPanel.hidden = !order;
  renderSummary();
  if (!order) return;

  unitField.value = order.unitId ?? '';
  byId('pending-actions').hidden = order.status !== 'pending';
  byId('retry-payment').hidden = order.status !== 'declined';
  byId('new-enrollment').hidden = order.status !== 'approved';
  byId('membership').hidden = order.status !== 'approved';
  const method = order.method === 'pix' ? 'Pix de teste' : 'Cartão de teste';

  if (order.status === 'pending') {
    paymentTitle.textContent = 'Pagamento pendente';
    byId('payment-detail').textContent = `${method} · A matrícula está inativa. Escolha o resultado da simulação.`;
  } else if (order.status === 'declined') {
    paymentTitle.textContent = 'Pagamento recusado';
    byId('payment-detail').textContent = `${method} · A matrícula está inativa. Você pode voltar e simular um novo pagamento.`;
  } else {
    paymentTitle.textContent = 'Matrícula ativa na demonstração';
    byId('payment-detail').textContent = `Pagamento aprovado via ${method.toLowerCase()}. A matrícula demonstrativa foi confirmada.`;
    byId('membership-number').textContent = order.number;
    byId('membership-unit').textContent = byId('summary-unit').textContent;
    byId('membership-end').textContent = dateFormat.format(new Date(`${order.ends}T12:00:00Z`));
  }
  if (connected && !catalog.testPayments) byId('pending-actions').hidden = true;
  paymentPanel.dataset.status = order.status;
}

async function finishPayment(status) {
  const order = state.order;
  if (order?.status !== 'pending') return;
  if (apiReady) {
    const actions = [...byId('pending-actions').querySelectorAll('button')];
    if (actions.some((button) => button.disabled)) return;
    actions.forEach((button) => { button.disabled = true; });
    try {
      const result = await api(`matriculas/${order.enrollmentId}/pagamento-teste`, { status });
      state.order = result.order;
      state.hasEnrollment ||= result.order.status === 'approved';
      demoMessage.textContent = '';
      renderPayment();
      paymentTitle.focus();
    } catch (error) {
      demoMessage.textContent = error.message;
      demoMessage.focus();
    } finally {
      actions.forEach((button) => { button.disabled = false; });
    }
    return;
  }
  const updated = { ...order, status };
  if (status === 'approved') {
    const end = new Date(`${localDay.format(new Date())}T12:00:00Z`);
    end.setUTCDate(end.getUTCDate() + order.days);
    updated.ends = end.toISOString().slice(0, 10);
    updated.number = `HIGH-${crypto.randomUUID().slice(0, 8).toUpperCase()}`;
  }
  saveState({
    order: updated,
    hasEnrollment: state.hasEnrollment || status === 'approved',
    redeemed: state.redeemed || (status === 'approved' && order.discount > 0),
  });
  renderPayment();
  paymentTitle.focus();
}

function returnToForm({ clearFields = false, reset = false } = {}) {
  const activePlan = planField.value;
  if (clearFields) {
    form.reset();
    if (!reset) planField.value = activePlan;
    appliedCoupon = false;
    showCouponMessage();
  } else if (state.order?.couponCode) {
    couponField.value = state.order.couponCode;
  }
  phone.setCustomValidity('');
  if (connected) storeOrderId();
  saveState({ hasEnrollment: !reset && state.hasEnrollment, redeemed: !reset && state.redeemed, order: null });
  if (!clearFields && couponField.value.trim()) applyCoupon();
  renderPayment();
  byId('enrollment-title').focus();
}

for (const plan of plans) {
  byId('plan-cards').append(createPlanCard(plan));
  planField.add(new Option(`${plan.name} · ${plan.days} dias`, plan.id));
}
for (const unit of units) unitField.add(new Option(unit.name, unit.id));
if (plans.some(({ id }) => id === state.order?.id)) planField.value = state.order.id;
byId('coupon-pitch').textContent = coupon.firstEnrollmentOnly
  ? `${coupon.percent}% na primeira matrícula` : `${coupon.percent}% de desconto`;
byId('coupon-code').textContent = coupon.code;
document.querySelector('.coupon-strip').hidden = !coupon.code;
byId('enrollment-coupon-field').hidden = !coupon.code;
const featuredPrice = document.querySelector('.plan-pricing-offer');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
if (featuredPrice && typeof IntersectionObserver === 'function' && !reducedMotion.matches) {
  featuredPrice.dataset.intro = 'ready';
  const observer = new IntersectionObserver(([entry]) => {
    if (entry.intersectionRatio < 0.4 || featuredPrice.dataset.intro !== 'ready') return;
    observer.disconnect();
    if (reducedMotion.matches) {
      delete featuredPrice.dataset.intro;
    } else {
      featuredPrice.dataset.intro = 'shown';
    }
  }, { threshold: 0.4 });
  observer.observe(featuredPrice);
  featuredPrice.addEventListener('animationend', (event) => {
    if (event.animationName === 'price-reveal') delete featuredPrice.dataset.intro;
  });
  featuredPrice.closest('.plan-card').addEventListener('focusin', () => {
    observer.disconnect();
    delete featuredPrice.dataset.intro;
  }, { once: true });
}
byId('coupon-link').addEventListener('click', (event) => {
  if (!state.order) {
    couponField.value = coupon.code;
    applyCoupon();
  } else {
    event.preventDefault();
  }
  updateEnrollmentFocus();
});
planField.addEventListener('change', updatePlan);
unitField.addEventListener('change', renderSummary);
byId('fill-sample').addEventListener('click', () => {
  byId('name').value = 'Ana Exemplo';
  byId('email').value = 'ana@example.com';
  phone.value = '(11) 90000-0000';
  phone.setCustomValidity('');
  demoMessage.textContent = 'Dados de teste preenchidos.';
});
phone.addEventListener('input', () => phone.setCustomValidity(''));
couponField.addEventListener('input', () => {
  appliedCoupon = false;
  showCouponMessage();
  renderSummary();
});
couponField.addEventListener('keydown', (event) => {
  if (event.key !== 'Enter') return;
  event.preventDefault();
  applyCoupon();
});
byId('apply-coupon').addEventListener('click', applyCoupon);
form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (state.order || formFields.disabled) return;
  if (!account && !/^\d{10,11}$/.test(phone.value.replace(/[\s().-]/g, ''))) {
    phone.setCustomValidity('Informe o DDD e um número de telefone com 8 ou 9 dígitos.');
    phone.reportValidity();
    return;
  }
  const plan = selectedPlan();
  const fields = new FormData(form);
  if (apiReady) {
    if (enrollmentSubmit.disabled) return;
    if (!account && (verifiedEmail !== emailAddress() || verifiedEmail !== confirmedAddress())) {
      showEmailStatus('Confirme seu e-mail antes de concluir o cadastro.', 'error');
      (codeSentTo === emailAddress() ? codeField : sendCode).focus();
      return;
    }
    enrollmentSubmit.disabled = true;
    try {
      const result = await api('matriculas', {
        planId: plan.id, unitId: unitField.value, coupon: appliedCoupon ? coupon.code : '',
        method: fields.get('method'), name: fields.get('name'), email: fields.get('email'),
        phone: fields.get('phone'), password: passwordField.value,
        cpf: cpfField.value, emailConfirmation: confirmedAddress(),
      });
      state.order = result.order;
      storeOrderId(result.order.enrollmentId);
      account = result.account;
      passwordField.value = '';
      cpfField.value = '';
      clearVerification();
      if (result.welcomeEmailSent === true) {
        demoMessage.textContent = 'Cadastro concluído. Enviamos o e-mail de boas-vindas.';
      } else if (result.welcomeEmailSent === false) {
        demoMessage.textContent = 'Cadastro concluído. O e-mail de boas-vindas está pendente de envio.';
      } else {
        demoMessage.textContent = '';
      }
      renderEnrollmentAccount();
      renderPayment();
      paymentTitle.focus();
    } catch (error) {
      demoMessage.textContent = error.message;
      demoMessage.focus();
    } finally {
      enrollmentSubmit.disabled = false;
    }
    return;
  }
  const discount = appliedCoupon ? couponDiscount(plan.price) : 0;
  saveState({
    ...state,
    order: {
      id: plan.id, name: plan.name, days: plan.days, price: plan.price, unitId: unitField.value,
      discount, method: fields.get('method'), status: 'pending',
    },
  });
  demoMessage.textContent = '';
  renderPayment();
  paymentTitle.focus();
});
byId('approve-payment').addEventListener('click', () => finishPayment('approved'));
byId('decline-payment').addEventListener('click', () => finishPayment('declined'));
byId('retry-payment').addEventListener('click', () => returnToForm());
byId('new-enrollment').addEventListener('click', () => returnToForm({ clearFields: true }));
byId('reset-demo').addEventListener('click', () => {
  returnToForm({ clearFields: true, reset: true });
  demoMessage.textContent = 'Demonstração reiniciada. Você pode usar o cupom novamente.';
});
window.addEventListener('storage', (event) => {
  if (!previewMode) return;
  if (event.key !== storageKey && event.key !== null) return;
  state = readState();
  if (plans.some(({ id }) => id === state.order?.id)) planField.value = state.order.id;
  if (state.hasEnrollment || state.redeemed) {
    appliedCoupon = false;
    if (couponField.value) showCouponMessage('Este cupom é exclusivo para a primeira matrícula.', 'error');
  }
  renderPayment();
});

renderEnrollmentAccount();
renderPayment();

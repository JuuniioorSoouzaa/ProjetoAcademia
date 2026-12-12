// Edite aqui a duração, os valores em centavos e a promoção de boas-vindas.
export const plans = [
  { id: 'mensal', name: 'Mensal', days: 30, price: 11990 },
  { id: 'trimestral', name: 'Trimestral', days: 90, price: 29990 },
];

export const units = [
  { id: 'florianopolis', name: 'Un- Florianópolis' },
  { id: 'sao-jose', name: 'Un-SaoJose' },
];

export const coupon = {
  code: 'HIGH10',
  percent: 10,
  firstEnrollmentOnly: true,
  eligiblePlanIds: ['mensal', 'trimestral'],
  featuredPlanId: 'mensal',
};

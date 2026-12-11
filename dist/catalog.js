// Edite aqui a duração, os valores em centavos e a promoção de boas-vindas.
export const plans = [
  { id: 'mensal', name: 'Mensal', days: 30, price: 11990 },
  { id: 'trimestral', name: 'Trimestral', days: 90, price: 29990 },
];

export const coupon = {
  code: 'HIGH10',
  percent: 10,
  eligiblePlanIds: ['mensal', 'trimestral'],
  featuredPlanId: 'mensal',
};

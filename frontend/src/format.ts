const usd = new Intl.NumberFormat("en-US", { style: "currency", currency: "USD" });
const whole = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });

export const money = (value: number) => usd.format(value);
export const miles = (value: number) => `${whole.format(value)} mi`;
export const duration = (hours: number) => {
  const total = Math.round(hours * 60);
  return `${Math.floor(total / 60)} h ${total % 60} min`;
};

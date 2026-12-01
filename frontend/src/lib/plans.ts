import config from "../../../shared/plans.json";
export const pricing = config;
export const planList = [config.free, config.plus];
export const priceLabel = (value: number) => `₹${value}`;
export const plusCta = `Upgrade to Plus — ${priceLabel(config.plus.price_monthly)}/month`;

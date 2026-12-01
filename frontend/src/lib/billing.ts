export interface BillingConfig {
  enabled: boolean;
  mode: "test";
  price_monthly: number;
  currency: string;
  monthly_analyses: number;
  cycles: number;
  message: string;
}
export interface BillingSubscription {
  id: string;
  provider_subscription_id: string | null;
  provider_status: string;
  cancel_state: string;
  mode: "test";
  state: string;
  cycles: number;
}
export interface BillingStatus {
  subscription: BillingSubscription | null;
}
export interface CheckoutIntent {
  intent_id: string;
  subscription_id: string;
  key_id: string;
  mode: "test";
  amount: number;
  currency: string;
  cycles: number;
}
export interface CheckoutResult {
  razorpay_payment_id: string;
  razorpay_subscription_id: string;
  razorpay_signature: string;
}
export interface CheckoutOptions {
  key: string;
  subscription_id: string;
  name: string;
  description: string;
  handler: (response: CheckoutResult) => void;
  modal: { ondismiss: () => void };
  theme: { color: string };
}
declare global {
  interface Window {
    Razorpay?: new (options: CheckoutOptions) => {
      open: () => void;
      on: (event: "payment.failed", handler: () => void) => void;
    };
  }
}

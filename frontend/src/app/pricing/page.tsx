import { Pricing } from "@/components/pricing";
import { Eyebrow } from "@/components/ui";
export default function PricingPage() {
  return (
    <main id="main" className="container section pricing-page">
      <Eyebrow>SIMPLE PRICING</Eyebrow>
      <h1>
        More clarity.
        <br />
        <em>A fair allowance.</em>
      </h1>
      <p>
        Choose the room you need to improve. Only features available today are
        listed below.
      </p>
      <Pricing />
    </main>
  );
}

import { ButtonLink } from "@/components/ui";
export default function NotFound() {
  return (
    <main id="main" className="container coming-soon">
      <h1>Nothing to roast here.</h1>
      <p>This page does not exist.</p>
      <ButtonLink href="/">Back to home</ButtonLink>
    </main>
  );
}

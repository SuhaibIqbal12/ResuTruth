import { Eyebrow } from "@/components/ui";
import { SignInForm } from "@/components/sign-in-form";
export default function Page() {
  return (
    <main id="main" className="container coming-soon auth-page">
      <div className="auth-mark" aria-hidden="true">R<span>.</span></div>
      <Eyebrow>YOUR ACCOUNT / YOUR NEXT CHAPTER</Eyebrow>
      <h1>Come back stronger.</h1>
      <SignInForm />
    </main>
  );
}

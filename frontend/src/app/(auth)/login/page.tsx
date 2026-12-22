"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { useLogin } from "@/lib/hooks/use-auth";
import { getErrorMessage } from "@/lib/hooks/use-toast";
import { claimRestoreAttempt, refreshSession } from "@/lib/session";

const loginSchema = z.object({
  email: z.string().email("Enter a valid email address"),
  password: z.string().min(1, "Password is required"),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  return (
    <Suspense fallback={null}>
      <LoginFormFields />
    </Suspense>
  );
}

function LoginFormFields() {
  const searchParams = useSearchParams();
  const redirectTo = searchParams.get("redirect") ?? undefined;
  const login = useLogin(redirectTo);
  const [isRestoring, setIsRestoring] = useState(false);

  // Middleware sends people here once the short-lived access token expires,
  // even though they may still have a valid session. Renew it silently and
  // carry on to the page they asked for instead of asking for a password.
  useEffect(() => {
    const isSafeInternalPath = !!redirectTo && /^\/(?![/\\])/.test(redirectTo);
    if (!isSafeInternalPath || !claimRestoreAttempt()) return;
    setIsRestoring(true);
    void refreshSession().then((restored) => {
      // Full navigation, so a redirect cached by the router isn't reused.
      if (restored) window.location.replace(redirectTo);
      else setIsRestoring(false);
    });
  }, [redirectTo]);
  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<LoginForm>({ resolver: zodResolver(loginSchema) });

  if (isRestoring) {
    return (
      <p role="status" className="text-sm text-muted-foreground">
        Restoring your session…
      </p>
    );
  }

  return (
    <Card className="w-full max-w-sm">
      <CardHeader>
        <CardTitle>Welcome back</CardTitle>
        <CardDescription>Log in to Hand On Support to continue volunteering.</CardDescription>
      </CardHeader>
      <CardContent>
        {redirectTo && (
          <p className="mb-4 rounded-md bg-secondary-container/10 px-3 py-2 text-sm text-on-surface">
            Log in to continue to that page.
          </p>
        )}
        <form
          className="space-y-4"
          onSubmit={handleSubmit((data) => login.mutate(data))}
        >
          <div className="space-y-2">
            <Label htmlFor="email">Email</Label>
            <Input id="email" type="email" placeholder="you@example.com" {...register("email")} />
            {errors.email && <p className="text-sm text-destructive">{errors.email.message}</p>}
          </div>
          <div className="space-y-2">
            <Label htmlFor="password">Password</Label>
            <Input id="password" type="password" {...register("password")} />
            {errors.password && (
              <p className="text-sm text-destructive">{errors.password.message}</p>
            )}
          </div>

          {login.isError && (
            <p className="text-sm text-destructive">
              {getErrorMessage(login.error)}
            </p>
          )}

          <Button type="submit" className="w-full" disabled={login.isPending}>
            {login.isPending ? "Logging in…" : "Log in"}
          </Button>
        </form>

        <p className="mt-4 text-center text-sm text-muted-foreground">
          Don&apos;t have an account?{" "}
          <Link href="/register" className="text-primary underline-offset-4 hover:underline">
            Sign up
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}

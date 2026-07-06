"use client";

import { useEffect, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import CardWrapper from "./card-wrapper";
import {
  Form,
  FormControl,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { RegisterSchema } from "@/schema";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Input } from "../ui/input";
import { Button } from "../ui/button";
import { z } from "zod";

// --- FONCTION DE SOUMISSION ---
async function handleSubmit(
  data: z.infer<typeof RegisterSchema>,
  setError: (arg0: string) => void,
  router: any,
  setLoading: (arg0: boolean) => void,
  sessionToken: string | null
) {
  setLoading(true);
  setError("");

  const { password, confirmPassword } = data;

  // Vérification de sécurité locale
  if (!sessionToken) {
    setError("Session manquante ou expirée. Veuillez cliquer à nouveau sur le lien reçu par mail.");
    setLoading(false);
    return;
  }

  if (password !== confirmPassword) {
    setError("Les mots de passe ne correspondent pas.");
    setLoading(false);
    return;
  }

  try {
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/auth/finalize-signup`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        token: sessionToken,
        password: password
      }),
    });

    const result = await response.json();

    if (response.ok) {
      // Redirection après succès
      router.push("/sign-in");
    } else {
      setError(result.detail || "Une erreur est survenue lors de l'activation.");
    }
  } catch (err) {
    setError("Impossible de contacter le serveur d'authentification.");
  } finally {
    setLoading(false);
  }
}

// --- COMPOSANT PRINCIPAL ---
const RegisterForm = () => {
  const [loading, setLoading] = useState(false);
  const router = useRouter();
  const searchParams = useSearchParams();
  const [error, setError] = useState("");
  const [sessionToken, setSessionToken] = useState<string | null>(null);

  useEffect(() => {
    let token = searchParams.get("session_token");

    // Fallback: if searchParams doesn't have it, try window.location.search
    if (!token && typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      token = params.get("session_token");
    }

    if (!token) {
      console.log("RegisterForm - No token found, redirecting to /sign-in");
      router.push("/sign-in");
    } else {
      console.log("RegisterForm - Token found, setting session token");
      setSessionToken(token);
    }
  }, [searchParams, router]);

  const form = useForm({
    resolver: zodResolver(RegisterSchema),
    defaultValues: {
      email: "invited-user@auto.com", // Valeur fictive car le champ est masqué
      password: "",
      confirmPassword: "",
    },
  });

  return (
    <CardWrapper
      label="Définissez votre mot de passe pour activer votre compte."
      title="Activation du compte"
      backButtonHref="sign-in"
      backButtonLabel="Retour à la connexion"
    >
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit((data) => handleSubmit(data, setError, router, setLoading, sessionToken))}
          className="space-y-6"
        >
          {error && (
            <div className="p-3 rounded bg-red-100 text-red-600 text-sm font-medium">
              {error}
            </div>
          )}

          <div className="space-y-4">
            {/* Note: Le champ Email est supprimé car identifié via le Token */}

            <FormField
              control={form.control}
              name="password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel className="text-black">Nouveau mot de passe</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" placeholder="******" disabled={loading} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            {/* Password requirements */}
            <div className="p-3 rounded bg-blue-50 border border-blue-200">
              <p className="text-sm font-semibold text-blue-900 mb-2">Le mot de passe doit contenir:</p>
              <ul className="text-sm text-blue-800 space-y-1">
                <li>✓ Au moins 6 caractères</li>
                <li>✓ Au moins une lettre majuscule</li>
                <li>✓ Au moins une lettre minuscule</li>
                <li>✓ Au moins un chiffre</li>
              </ul>
            </div>

            <FormField
              control={form.control}
              name="confirmPassword"
              render={({ field }) => (
                <FormItem>
                  <FormLabel className="text-black">Confirmez le mot de passe</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" placeholder="******" disabled={loading} />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
          </div>

          <Button
            type="submit"
            className="w-full font-semibold bg-black hover:bg-slate-800 text-white"
            disabled={loading}
          >
            {loading ? "Chargement..." : "Activer mon compte"}
          </Button>
        </form>
      </Form>
    </CardWrapper>
  );
};

export default RegisterForm;

"use client";

import CardWrapper from "./card-wrapper";
import {
  Form,
  FormControl,
  FormDescription,
  FormField,
  FormItem,
  FormLabel,
  FormMessage,
} from "@/components/ui/form";
import { LoginSchema } from "@/schema";
import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { Input } from "../ui/input";
import { Button } from "../ui/button";
import { z } from "zod";
import { useState } from "react";
import { useRouter } from "next/navigation";
import { queryClient } from '@/components/providers/QueryProvider';
import { useUser } from "@/components/user/UserContext";


const LoginForm = () => {
  const [loading, setLoading] = useState(false);
  const router = useRouter();
  const [error, setError] = useState("");
  const { fetchUserData } = useUser();

  const form = useForm({
    resolver: zodResolver(LoginSchema),
    defaultValues: {
      email: "",
      password: "",
    },
  });

  const handleSubmit = async (data: z.infer<typeof LoginSchema>) => {
    setLoading(true);
    setError("");

    const { email, password } = data;

    const params = new URLSearchParams();
    params.append("username", email);
    params.append("password", password);

    try {
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/auth/token`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: params,
        credentials: 'include', //  Envoie/reçoit le cookie HttpOnly
      });

      if (response.ok) {
        // Nouveau compte : les listes du compte précédent ne doivent pas être réaffichées
        queryClient.clear();

        // Le jeton est désormais dans un cookie HttpOnly : inutile de le stocker dans localStorage
        // Le cookie sera envoyé automatiquement avec les requêtes suivantes grâce à credentials: 'include'

        // IMPORTANT : récupère les données de l'utilisateur juste après la connexion pour que UserContext soit mis à jour avec ses rôles
        await fetchUserData();

        router.push("/dashboard");
      } else {
        const result = await response.json();
        setError(result.detail || result.message || "Une erreur est survenue. Veuillez réessayer.");
      }
    } catch (err) {
      setError("Une erreur est survenue. Veuillez réessayer.");
    } finally {
      setLoading(false);
    }
  };


  return (
    <CardWrapper
      label="Connectez-vous à votre compte"
      title="Connexion"
      backButtonHref="sign-up"
      backButtonLabel="Pas encore de compte ? Inscrivez-vous ici."
    >
      <Form {...form}>
        <form
          onSubmit={form.handleSubmit(handleSubmit)}
          className="space-y-6"
        >
          {error && (
            <div className="p-3 rounded bg-red-100 text-red-600 text-sm font-medium">
              {error}
            </div>
          )}
          <div className="space-y-4">
            <FormField
              control={form.control}
              name="email"
              render={({ field }) => (
                <FormItem>
                  <FormLabel className="text-black font-semibold">Email</FormLabel>
                  <FormControl>
                    <Input {...field} type="email" placeholder="johndoe@gmail.com" className="text-black-input" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />
            <FormField
              control={form.control}
              name="password"
              render={({ field }) => (
                <FormItem>
                  <FormLabel className="text-black font-semibold">Mot de passe</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" placeholder="******" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            {/* Rappel des exigences du mot de passe */}
            <div className="p-2 rounded bg-gray-50 border border-gray-200">
              <p className="text-xs font-semibold text-gray-700 mb-1">Exigences du mot de passe :</p>
              <ul className="text-xs text-gray-600 space-y-0.5">
                <li>• Au moins 6 caractères</li>
                <li>• Une majuscule, une minuscule et un chiffre</li>
              </ul>
            </div>
          </div>
          <Button type="submit" className="w-full font-semibold bg-black hover:bg-gradient-to-r from-emerald-600 to-blue-500 text-slate-300 hover:text-black" disabled={loading}>
            {loading ? "Chargement..." : "Connexion"}
          </Button>
        </form>
      </Form>
    </CardWrapper>
  );
};

export default LoginForm;

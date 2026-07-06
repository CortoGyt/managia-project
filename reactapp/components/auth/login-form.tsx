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
      console.log("🔐 LOGIN ATTEMPT:", { email, password, paramString: params.toString() });
      console.log("API BASE URL =", process.env.NEXT_PUBLIC_API_BASE_URL);
      const response = await fetch(`${process.env.NEXT_PUBLIC_API_BASE_URL}/auth/token`, {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: params,
        credentials: 'include', // ✅ Send/receive HttpOnly cookie
      });

      if (response.ok) {
        // ✅ Token is now in HttpOnly cookie - no need to store in localStorage
        // The cookie will be automatically sent with subsequent requests via credentials: 'include'

        // ✅ IMPORTANT: Fetch user data immediately after login so UserContext is updated with new user's roles
        await fetchUserData();

        router.push("/dashboard");
      } else {
        const result = await response.json();
        setError(result.detail || result.message || "An error occurred. Please try again.");
      }
    } catch (err) {
      setError("An error occurred. Please try again.");
    } finally {
      setLoading(false);
    }
  };


  return (
    <CardWrapper
      label="Connecte-toi à ton compte"
      title="Connexion"
      backButtonHref="sign-up"
      backButtonLabel="Don't have an account? Register here."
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
                  <FormLabel className="text-black font-semibold">Password</FormLabel>
                  <FormControl>
                    <Input {...field} type="password" placeholder="******" className="text-black-input" />
                  </FormControl>
                  <FormMessage />
                </FormItem>
              )}
            />

            {/* Password requirements reference */}
            <div className="p-2 rounded bg-gray-50 border border-gray-200">
              <p className="text-xs font-semibold text-gray-700 mb-1">Password Requirements:</p>
              <ul className="text-xs text-gray-600 space-y-0.5">
                <li>• At least 6 characters</li>
                <li>• One uppercase letter, one lowercase letter, one digit</li>
              </ul>
            </div>
          </div>
          <Button type="submit" className="w-full font-semibold bg-black hover:bg-gradient-to-r from-emerald-600 to-blue-500 text-slate-300 hover:text-black" disabled={loading}>
            {loading ? "Loading..." : "Login"}
          </Button>
        </form>
      </Form>
    </CardWrapper>
  );
};

export default LoginForm;

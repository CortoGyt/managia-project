import '@/lib/configurerZod';
import * as z from 'zod';

export const RegisterSchema = z.object({
    email: z.string().email().optional().or(z.literal("")),
    password: z.string().min(6, {
        message: "Le mot de passe doit contenir au moins 6 caractères"
    }),
    confirmPassword: z.string().min(6, {
        message: "La confirmation doit contenir au moins 6 caractères"
    })
}).refine((data) => data.password === data.confirmPassword, {
    message: "Les mots de passe ne correspondent pas",
    path: ["confirmPassword"], // L'erreur s'affichera sous le champ confirmPassword
});

export const LoginSchema = z.object({
    email: z.string().email({
        message: "Veuillez saisir une adresse email valide"
    }),
    password: z.string().min(6, {
        message: "Le mot de passe doit contenir au moins 6 caractères"
})
})

import { z } from "zod";

export const loginSchema = z.object({
    email: z.email("Введите корректный email"),
    password: z.string().min(1, "Введите пароль")
});

export const registerSchema = z
    .object({
        name: z.string().trim().min(2, "Минимум 2 символа").max(255, "Не больше 255 символов"),
        email: z.email("Введите корректный email").max(255, "Не больше 255 символов"),
        password: z
            .string()
            .min(8, "Минимум 8 символов")
            .refine(
                (value) => new TextEncoder().encode(value).length <= 72,
                "Пароль слишком длинный"
            ),
        confirmPassword: z.string(),
        pdConsent: z.boolean().refine((value) => value, "Без согласия зарегистрироваться нельзя")
    })
    .refine((data) => data.password === data.confirmPassword, {
        message: "Пароли не совпадают",
        path: ["confirmPassword"]
    });

export type LoginValues = z.infer<typeof loginSchema>;
export type RegisterValues = z.infer<typeof registerSchema>;

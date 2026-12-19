import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";

import { Logo } from "@/shared/components/Logo";
import { ThemeToggle } from "@/shared/components/ThemeToggle";

/** Дата редакции политики и согласия. Совпадает с CONSENT_VERSION в core-api (AuthService) */
export const LEGAL_EDITION = "19.12.2026";

export const OPERATOR = "команда учебного проекта «AI-тренажёр подготовки к собеседованиям» (УрФУ)";

interface LegalPageProps {
    title: string;
    children: ReactNode;
}

export const LegalPage = ({ title, children }: LegalPageProps) => (
    <div className="flex min-h-svh flex-col">
        <header className="mx-auto flex w-full max-w-3xl items-center justify-between p-4">
            <Link to="/">
                <Logo />
            </Link>
            <ThemeToggle />
        </header>
        <main className="mx-auto w-full max-w-3xl px-4 pb-16">
            <article className="space-y-4 text-sm leading-relaxed [&_h2]:pt-4 [&_h2]:text-lg [&_h2]:font-semibold [&_ul]:list-disc [&_ul]:space-y-1 [&_ul]:pl-6">
                <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
                <p className="text-muted-foreground">Редакция от {LEGAL_EDITION}</p>
                {children}
            </article>
        </main>
    </div>
);

import { Link } from "@tanstack/react-router";

/** В новой вкладке: со страницы регистрации переход не должен стирать заполненную форму */
export const LegalLinks = () => (
    <footer className="flex flex-wrap justify-center gap-x-4 gap-y-1 p-4 text-xs text-muted-foreground">
        <Link to="/privacy" target="_blank" className="hover:underline">
            Политика обработки персональных данных
        </Link>
        <Link to="/consent" target="_blank" className="hover:underline">
            Согласие на обработку персональных данных
        </Link>
    </footer>
);

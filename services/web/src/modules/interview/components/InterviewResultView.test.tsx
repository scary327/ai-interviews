import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { InterviewResult } from "@/shared/api";

import { InterviewResultView } from "./InterviewResultView";

const result: InterviewResult = {
    score: 72,
    summary: "Хорошая база",
    strengths: ["Объяснил транзакции"],
    weaknesses: ["Не разобрал блокировки"],
    criteria: [
        { key: "technical_knowledge", score: 80, comment: "Знает основы SQL" },
        { key: "practical_depth", score: 65, comment: "Мало практических примеров" }
    ],
    recommendations: ["Разобрать уровни изоляции", "Решить задачу на блокировки"]
};

describe("InterviewResultView", () => {
    it("показывает критерии, обоснования и рекомендации", () => {
        render(<InterviewResultView result={result} />);

        expect(screen.getByText("Технические знания")).toBeInTheDocument();
        expect(screen.getByText("Знает основы SQL")).toBeInTheDocument();
        expect(screen.getByText("Практический опыт")).toBeInTheDocument();
        expect(screen.getByText("Разобрать уровни изоляции")).toBeInTheDocument();
        expect(screen.getByRole("progressbar", { name: "Технические знания" })).toHaveAttribute(
            "aria-valuenow",
            "80"
        );
    });

    it("показывает старый отчёт с пустыми разделами", () => {
        render(
            <InterviewResultView
                result={{
                    ...result,
                    strengths: [],
                    weaknesses: [],
                    criteria: [],
                    recommendations: []
                }}
            />
        );

        expect(screen.getByText("Хорошая база")).toBeInTheDocument();
        expect(screen.getAllByText("Нет данных")).toHaveLength(2);
        expect(screen.queryByText("Оценка по критериям")).not.toBeInTheDocument();
        expect(screen.queryByText("Что делать дальше")).not.toBeInTheDocument();
    });
});

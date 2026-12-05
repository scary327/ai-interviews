import { CircleCheckIcon, CircleAlertIcon } from "lucide-react";

import type { InterviewResult } from "@/shared/api";
import { cn } from "@/shared/lib/utils";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/shared/ui/card";
import { Progress } from "@/shared/ui/progress";

const scoreTone = (score: number) =>
    score >= 75
        ? "text-emerald-600 dark:text-emerald-400"
        : score >= 50
          ? "text-amber-600 dark:text-amber-400"
          : "text-destructive";

const criterionLabels: Record<string, string> = {
    technical_knowledge: "Технические знания",
    practical_depth: "Практический опыт",
    communication: "Ясность ответов",
    problem_solving: "Решение задач"
};

const PointsCard = ({
    title,
    items,
    positive
}: {
    title: string;
    items: string[];
    positive?: boolean;
}) => {
    const Icon = positive ? CircleCheckIcon : CircleAlertIcon;

    return (
        <Card>
            <CardHeader>
                <CardTitle>{title}</CardTitle>
            </CardHeader>
            <CardContent>
                {items.length === 0 ? (
                    <p className="text-sm text-muted-foreground">Нет данных</p>
                ) : (
                    <ul className="space-y-2">
                        {items.map((item) => (
                            <li key={item} className="flex gap-2 text-sm">
                                <Icon
                                    className={cn(
                                        "mt-0.5 size-4 shrink-0",
                                        positive
                                            ? "text-emerald-600 dark:text-emerald-400"
                                            : "text-amber-600 dark:text-amber-400"
                                    )}
                                />
                                {item}
                            </li>
                        ))}
                    </ul>
                )}
            </CardContent>
        </Card>
    );
};

export const InterviewResultView = ({ result }: { result: InterviewResult }) => (
    <div className="grid gap-4 lg:grid-cols-2">
        <Card className="lg:col-span-2">
            <CardHeader>
                <CardDescription>Итоговая оценка</CardDescription>
                <CardTitle className={cn("text-4xl tabular-nums", scoreTone(result.score))}>
                    {result.score}
                    <span className="text-lg text-muted-foreground"> / 100</span>
                </CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
                <Progress value={result.score} aria-label="Итоговая оценка" />
                <p className="text-sm leading-relaxed">{result.summary}</p>
            </CardContent>
        </Card>
        <PointsCard title="Сильные стороны" items={result.strengths} positive />
        <PointsCard title="Что подтянуть" items={result.weaknesses} />
        {result.criteria?.length > 0 && (
            <Card className="lg:col-span-2">
                <CardHeader>
                    <CardTitle>Оценка по критериям</CardTitle>
                    <CardDescription>Комментарии к отдельным навыкам</CardDescription>
                </CardHeader>
                <CardContent className="grid gap-6 md:grid-cols-2">
                    {result.criteria.map((criterion) => (
                        <section key={criterion.key} className="space-y-2">
                            <div className="flex items-baseline justify-between gap-3">
                                <h3 className="font-medium">
                                    {criterionLabels[criterion.key] ?? criterion.key}
                                </h3>
                                <span
                                    className={cn(
                                        "shrink-0 font-semibold tabular-nums",
                                        scoreTone(criterion.score)
                                    )}
                                >
                                    {criterion.score} / 100
                                </span>
                            </div>
                            <Progress
                                value={criterion.score}
                                aria-label={criterionLabels[criterion.key] ?? criterion.key}
                            />
                            <p className="text-sm leading-relaxed text-muted-foreground">
                                {criterion.comment}
                            </p>
                        </section>
                    ))}
                </CardContent>
            </Card>
        )}
        {result.recommendations?.length > 0 && (
            <Card className="lg:col-span-2">
                <CardHeader>
                    <CardTitle>Что делать дальше</CardTitle>
                    <CardDescription>Рекомендации для подготовки</CardDescription>
                </CardHeader>
                <CardContent>
                    <ol className="list-decimal space-y-2 pl-5 text-sm leading-relaxed">
                        {result.recommendations.map((recommendation, index) => (
                            <li key={`${index}-${recommendation}`}>{recommendation}</li>
                        ))}
                    </ol>
                </CardContent>
            </Card>
        )}
    </div>
);
